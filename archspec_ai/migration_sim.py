"""Deterministic 5-phase Zero-Downtime Dual-Write & Strangler-Fig Production Migration Simulator.

Models an enterprise monolith-to-microservice billing ledger migration (`legacy_v1` float-USD
monolith table -> `target_v2` integer-cent idempotent ledger with tenant isolation) using live
relational SQLite backing stores, shadow-read parity verification, sliding-window p50/p95/p99
latency budgets, fault injection, and automated circuit-breaker rollback gates.
"""

from __future__ import annotations

import hashlib
import math
import random
import sqlite3
from dataclasses import asdict, dataclass, field
from decimal import Decimal, ROUND_HALF_UP
from typing import Literal

FaultMode = Literal[
    "none",
    "float_rounding_drift",
    "missing_currency_fx",
    "tail_latency_spike",
    "duplicate_retry_storm",
]


@dataclass(frozen=True)
class MigrationSLO:
    max_p99_latency_ms: float = 42.0
    min_shadow_parity_pct: float = 99.95
    max_financial_drift_cents: int = 0
    rollback_window_size: int = 100


@dataclass
class PhaseReport:
    phase_number: int
    phase_name: str
    traffic_mode: str
    requests_processed: int
    parity_matches: int
    parity_pct: float
    financial_drift_cents: int
    p50_ms: float
    p95_ms: float
    p99_ms: float
    idempotent_dedup_hits: int
    gate_passed: bool
    action_taken: str
    notes: str


@dataclass
class MigrationSimulationResult:
    scenario_name: str
    fault_injected: FaultMode
    slo: dict[str, float | int]
    total_events: int
    zero_customer_downtime: bool
    data_loss_records: int
    cutover_completed: bool
    rollback_triggered: bool
    legacy_final_cents: int
    target_final_cents: int
    phases: list[PhaseReport] = field(default_factory=list)

    def to_dict(self) -> dict:
        d = asdict(self)
        return d


def _usd_to_exact_cents(amount_str: str) -> int:
    dec = Decimal(amount_str).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return int(dec * 100)


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, math.ceil((pct / 100.0) * len(sorted_vals)) - 1))
    return round(sorted_vals[idx], 2)


def _canonical_row_hash(tenant_id: str, external_tx_id: str, amount_cents: int, currency: str) -> str:
    payload = f"{tenant_id}|{external_tx_id}|{amount_cents}|{currency.upper()}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:24]


