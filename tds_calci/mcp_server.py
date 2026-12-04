"""Model Context Protocol (MCP) stdio server for TDSCalci."""

from __future__ import annotations

import json
import sys
from datetime import date
from typing import Any

from tds_calci.engine.compliance import calculate_compliance
from tds_calci.engine.salary import calculate_salary_tds
from tds_calci.engine.tds import calculate_tds
from tds_calci.engine.validators import validate_gstin, validate_pan, validate_tan
from tds_calci.sync.ai_rule_analyzer import fetch_ai_models, ping_and_confirm_model
from tds_calci.sync.web_sync import (
    analyze_and_stage_text,
    approve_staged_updates,
    check_web_updates,
)

MCP_TOOLS = [
    {
        "name": "calculate_tds",
        "description": "Calculate non-salary TDS under Section 393 of the Income-tax Act, 2025 (supports legacy 1961 codes too).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "section": {"type": "string", "description": "e.g. '393(1)-6(i)' or '194C'"},
                "amount": {"type": "number", "minimum": 0},
                "payee_type": {"type": "string", "enum": ["individual", "huf", "other"], "default": "other"},
                "pan_available": {"type": "boolean", "default": True},
                "is_senior_citizen": {"type": "boolean", "default": False},
                "is_specified_person": {"type": "boolean", "default": False},
                "prior_ytd_amount": {"type": "number", "default": 0},
                "gst_amount": {"type": "number", "default": 0},
                "transaction_date": {"type": "string", "description": "YYYY-MM-DD"},
            },
            "required": ["section", "amount"],
        },
    },
    {
        "name": "calculate_salary_tds",
        "description": "Estimate Salary TDS under Section 392 of the Income-tax Act, 2025 (New or Old Regime).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "annual_gross_salary": {"type": "number", "minimum": 0},
                "regime": {"type": "string", "enum": ["new", "old"], "default": "new"},
                "age_category": {"type": "string", "enum": ["below_60", "senior", "super_senior"], "default": "below_60"},
                "other_deductions": {"type": "number", "default": 0},
            },
            "required": ["annual_gross_salary"],
        },
    },
    {
        "name": "calculate_compliance",
        "description": "Calculate TDS deposit due date (Rule 218), interest (Sec 398(3)), and late filing fee (Sec 427).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "tds_amount": {"type": "number", "minimum": 0},
                "deductible_date": {"type": "string", "description": "YYYY-MM-DD"},
                "deduction_date": {"type": "string", "description": "YYYY-MM-DD"},
                "deposit_date": {"type": "string", "description": "YYYY-MM-DD"},
                "return_due_date": {"type": "string"},
                "return_filed_date": {"type": "string"},
                "is_government_deductor": {"type": "boolean", "default": False},
                "is_challan_cum_statement": {"type": "boolean", "default": False},
            },
            "required": ["tds_amount", "deductible_date", "deduction_date", "deposit_date"],
        },
    },
    {
        "name": "validate_tax_id",
        "description": "Validate Indian PAN, TAN, or GSTIN (with state name and checksum).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "kind": {"type": "string", "enum": ["PAN", "TAN", "GSTIN"]},
                "value": {"type": "string"},
            },
            "required": ["kind", "value"],
        },
    },
    {
        "name": "ai_fetch_models",
        "description": "Check if a cloud or local OpenAI-compatible AI endpoint is live and fetch its model list.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "base_url": {"type": "string", "description": "e.g. https://api.openai.com/v1 or http://localhost:11434/v1"},
                "api_key": {"type": "string", "default": ""},
            },
            "required": ["base_url"],
        },
    },
    {
        "name": "ai_ping_and_confirm",
        "description": "Ping the chosen AI model and confirm it before using sync_analyze_text or sync_check_rules(use_ai=true).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "base_url": {"type": "string"},
                "model": {"type": "string"},
                "api_key": {"type": "string", "default": ""},
            },
            "required": ["base_url", "model"],
        },
    },
    {
        "name": "sync_check_rules",
        "description": "Fetch official Income Tax portals and stage any detected rule changes (optionally with AI analysis).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "use_ai": {"type": "boolean", "default": False},
            },
        },
    },
    {
        "name": "sync_analyze_text",
        "description": "Use AI to read a CBDT circular / Finance Act amendment text and stage validated rule adjustments.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "source_url": {"type": "string", "default": "manual-input"},
            },
            "required": ["text"],
        },
    },
    {
        "name": "sync_approve_rules",
        "description": "Approve and apply staged rule updates from pending_sync.json to the active rule table.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


def dispatch_tool_call(name: str, args: dict[str, Any]) -> dict[str, Any]:
    """Execute an MCP tool by name and return a JSON-serializable dict."""
    if name == "calculate_tds":
        tx = date.fromisoformat(args["transaction_date"]) if args.get("transaction_date") else None
        return calculate_tds(
            section=args["section"],
            amount=float(args["amount"]),
            payee_type=args.get("payee_type", "other"),
            pan_available=args.get("pan_available", True),
            is_senior_citizen=args.get("is_senior_citizen", False),
            is_specified_person=args.get("is_specified_person", False),
            prior_ytd_amount=float(args.get("prior_ytd_amount", 0.0)),
            gst_amount=float(args.get("gst_amount", 0.0)),
            transaction_date=tx,
        ).to_dict()

    if name == "calculate_salary_tds":
        return calculate_salary_tds(
            annual_gross_salary=float(args["annual_gross_salary"]),
            regime=args.get("regime", "new"),
            age_category=args.get("age_category", "below_60"),
            other_deductions=float(args.get("other_deductions", 0.0)),
        ).to_dict()

    if name == "calculate_compliance":
        return calculate_compliance(
            tds_amount=float(args["tds_amount"]),
            deductible_date=date.fromisoformat(args["deductible_date"]),
            deduction_date=date.fromisoformat(args["deduction_date"]),
            deposit_date=date.fromisoformat(args["deposit_date"]),
            return_due_date=date.fromisoformat(args["return_due_date"]) if args.get("return_due_date") else None,
            return_filed_date=date.fromisoformat(args["return_filed_date"]) if args.get("return_filed_date") else None,
            is_government_deductor=args.get("is_government_deductor", False),
            is_challan_cum_statement=args.get("is_challan_cum_statement", False),
        ).to_dict()

    if name == "validate_tax_id":
        k = args["kind"].strip().upper()
        fn = {"PAN": validate_pan, "TAN": validate_tan, "GSTIN": validate_gstin}[k]
        return fn(args["value"]).__dict__

    if name == "ai_fetch_models":
        return fetch_ai_models(base_url=args["base_url"], api_key=args.get("api_key", ""))

    if name == "ai_ping_and_confirm":
        return ping_and_confirm_model(
            base_url=args["base_url"],
            model=args["model"],
            api_key=args.get("api_key", ""),
        )

    if name == "sync_check_rules":
        return check_web_updates(use_ai=bool(args.get("use_ai", False)))

    if name == "sync_analyze_text":
        return analyze_and_stage_text(
            text=args["text"],
            source_url=args.get("source_url", "manual-input"),
        )

    if name == "sync_approve_rules":
        return approve_staged_updates()

    raise KeyError(f"Unknown MCP tool: {name}")


def handle_jsonrpc_message(msg: dict[str, Any]) -> dict[str, Any] | None:
    """Process a single JSON-RPC 2.0 MCP message and return response (None for notifications)."""
    method = msg.get("method")
    req_id = msg.get("id")
    params = msg.get("params") or {}

    if method == "notifications/initialized":
        return None

    try:
        if method == "initialize":
            result = {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {
                    "name": "tdscalci-mcp",
                    "version": "1.0.0",
                    "developed_by": "CA Jyoti Asrani",
                    "mrn": "079966",
                },
            }
        elif method == "tools/list":
            result = {"tools": MCP_TOOLS}
        elif method == "tools/call":
            tool_name = params["name"]
            tool_args = params.get("arguments") or {}
            output = dispatch_tool_call(tool_name, tool_args)
            result = {"content": [{"type": "text", "text": json.dumps(output, indent=2)}]}
        else:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": f"Method not found: {method}"},
            }
        return {"jsonrpc": "2.0", "id": req_id, "result": result}
    except Exception as exc:
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32000, "message": str(exc)},
        }


def run_stdio_server() -> None:
    """Run the MCP JSON-RPC 2.0 loop over stdin/stdout."""
    for line in sys.stdin:
        raw = line.strip()
        if not raw:
            continue
        msg = json.loads(raw)
        resp = handle_jsonrpc_message(msg)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
