"""Comprehensive Unit & Integration Suite for ArchSpec-AI."""

from __future__ import annotations

import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from archspec_ai.artifact_auditor import audit_deliverable_bundle, audit_docx, audit_pptx, audit_xlsx
from archspec_ai.cli import main as cli_main
from archspec_ai.mcp_server import handle_jsonrpc_request
from archspec_ai.migration_sim import ZeroDowntimeMigrationEngine
from archspec_ai.openxml_builder import create_flawed_ai_bundle
from archspec_ai.reconstructor import reconstruct_executive_deliverables


class TestZeroDowntimeMigration(unittest.TestCase):
    def test_clean_strangler_fig_cutover_achieves_100pct_parity(self) -> None:
        eng = ZeroDowntimeMigrationEngine()
        try:
            res = eng.run_full_migration(historical_rows=300, dual_write_rows=400, cutover_rows=200, fault="none")
        finally:
            eng.close()
        self.assertTrue(res.cutover_completed)
        self.assertFalse(res.rollback_triggered)
        self.assertTrue(res.zero_customer_downtime)
        self.assertEqual(res.data_loss_records, 0)
        self.assertEqual(res.legacy_final_cents, res.target_final_cents)
        self.assertEqual(len(res.phases), 3)
        self.assertGreater(res.phases[1].idempotent_dedup_hits, 0)

    def test_duplicate_retry_storm_absorbed_idempotently(self) -> None:
        eng = ZeroDowntimeMigrationEngine()
        try:
            res = eng.run_full_migration(historical_rows=200, dual_write_rows=300, cutover_rows=100, fault="duplicate_retry_storm")
        finally:
            eng.close()
        self.assertTrue(res.cutover_completed)
        self.assertFalse(res.rollback_triggered)
        self.assertEqual(res.legacy_final_cents, res.target_final_cents)
        self.assertGreaterEqual(res.phases[1].idempotent_dedup_hits, 50)

    def test_float_rounding_drift_triggers_zero_downtime_rollback(self) -> None:
        eng = ZeroDowntimeMigrationEngine()
        try:
            res = eng.run_full_migration(historical_rows=150, dual_write_rows=300, cutover_rows=100, fault="float_rounding_drift")
        finally:
            eng.close()
        self.assertTrue(res.rollback_triggered)
        self.assertFalse(res.cutover_completed)
        self.assertTrue(res.zero_customer_downtime)
        self.assertGreater(res.phases[-1].financial_drift_cents, 0)

    def test_missing_currency_fx_triggers_rollback(self) -> None:
        eng = ZeroDowntimeMigrationEngine()
        try:
            res = eng.run_full_migration(historical_rows=150, dual_write_rows=250, cutover_rows=100, fault="missing_currency_fx")
        finally:
            eng.close()
        self.assertTrue(res.rollback_triggered)
        self.assertFalse(res.cutover_completed)

    def test_tail_latency_spike_breaching_42ms_slo_triggers_rollback(self) -> None:
        eng = ZeroDowntimeMigrationEngine()
        try:
            res = eng.run_full_migration(historical_rows=150, dual_write_rows=250, cutover_rows=100, fault="tail_latency_spike")
        finally:
            eng.close()
        self.assertTrue(res.rollback_triggered)
        self.assertGreater(res.phases[-1].p99_ms, 42.0)