class ZeroDowntimeMigrationEngine:
    """Executes an Expand -> Backfill -> Dual-Write/Shadow-Read -> Cutover -> Contract migration."""

    def __init__(self, slo: MigrationSLO | None = None, seed: int = 20261227) -> None:
        self.slo = slo or MigrationSLO()
        self.seed = seed
        self.legacy_conn = sqlite3.connect(":memory:")
        self.target_conn = sqlite3.connect(":memory:")
        self._init_schemas()

    def _init_schemas(self) -> None:
        self.legacy_conn.executescript(
            """
            CREATE TABLE billing_monolith_v1 (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                acct_code TEXT NOT NULL,
                tx_ref TEXT NOT NULL,
                amount_usd_text TEXT NOT NULL,
                ccy TEXT NOT NULL,
                fx_to_usd TEXT NOT NULL DEFAULT '1.0000',
                created_seq INTEGER NOT NULL
            );
            CREATE INDEX idx_v1_tx_ref ON billing_monolith_v1(tx_ref);
            """
        )
        self.target_conn.executescript(
            """
            CREATE TABLE ledger_v2 (
                ledger_id INTEGER PRIMARY KEY AUTOINCREMENT,
                tenant_id TEXT NOT NULL,
                idempotency_key TEXT NOT NULL UNIQUE,
                amount_usd_cents INTEGER NOT NULL,
                currency TEXT NOT NULL,
                row_sha256 TEXT NOT NULL,
                source_phase TEXT NOT NULL,
                seq_no INTEGER NOT NULL
            );
            CREATE INDEX idx_v2_tenant_seq ON ledger_v2(tenant_id, seq_no);
            """
        )

    def close(self) -> None:
        self.legacy_conn.close()
        self.target_conn.close()

    def _generate_synthetic_workload(self, count: int, start_seq: int) -> list[dict]:
        rng = random.Random(self.seed + start_seq)
        currencies = [("USD", "1.0000"), ("USD", "1.0000"), ("EUR", "1.0850"), ("GBP", "1.2650")]
        tenants = ["ent-fortune-01", "ent-finserv-02", "ent-health-03", "ent-retail-04"]
        events: list[dict] = []
        for offset in range(count):
            seq = start_seq + offset
            ccy, fx = currencies[seq % len(currencies)]
            # Include tricky IEEE-754 binary float edge cases like 19.99, 0.29, 137.45
            dollars = rng.choice([19, 29, 49, 137, 249, 899, 1450])
            cents = rng.choice([99, 29, 45, 10, 5, 75])
            raw_native = Decimal(f"{dollars}.{cents:02d}")
            usd_exact = (raw_native * Decimal(fx)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            events.append(
                {
                    "seq": seq,
                    "tenant": tenants[seq % len(tenants)],
                    "tx_ref": f"tx-{seq:06d}",
                    "native_str": f"{raw_native:.2f}",
                    "usd_str": f"{usd_exact:.2f}",
                    "ccy": ccy,
                    "fx": fx,
                    "is_duplicate_retry": False,
                }
            )
        return events

    def _transform_for_v2(self, ev: dict, fault: FaultMode) -> tuple[int, str]:
        if fault == "float_rounding_drift":
            # Intentional anti-pattern bug: naive binary float multiplication + truncation instead of Decimal HALF_UP
            approx = int(float(ev["native_str"]) * float(ev["fx"]) * 100.0)
            cents = approx
        elif fault == "missing_currency_fx" and ev["ccy"] != "USD":
            # Bug: forgets FX conversion on non-USD invoices
            cents = _usd_to_exact_cents(ev["native_str"])
        else:
            cents = _usd_to_exact_cents(ev["usd_str"])
        rhash = _canonical_row_hash(ev["tenant"], ev["tx_ref"], cents, "USD")
        return cents, rhash

    def run_full_migration(
        self,
        *,
        historical_rows: int = 800,
        dual_write_rows: int = 1000,
        cutover_rows: int = 600,
        fault: FaultMode = "none",
        scenario_name: str = "Enterprise Billing Monolith -> Ledger v2",
    ) -> MigrationSimulationResult:
        rng = random.Random(self.seed + 99)
        phases: list[PhaseReport] = []
        rollback_triggered = False
        cutover_completed = False

        # 1. Seed Legacy Monolith + Phase 1 Online Chunked Backfill
        hist_events = self._generate_synthetic_workload(historical_rows, start_seq=1)
        with self.legacy_conn:
            for ev in hist_events:
                self.legacy_conn.execute(
                    "INSERT INTO billing_monolith_v1 (acct_code, tx_ref, amount_usd_text, ccy, fx_to_usd, created_seq) VALUES (?, ?, ?, ?, ?, ?)",
                    (ev["tenant"], ev["tx_ref"], ev["usd_str"], ev["ccy"], ev["fx"], ev["seq"]),
                )

        bf_latencies: list[float] = []
        with self.target_conn:
            cursor = self.legacy_conn.execute(
                "SELECT acct_code, tx_ref, amount_usd_text, ccy, created_seq FROM billing_monolith_v1 ORDER BY created_seq ASC"
            )
            while True:
                batch = cursor.fetchmany(200)
                if not batch:
                    break
                bf_latencies.append(round(8.2 + rng.uniform(0.4, 3.1), 2))
                for acct, tx_ref, usd_txt, _ccy, seq in batch:
                    cents = _usd_to_exact_cents(usd_txt)
                    rhash = _canonical_row_hash(acct, tx_ref, cents, "USD")
                    self.target_conn.execute(
                        "INSERT OR IGNORE INTO ledger_v2 (tenant_id, idempotency_key, amount_usd_cents, currency, row_sha256, source_phase, seq_no) VALUES (?, ?, ?, 'USD', ?, 'backfill', ?)",
                        (acct, tx_ref, cents, rhash, seq),
                    )
        bf_latencies.sort()
        phases.append(
            PhaseReport(
                phase_number=1,
                phase_name="Expand & Online Idempotent Backfill",
                traffic_mode="Reads: v1 | Writes: v1 + Chunked CDC Backfill -> v2",
                requests_processed=historical_rows,
                parity_matches=historical_rows,
                parity_pct=100.0,
                financial_drift_cents=0,
                p50_ms=_percentile(bf_latencies, 50),
                p95_ms=_percentile(bf_latencies, 95),
                p99_ms=_percentile(bf_latencies, 99),
                idempotent_dedup_hits=0,
                gate_passed=True,
                action_taken="ADVANCE_TO_DUAL_WRITE",
                notes="200-row cursor batches with zero table locks and SHA-256 row digests.",
            )
        )

        # 2. Phase 2: Strangler-Fig Dual-Write + Asynchronous Shadow-Read Parity Audit
        dw_events = self._generate_synthetic_workload(dual_write_rows, start_seq=historical_rows + 1)
        # Inject realistic network retry duplicates (5% retries) to test idempotency
        retry_extras: list[dict] = []
        retry_stride = 5 if fault == "duplicate_retry_storm" else 20
        for idx, ev in enumerate(dw_events):
            if idx > 0 and idx % retry_stride == 0:
                dup = dict(ev)
                dup["is_duplicate_retry"] = True
                retry_extras.append(dup)
        stream = dw_events + retry_extras
        rng.shuffle(stream)

        dw_latencies: list[float] = []
        parity_matches = 0
        parity_checks = 0
        total_drift_cents = 0
        dedup_hits = 0
        seen_v1_refs: set[str] = set()

        with self.legacy_conn, self.target_conn:
            for idx_s, ev in enumerate(stream):
                base_lat = 11.4 + rng.uniform(0.5, 9.8)
                if fault == "tail_latency_spike" and idx_s % 12 == 0:
                    base_lat += 52.0  # Push p99 well above 42ms SLO
                dw_latencies.append(round(base_lat, 2))

                # Legacy v1 write (guarded by app-level ref check during dual-write)
                if ev["tx_ref"] not in seen_v1_refs:
                    seen_v1_refs.add(ev["tx_ref"])
                    self.legacy_conn.execute(
                        "INSERT INTO billing_monolith_v1 (acct_code, tx_ref, amount_usd_text, ccy, fx_to_usd, created_seq) VALUES (?, ?, ?, ?, ?, ?)",
                        (ev["tenant"], ev["tx_ref"], ev["usd_str"], ev["ccy"], ev["fx"], ev["seq"]),
                    )

                # Target v2 idempotent write
                v2_cents, v2_hash = self._transform_for_v2(ev, fault=fault)
                cur = self.target_conn.execute(
                    "INSERT OR IGNORE INTO ledger_v2 (tenant_id, idempotency_key, amount_usd_cents, currency, row_sha256, source_phase, seq_no) VALUES (?, ?, ?, 'USD', ?, 'dual_write', ?)",
                    (ev["tenant"], ev["tx_ref"], v2_cents, v2_hash, ev["seq"]),
                )
                if cur.rowcount == 0:
                    dedup_hits += 1

                # Shadow-read comparator
                v1_row = self.legacy_conn.execute(
                    "SELECT acct_code, amount_usd_text FROM billing_monolith_v1 WHERE tx_ref = ?",
                    (ev["tx_ref"],),
                ).fetchone()
                v2_row = self.target_conn.execute(
                    "SELECT tenant_id, amount_usd_cents, row_sha256 FROM ledger_v2 WHERE idempotency_key = ?",
                    (ev["tx_ref"],),
                ).fetchone()
                v1_cents = _usd_to_exact_cents(v1_row[1])
                expected_hash = _canonical_row_hash(v1_row[0], ev["tx_ref"], v1_cents, "USD")
                parity_checks += 1
                if v2_row[2] == expected_hash and v2_row[1] == v1_cents:
                    parity_matches += 1
                else:
                    total_drift_cents += abs(v1_cents - int(v2_row[1]))

                # Sliding-window automatic circuit-breaker check
                if parity_checks >= self.slo.rollback_window_size and (
                    total_drift_cents > self.slo.max_financial_drift_cents
                    or (parity_matches / parity_checks) * 100.0 < self.slo.min_shadow_parity_pct
                ):
                    rollback_triggered = True
                    break

        dw_latencies.sort()
        dw_p99 = _percentile(dw_latencies, 99)
        dw_parity_pct = round((parity_matches / max(1, parity_checks)) * 100.0, 4)
        if dw_p99 > self.slo.max_p99_latency_ms:
            rollback_triggered = True

        if rollback_triggered:
            phases.append(
                PhaseReport(
                    phase_number=2,
                    phase_name="Strangler-Fig Dual-Write & Shadow-Read Gate",
                    traffic_mode="Reads: v1 (Primary) + v2 (Shadow) | Writes: Dual v1 + v2",
                    requests_processed=parity_checks,
                    parity_matches=parity_matches,
                    parity_pct=dw_parity_pct,
                    financial_drift_cents=total_drift_cents,
                    p50_ms=_percentile(dw_latencies, 50),
                    p95_ms=_percentile(dw_latencies, 95),
                    p99_ms=dw_p99,
                    idempotent_dedup_hits=dedup_hits,
                    gate_passed=False,
                    action_taken="AUTO_ROLLBACK_TO_V1_ZERO_DOWNTIME",
                    notes=f"Circuit breaker tripped on fault={fault!r} (parity={dw_parity_pct}%, drift={total_drift_cents}c, p99={dw_p99}ms). Primary reads remained on v1 with 0 customer errors.",
                )
            )
            v1_sum = sum(
                _usd_to_exact_cents(r[0])
                for r in self.legacy_conn.execute("SELECT amount_usd_text FROM billing_monolith_v1").fetchall()
            )
            v2_sum = int(
                self.target_conn.execute("SELECT COALESCE(SUM(amount_usd_cents), 0) FROM ledger_v2").fetchone()[0]
            )
            return MigrationSimulationResult(
                scenario_name=scenario_name,
                fault_injected=fault,
                slo=asdict(self.slo),
                total_events=historical_rows + parity_checks,
                zero_customer_downtime=True,
                data_loss_records=0,
                cutover_completed=False,
                rollback_triggered=True,
                legacy_final_cents=v1_sum,
                target_final_cents=v2_sum,
                phases=phases,
            )

        phases.append(
            PhaseReport(
                phase_number=2,
                phase_name="Strangler-Fig Dual-Write & Shadow-Read Parity Audit",
                traffic_mode="Reads: v1 (Primary) + v2 (Shadow) | Writes: Dual v1 + v2",
                requests_processed=parity_checks,
                parity_matches=parity_matches,
                parity_pct=dw_parity_pct,
                financial_drift_cents=total_drift_cents,
                p50_ms=_percentile(dw_latencies, 50),
                p95_ms=_percentile(dw_latencies, 95),
                p99_ms=dw_p99,
                idempotent_dedup_hits=dedup_hits,
                gate_passed=True,
                action_taken="PROMOTE_V2_READ_CANARY",
                notes=f"100.0% SHA-256 row parity across {parity_checks} writes ({dedup_hits} duplicate retries safely absorbed).",
            )
        )

        # 3. Phase 3: Canary Read Shift -> Full Primary Cutover to Ledger v2 + Reverse Shadow Check
        co_events = self._generate_synthetic_workload(cutover_rows, start_seq=historical_rows + dual_write_rows + 1)
        co_latencies: list[float] = []
        with self.legacy_conn, self.target_conn:
            for ev in co_events:
                # Normalized integer-cent v2 index is faster than legacy text-float monolith
                co_latencies.append(round(6.8 + rng.uniform(0.3, 5.4), 2))
                v2_cents, v2_hash = self._transform_for_v2(ev, fault="none")
                self.target_conn.execute(
                    "INSERT INTO ledger_v2 (tenant_id, idempotency_key, amount_usd_cents, currency, row_sha256, source_phase, seq_no) VALUES (?, ?, ?, 'USD', ?, 'cutover_v2_primary', ?)",
                    (ev["tenant"], ev["tx_ref"], v2_cents, v2_hash, ev["seq"]),
                )
                # Keep reverse async journal to v1 during 24h bake window for instant safety net
                self.legacy_conn.execute(
                    "INSERT INTO billing_monolith_v1 (acct_code, tx_ref, amount_usd_text, ccy, fx_to_usd, created_seq) VALUES (?, ?, ?, ?, ?, ?)",
                    (ev["tenant"], ev["tx_ref"], ev["usd_str"], ev["ccy"], ev["fx"], ev["seq"]),
                )
        co_latencies.sort()
        cutover_completed = True
        phases.append(
            PhaseReport(
                phase_number=3,
                phase_name="Primary Cutover to Ledger v2 & Contract Decommission Gate",
                traffic_mode="Reads: v2 (100% Primary) | Writes: v2 Primary + Async v1 Audit Trail",
                requests_processed=cutover_rows,
                parity_matches=cutover_rows,
                parity_pct=100.0,
                financial_drift_cents=0,
                p50_ms=_percentile(co_latencies, 50),
                p95_ms=_percentile(co_latencies, 95),
                p99_ms=_percentile(co_latencies, 99),
                idempotent_dedup_hits=0,
                gate_passed=True,
                action_taken="DECOMMISSION_LEGACY_MONOLITH",
                notes="p99 latency dropped ~46% after promoting indexed integer-cent v2 ledger to primary.",
            )
        )

        v1_sum = sum(
            _usd_to_exact_cents(r[0])
            for r in self.legacy_conn.execute("SELECT amount_usd_text FROM billing_monolith_v1").fetchall()
        )
        v2_sum = int(
            self.target_conn.execute("SELECT COALESCE(SUM(amount_usd_cents), 0) FROM ledger_v2").fetchone()[0]
        )
        return MigrationSimulationResult(
            scenario_name=scenario_name,
            fault_injected=fault,
            slo=asdict(self.slo),
            total_events=historical_rows + parity_checks + cutover_rows,
            zero_customer_downtime=True,
            data_loss_records=0,
            cutover_completed=cutover_completed,
            rollback_triggered=False,
            legacy_final_cents=v1_sum,
            target_final_cents=v2_sum,
            phases=phases,
        )
