"""Command-Line Interface for ArchSpec-AI."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from archspec_ai.api import run_http_server
from archspec_ai.artifact_auditor import audit_deliverable_bundle
from archspec_ai.mcp_server import run_stdio_server
from archspec_ai.migration_sim import ZeroDowntimeMigrationEngine
from archspec_ai.openxml_builder import create_flawed_ai_bundle
from archspec_ai.reconstructor import reconstruct_executive_deliverables


def _run_demo(out_root: Path) -> int:
    print("=" * 84)
    print(" ARCHSPEC-AI v0.2.0 | ENTERPRISE MIGRATION & EXECUTIVE DELIVERABLE QA BENCHMARK")
    print(" Created & Engineered by Abhigyan Kumar Singh (Founder, Indratos & Velmask)")
    print("=" * 84)

    # 1. Clean Zero-Downtime Migration Simulation
    eng = ZeroDowntimeMigrationEngine()
    try:
        clean_sim = eng.run_full_migration()
    finally:
        eng.close()

    print("\n[1/3] ZERO-DOWNTIME STRANGLER-FIG DUAL-WRITE MIGRATION (CLEAN CUTOVER)")
    for ph in clean_sim.phases:
        print(
            f"  Phase {ph.phase_number}: {ph.phase_name:48} | reqs={ph.requests_processed:4d} "
            f"| parity={ph.parity_pct:6.2f}% | p99={ph.p99_ms:5.2f}ms | {ph.action_taken}"
        )
    print(
        f"  -> Final Ledger Parity: legacy={clean_sim.legacy_final_cents}c vs target={clean_sim.target_final_cents}c "
        f"(zero_downtime={clean_sim.zero_customer_downtime}, data_loss={clean_sim.data_loss_records})"
    )

    # 2. Fault-Injection Circuit-Breaker Verification
    print("\n[2/3] FAULT-INJECTION AUTOMATIC CIRCUIT-BREAKER ROLLBACK VERIFICATION")
    for fault in ("float_rounding_drift", "missing_currency_fx", "tail_latency_spike"):
        f_eng = ZeroDowntimeMigrationEngine()
        try:
            f_res = f_eng.run_full_migration(fault=fault)  # type: ignore[arg-type]
        finally:
            f_eng.close()
        last = f_res.phases[-1]
        print(
            f"  Fault={fault:22} | tripped={str(f_res.rollback_triggered):5} | zero_downtime={str(f_res.zero_customer_downtime):5} "
            f"| parity={last.parity_pct:6.2f}% | p99={last.p99_ms:5.2f}ms | {last.action_taken}"
        )

    # 3. OpenXML (.docx / .xlsx / .pptx) Audit & Executive Reconstruction
    flawed_dir = out_root / "flawed_ai_draft"
    recon_dir = out_root / "reconstructed_executive"
    flawed_bundle = create_flawed_ai_bundle(flawed_dir)
    recon = reconstruct_executive_deliverables(flawed_bundle, recon_dir, migration_result=clean_sim)

    b_aud = recon.before_audit
    a_aud = recon.after_audit
    print("\n[3/3] MICROSOFT OFFICE DELIVERABLE AUDIT & RECONSTRUCTION (.DOCX / .XLSX / .PPTX)")
    print(
        f"  Flawed AI Draft Score      : {b_aud['bundle_score']:5.1f} / 100 "
        f"(DOCX={b_aud['docx']['overall_score']}, XLSX={b_aud['xlsx']['overall_score']}, "
        f"PPTX={b_aud['pptx']['overall_score']}, Consistency={b_aud['cross_artifact_consistency_score']}%)"
    )
    print(
        f"  Reconstructed Exec Score   : {a_aud['bundle_score']:5.1f} / 100 "
        f"(DOCX={a_aud['docx']['overall_score']}, XLSX={a_aud['xlsx']['overall_score']}, "
        f"PPTX={a_aud['pptx']['overall_score']}, Consistency={a_aud['cross_artifact_consistency_score']}%)"
    )
    print(f"  Net Quality Improvement    : +{recon.score_delta:.1f} pts ({len(recon.rationale_log)} rationale & preservation entries logged)")
    print(f"  Artifacts Written To       : {recon_dir.resolve()}")
    print("=" * 84)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="archspec-ai", description="ArchSpec-AI Enterprise Migration & Deliverable Evaluator")
    sub = parser.add_subparsers(dest="cmd")

    p_demo = sub.add_parser("demo", help="Run full migration + Office deliverable reconstruction benchmark")
    p_demo.add_argument("--out", default="artifacts", help="Output directory for generated .docx/.xlsx/.pptx files")

    p_sim = sub.add_parser("simulate", help="Run zero-downtime migration simulator and output JSON")
    p_sim.add_argument("--fault", default="none", choices=["none", "float_rounding_drift", "missing_currency_fx", "tail_latency_spike", "duplicate_retry_storm"])

    p_aud = sub.add_parser("audit", help="Audit an existing .docx, .xlsx, and .pptx deliverable set")
    p_aud.add_argument("--docx", required=True)
    p_aud.add_argument("--xlsx", required=True)
    p_aud.add_argument("--pptx", required=True)

    sub.add_parser("mcp", help="Start JSON-RPC 2.0 Model Context Protocol (MCP) stdio server")

    p_srv = sub.add_parser("serve", help="Launch interactive web workbench")
    p_srv.add_argument("--host", default="127.0.0.1")
    p_srv.add_argument("--port", type=int, default=8088)

    args = parser.parse_args(argv)
    if args.cmd in (None, "demo"):
        out_dir = Path(getattr(args, "out", "artifacts"))
        return _run_demo(out_dir)
    if args.cmd == "simulate":
        eng = ZeroDowntimeMigrationEngine()
        try:
            res = eng.run_full_migration(fault=args.fault)
        finally:
            eng.close()
        print(json.dumps(res.to_dict(), indent=2))
        return 0
    if args.cmd == "audit":
        rep = audit_deliverable_bundle(Path(args.docx), Path(args.xlsx), Path(args.pptx))
        print(json.dumps(rep.to_dict(), indent=2))
        return 0 if rep.all_passed else 1
    if args.cmd == "mcp":
        run_stdio_server()
        return 0
    if args.cmd == "serve":
        run_http_server(host=args.host, port=args.port)
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