class TestOpenXMLDeliverableAuditAndReconstruction(unittest.TestCase):
    def test_flawed_ai_bundle_catches_dead_totals_weak_titles_and_cross_hallucinations(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            flawed = create_flawed_ai_bundle(Path(tmp))
            rep = audit_deliverable_bundle(flawed["docx"], flawed["xlsx"], flawed["pptx"])
            self.assertFalse(rep.all_passed)
            self.assertLess(rep.bundle_score, 50.0)
            self.assertLess(rep.cross_artifact_consistency_score, 100.0)
            self.assertTrue(any("#DIV/0!" in d for d in rep.xlsx.defects))
            self.assertTrue(any("hardcoded" in d for d in rep.xlsx.defects))
            self.assertTrue(any("Weak topic title" in d for d in rep.pptx.defects))
            self.assertTrue(any("EMU overlap" in d for d in rep.pptx.defects))
            self.assertTrue(any("3-Year TCO hallucination" in d for d in rep.cross_artifact_defects))

    def test_executive_reconstruction_passes_all_openxml_and_consistency_gates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tpath = Path(tmp)
            flawed = create_flawed_ai_bundle(tpath / "flawed")
            rec = reconstruct_executive_deliverables(flawed, tpath / "reconstructed")

            self.assertTrue(rec.after_audit["all_passed"])
            self.assertGreaterEqual(rec.after_audit["bundle_score"], 95.0)
            self.assertEqual(rec.after_audit["cross_artifact_consistency_score"], 100.0)
            self.assertGreater(rec.score_delta, 50.0)

            # Verify valid ZIP OpenXML packages & live <f> tags in reconstructed Excel
            xlsx_p = Path(rec.output_files["xlsx"])
            pptx_p = Path(rec.output_files["pptx"])
            docx_p = Path(rec.output_files["docx"])
            for fpath in (docx_p, xlsx_p, pptx_p):
                self.assertTrue(zipfile.is_zipfile(fpath))

            with zipfile.ZipFile(xlsx_p, "r") as zf:
                s1 = zf.read("xl/worksheets/sheet1.xml").decode("utf-8")
                self.assertIn("<f>SUM(B2:B4)</f>", s1)
                self.assertIn("<f>D5*3</f>", s1)
                self.assertNotIn("#DIV/0!", s1)

            # Verify both MODIFIED and CONSCIOUSLY_PRESERVED decisions are documented
            decision_types = {e.decision_type for e in rec.rationale_log}
            self.assertIn("MODIFIED", decision_types)
            self.assertIn("CONSCIOUSLY_PRESERVED", decision_types)

    def test_individual_auditors_return_structured_claims(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tpath = Path(tmp)
            flawed = create_flawed_ai_bundle(tpath / "flawed")
            rec = reconstruct_executive_deliverables(flawed, tpath / "reconstructed")
            d_s = audit_docx(Path(rec.output_files["docx"]))
            x_s = audit_xlsx(Path(rec.output_files["xlsx"]))
            p_s = audit_pptx(Path(rec.output_files["pptx"]))
            self.assertEqual(d_s.extracted_claims["tco_3yr_savings_usd"], 1422000.0)
            self.assertEqual(x_s.extracted_claims["tco_3yr_savings_usd"], 1422000.0)
            self.assertEqual(p_s.extracted_claims["tco_3yr_savings_usd"], 1422000.0)
            self.assertEqual(d_s.extracted_claims["p99_slo_ms"], 42.0)
            self.assertEqual(x_s.extracted_claims["p99_slo_ms"], 42.0)
            self.assertEqual(p_s.extracted_claims["p99_slo_ms"], 42.0)


class TestMCPServerAndCLI(unittest.TestCase):
    def test_mcp_initialize_and_tools_list(self) -> None:
        init_resp = handle_jsonrpc_request({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
        self.assertIsNotNone(init_resp)
        assert init_resp is not None
        self.assertEqual(init_resp["result"]["protocolVersion"], "2024-11-05")

        list_resp = handle_jsonrpc_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        assert list_resp is not None
        names = {t["name"] for t in list_resp["result"]["tools"]}
        self.assertIn("simulate_zero_downtime_migration", names)
        self.assertIn("audit_office_deliverables", names)
        self.assertIn("reconstruct_executive_bundle", names)

    def test_mcp_tool_call_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            call_resp = handle_jsonrpc_request(
                {
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {
                        "name": "reconstruct_executive_bundle",
                        "arguments": {"flawed_dir": str(Path(tmp) / "f"), "output_dir": str(Path(tmp) / "r")},
                    },
                }
            )
            assert call_resp is not None
            self.assertFalse(call_resp["result"]["isError"])
            data = json.loads(call_resp["result"]["content"][0]["text"])
            self.assertTrue(data["after_audit"]["all_passed"])

    def test_cli_demo_exits_zero(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            rc = cli_main(["demo", "--out", tmp])
            self.assertEqual(rc, 0)


if __name__ == "__main__":
    unittest.main()
