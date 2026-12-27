"""Model Context Protocol (MCP 2024-11-05 JSON-RPC 2.0) Server for ArchSpec-AI.

Allows Claude Desktop, Claude Cowork, Cursor, and MCP-compatible enterprise agents to:
1. Simulate 5-phase zero-downtime dual-write & strangler-fig migrations (with fault injection).
2. Generate flawed AI-drafted Office bundles (.docx, .xlsx, .pptx) for rubric testing.
3. Audit Word, Excel, and PowerPoint deliverables for formula integrity, Action Titles & consistency.
4. Reconstruct executive-ready Office bundles with auditable Modification & Preservation logs.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from archspec_ai import __version__
from archspec_ai.artifact_auditor import audit_deliverable_bundle
from archspec_ai.migration_sim import FaultMode, ZeroDowntimeMigrationEngine
from archspec_ai.openxml_builder import create_flawed_ai_bundle
from archspec_ai.reconstructor import reconstruct_executive_deliverables

MCP_TOOLS: list[dict[str, Any]] = [
    {
        "name": "simulate_zero_downtime_migration",
        "description": "Run a deterministic 5-phase Strangler-Fig dual-write & shadow-read database migration simulation with optional fault injection (none, float_rounding_drift, missing_currency_fx, tail_latency_spike).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "fault": {
                    "type": "string",
                    "enum": ["none", "float_rounding_drift", "missing_currency_fx", "tail_latency_spike", "duplicate_retry_storm"],
                    "default": "none",
                },
                "historical_rows": {"type": "integer", "default": 600},
                "dual_write_rows": {"type": "integer", "default": 800},
                "cutover_rows": {"type": "integer", "default": 500},
            },
        },
    },
    {
        "name": "generate_flawed_ai_fixture",
        "description": "Create a realistic flawed AI-generated enterprise deliverable bundle (.docx spec, .xlsx TCO model, .pptx slide deck) inside output_dir for rubric evaluation.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "output_dir": {"type": "string", "description": "Target folder for the 3 flawed Office files."},
            },
            "required": ["output_dir"],
        },
    },
    {
        "name": "audit_office_deliverables",
        "description": "Audit a companion set of Word (.docx), Excel (.xlsx), and PowerPoint (.pptx) deliverables across architecture depth, live Excel <f> formulas, Action Titles, EMU layout geometry, and cross-artifact consistency.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "docx_path": {"type": "string"},
                "xlsx_path": {"type": "string"},
                "pptx_path": {"type": "string"},
            },
            "required": ["docx_path", "xlsx_path", "pptx_path"],
        },
    },
    {
        "name": "reconstruct_executive_bundle",
        "description": "Reconstruct a flawed .docx/.xlsx/.pptx bundle into executive-ready deliverables grounded in live migration telemetry and emit a Modification & Conscious-Preservation Rationale Log.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "flawed_dir": {"type": "string"},
                "output_dir": {"type": "string"},
            },
            "required": ["flawed_dir", "output_dir"],
        },
    },
]


def handle_jsonrpc_request(req: dict[str, Any]) -> dict[str, Any] | None:
    method = req.get("method", "")
    req_id = req.get("id")
    params = req.get("params") or {}

    if method == "notifications/initialized":
        return None

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {
                    "name": "archspec-ai-evaluator",
                    "version": __version__,
                    "author": "Abhigyan Kumar Singh",
                },
            },
        }

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": MCP_TOOLS}}

    if method == "tools/call":
        tname = params.get("name")
        args = params.get("arguments") or {}
        try:
            if tname == "simulate_zero_downtime_migration":
                fault: FaultMode = args.get("fault", "none")
                eng = ZeroDowntimeMigrationEngine()
                try:
                    sim = eng.run_full_migration(
                        historical_rows=int(args.get("historical_rows", 600)),
                        dual_write_rows=int(args.get("dual_write_rows", 800)),
                        cutover_rows=int(args.get("cutover_rows", 500)),
                        fault=fault,
                    )
                finally:
                    eng.close()
                payload = sim.to_dict()
            elif tname == "generate_flawed_ai_fixture":
                paths = create_flawed_ai_bundle(Path(args["output_dir"]))
                payload = {k: str(v) for k, v in paths.items()}
            elif tname == "audit_office_deliverables":
                rep = audit_deliverable_bundle(
                    Path(args["docx_path"]),
                    Path(args["xlsx_path"]),
                    Path(args["pptx_path"]),
                )
                payload = rep.to_dict()
            elif tname == "reconstruct_executive_bundle":
                fdir = Path(args["flawed_dir"])
                flawed = {
                    "docx": fdir / "ai_draft_migration_spec.docx",
                    "xlsx": fdir / "ai_draft_tco_model.xlsx",
                    "pptx": fdir / "ai_draft_exec_deck.pptx",
                }
                if not flawed["docx"].exists():
                    flawed = create_flawed_ai_bundle(fdir)
                rec = reconstruct_executive_deliverables(flawed, Path(args["output_dir"]))
                payload = rec.to_dict()
            else:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32601, "message": f"Unknown tool: {tname}"},
                }
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(payload, indent=2)}],
                    "isError": False,
                },
            }
        except Exception as exc:  # noqa: BLE001
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": f"Tool execution error: {exc}"}],
                    "isError": True,
                },
            }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def run_stdio_server() -> None:
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue
        resp = handle_jsonrpc_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
