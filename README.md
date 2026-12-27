# ArchSpec-AI: Enterprise Zero-Downtime Migration Simulator & OpenXML Executive Deliverable Evaluator (by Abhigyan Kumar Singh)

[![Author: Abhigyan Kumar Singh](https://img.shields.io/badge/Author-Abhigyan_Kumar_Singh-0f172a.svg?style=flat-square)](https://mrabhigyan.github.io)
[![CI](https://img.shields.io/badge/Tests-11%2F11_Passing-059669?style=flat-square)](./tests/test_archspec_ai.py)
[![Python](https://img.shields.io/badge/Python-3.10%2B_(Zero_Runtime_Deps)-2563eb?style=flat-square)](./pyproject.toml)
[![OpenXML](https://img.shields.io/badge/ECMA--376_OpenXML-.docx_%7C_.xlsx_%7C_.pptx-1e3a8a?style=flat-square)](./archspec_ai/openxml_builder.py)
[![MCP](https://img.shields.io/badge/MCP-2024--11--05_JSON--RPC_2.0-7c3aed?style=flat-square)](./archspec_ai/mcp_server.py)
[![License](https://img.shields.io/badge/License-Apache_2.0-0f172a?style=flat-square)](./LICENSE)

> **Created, Architected & Maintained by [Abhigyan Kumar Singh](https://mrabhigyan.github.io)** ([@mrabhigyan](https://github.com/mrabhigyan)) — Sole Founder & Owner @ **[Indratos](https://indratos.com)** & **[Velmask](https://velmask.com)** · Principal Software Architect, AI / ML & Distributed Systems Engineer (`singhabhigyankumar@gmail.com` · [LinkedIn](https://linkedin.com/in/abhigyan-kumar-singh-102455214))

**ArchSpec-AI** (by **Abhigyan Kumar Singh**) is an enterprise software-architecture verification and executive-deliverable QA suite engineered in zero-dependency typed Python (`>=3.10`). It unifies two critical workflows in Fortune-500 solution architecture and frontier AI evaluation:

1. **Deterministic Zero-Downtime Production Migration Simulation (`archspec_ai/migration_sim.py`):** Simulates a 5-phase **Expand → Online Idempotent Backfill → Strangler-Fig Dual-Write + Shadow-Read Comparator → Canary Cutover → Contract** relational migration (`legacy_v1` binary-float monolith → `ledger_v2` integer-cent tenant-isolated ledger) with automatic `<1`-window circuit-breaker rollbacks across injected faults.
2. **ECMA-376 OpenXML Deliverable Auditing & Executive Reconstruction (`archspec_ai/artifact_auditor.py`, `reconstructor.py`):** Parses, rubric-scores, and reconstructs AI-generated **Microsoft Word (`.docx`)** engineering RFCs, **Microsoft Excel (`.xlsx`)** financial TCO/capacity models (enforcing live `<f>` formulas over dead hardcoded cells), and **Microsoft PowerPoint (`.pptx`)** widescreen executive slide decks (enforcing conclusion-driven **Action Titles**, cognitive-load limits, zero EMU shape collisions, DrawingML KPI/bar-chart exhibits, and **100% cross-artifact numerical consistency**) — accompanied by an explicit **Modification & Conscious-Preservation Rationale Log**.

---

## Architecture Overview

```text
+---------------------------------------------------------------------------------------+
|                              ArchSpec-AI Core Engine                                  |
|                                                                                       |
|  1. ZeroDowntimeMigrationEngine (SQLite Legacy v1 <-> Strangler Router <-> Ledger v2) |
|     - 200-row online CDC cursor backfill + UNIQUE tenant idempotency_key dedup        |
|     - 24-hex canonical SHA-256 shadow-read parity + p50/p95/p99 SLO circuit breakers  |
|     - Fault injectors: float_rounding_drift | missing_currency_fx | tail_latency_spike|
|                                         |                                             |
|                                         v  (Telemetry feeds deliverable ground truth) |
|  2. OpenXML Bundle Auditor & Reconstructor (.docx + .xlsx + .pptx)                    |
|     - Word (.docx)  : 5 architecture pillars + OpenXML SLO table + AI-fluff detector  |
|     - Excel (.xlsx) : SpreadsheetML <f> formula verifier + #DIV/0! / dead-total guard |
|     - Slides (.pptx): Action-Title scorer + EMU overlap solver + DrawingML bar charts |
|     - Cross-Artifact: Reconciles 3-Yr TCO ($1,422,000) & p99 SLO (42 ms) across files |
|     - Rationale Log : Logs both MODIFIED fixes & CONSCIOUSLY_PRESERVED elements       |
+---------------------------------------------------------------------------------------+
          |                                   |                                 |
          v                                   v                                 v
  CLI Benchmark (`cli.py`)      MCP JSON-RPC 2.0 (`mcp_server.py`)    Web UI (`api.py`)
```

---

## Quick Start (Zero `pip install` Required — Pure Python 3.10+ Standard Library)

```bash
git clone https://github.com/mrabhigyan/archspec-ai-evaluator.git
cd archspec-ai-evaluator

# 1. Run the 11-test unit & OpenXML verification suite
python -m unittest discover -s tests -v

# 2. Execute the end-to-end migration + Word/Excel/PowerPoint reconstruction benchmark
python -m archspec_ai.cli demo --out artifacts

# 3. Launch the interactive dark-mode Enterprise Architecture & Deliverable QA Workbench
python -m archspec_ai.cli serve --port 8088
```

---

## Verified Benchmark Results (`python -m archspec_ai.cli demo`)

### 1. Zero-Downtime Dual-Write & Fault-Injection Circuit-Breaker Proof

| Scenario / Injected Fault | Shadow Parity | Financial Drift | Measured `p99` | Gate Action | Customer Downtime |
| :--- | :---: | :---: | :---: | :--- | :---: |
| **Clean 5-Phase Cutover (+5% Retry Duplicates)** | `100.00%` | `0 cents` (`99,871,623c`) | `12.11 ms` *(cutover)* | `DECOMMISSION_LEGACY_MONOLITH` | **`0 ms` (Zero)** |
| **`float_rounding_drift`** *(IEEE-754 truncation)* | `83.00%` | `> 0 cents` | `20.87 ms` | `AUTO_ROLLBACK_TO_V1_ZERO_DOWNTIME` | **`0 ms` (Zero)** |
| **`missing_currency_fx`** *(EUR/GBP FX omitted)* | `56.00%` | `> 0 cents` | `20.87 ms` | `AUTO_ROLLBACK_TO_V1_ZERO_DOWNTIME` | **`0 ms` (Zero)** |
| **`tail_latency_spike`** *(`p99 > 42 ms` SLO breach)* | `100.00%` | `0 cents` | `71.33 ms` | `AUTO_ROLLBACK_TO_V1_ZERO_DOWNTIME` | **`0 ms` (Zero)** |

### 2. AI Deliverable Audit vs. Reconstructed Executive Bundle (`.docx` + `.xlsx` + `.pptx`)

| Deliverable / Dimension | Flawed AI Draft | Reconstructed Bundle | Key Defect Caught & Reconstructed |
| :--- | :---: | :---: | :--- |
| **Word Specification (`.docx`)** | `15.0 / 100` | **`100.0 / 100`** | Replaced AI buzzwords & weekend cutover with 5-phase Strangler-Fig RFC + OpenXML SLO table |
| **Excel Financial Model (`.xlsx`)** | `37.0 / 100` | **`100.0 / 100`** | Replaced hardcoded dead totals & `#DIV/0!` cell with **14 live `<f>` formulas** across 2 tabs |
| **PowerPoint Executive Deck (`.pptx`)** | `27.0 / 100` | **`100.0 / 100`** | Replaced *"Overview"* topic headers, 68-word wall-of-text & EMU overlap with **4 Action Titles + DrawingML bar exhibits** |
| **Cross-Artifact Consistency** | `0.0%` | **`100.0%`** | Unified conflicting `$1.85M` / `$1.422M` / `$2.10M` TCO & `95 ms` / `42 ms` `p99` hallucinations to **`$1,422,000`** & **`42 ms`** |
| **Composite Bundle Score** | **`22.1 / 100`** | **`100.0 / 100`** | **`+77.9` points** + structured `MODIFIED` & `CONSCIOUSLY_PRESERVED` rationale log |

---

## Claude Desktop / Claude Cowork MCP Integration (`JSON-RPC 2.0`)

Add `ArchSpec-AI` to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "archspec-ai": {
      "command": "python",
      "args": ["-m", "archspec_ai.cli", "mcp"],
      "cwd": "d:/merceno/archspec-ai-evaluator"
    }
  }
}
```

Exposed MCP tools:
- `simulate_zero_downtime_migration`
- `generate_flawed_ai_fixture`
- `audit_office_deliverables`
- `reconstruct_executive_bundle`

---

## About the Author — Abhigyan Kumar Singh

**Abhigyan Kumar Singh** is an AI / ML, Full-Stack, and Principal Systems Software Engineer and the Sole Founder & Owner of **[Indratos](https://indratos.com)** and **[Velmask](https://velmask.com)**.

- **Portfolio:** [https://mrabhigyan.github.io](https://mrabhigyan.github.io)
- **GitHub:** [https://github.com/mrabhigyan](https://github.com/mrabhigyan)
- **Company & Security Trust Center:** [https://indratos.com](https://indratos.com) · [https://velmask.com](https://velmask.com)
- **LinkedIn:** [https://linkedin.com/in/abhigyan-kumar-singh-102455214](https://linkedin.com/in/abhigyan-kumar-singh-102455214)
- **Direct Contact / Enterprise AI & Architecture Consulting:** `singhabhigyankumar@gmail.com`

---

## License

Apache License 2.0 — Copyright © 2026 **Abhigyan Kumar Singh** ([Indratos](https://indratos.com)).
