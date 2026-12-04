"""Command-line interface for the Income-tax Act, 2025 TDS Calculator."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date

import uvicorn

from tds_calci.engine.compliance import calculate_compliance
from tds_calci.engine.salary import calculate_salary_tds
from tds_calci.engine.tds import calculate_tds
from tds_calci.engine.validators import validate_gstin, validate_pan, validate_tan
from tds_calci.sync.web_sync import approve_staged_updates, check_web_updates


def main(argv: list[str] | None = None) -> int:
    """CLI entry: galat input par traceback nahi, saaf error message."""
    try:
        return _run(argv)
    except (KeyError, ValueError, FileNotFoundError) as exc:
        message = exc.args[0] if isinstance(exc, KeyError) and exc.args else exc
        print(f"error: {message}", file=sys.stderr)
        return 2


def _run(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tds-calci", description="TDS Calculator (Income-tax Act, 2025)")
    sub = parser.add_subparsers(dest="command", required=True)

    p_tds = sub.add_parser("tds", help="Calculate non-salary TDS (Section 393)")
    p_tds.add_argument("--section", required=True, help="e.g. 393(1)-6(i) or legacy 194C")
    p_tds.add_argument("--amount", type=float, required=True)
    p_tds.add_argument("--gst", type=float, default=0.0)
    p_tds.add_argument("--payee-type", default="other", choices=["individual", "huf", "other"])
    p_tds.add_argument("--no-pan", action="store_true")
    p_tds.add_argument("--senior", action="store_true")
    p_tds.add_argument("--prior-ytd", type=float, default=0.0)
    p_tds.add_argument("--date", default=None, help="YYYY-MM-DD")

    p_sal = sub.add_parser("salary", help="Estimate Salary TDS (Section 392)")
    p_sal.add_argument("--gross", type=float, required=True)
    p_sal.add_argument("--regime", default="new", choices=["new", "old"])
    p_sal.add_argument("--age", default="below_60", choices=["below_60", "senior", "super_senior"])
    p_sal.add_argument("--deductions", type=float, default=0.0)

    p_comp = sub.add_parser("compliance", help="Calculate interest (398(3)) and late fee (427)")
    p_comp.add_argument("--tds", type=float, required=True)
    p_comp.add_argument("--deductible-date", required=True)
    p_comp.add_argument("--deduction-date", required=True)
    p_comp.add_argument("--deposit-date", required=True)
    p_comp.add_argument("--return-due", default=None)
    p_comp.add_argument("--return-filed", default=None)
    p_comp.add_argument("--govt", action="store_true")
    p_comp.add_argument("--challan-cum-statement", action="store_true")

    p_val = sub.add_parser("validate", help="Validate PAN, TAN, or GSTIN")
    p_val.add_argument("kind", choices=["PAN", "TAN", "GSTIN", "pan", "tan", "gstin"])
    p_val.add_argument("value")

    p_sync = sub.add_parser("sync", help="Fetch official portals and stage/approve rule updates")
    p_sync.add_argument("--approve", action="store_true", help="Approve and apply staged changes")

    p_srv = sub.add_parser("serve", help="Start the local Web UI & FastAPI server")
    p_srv.add_argument("--host", default="127.0.0.1")
    p_srv.add_argument("--port", type=int, default=8000)

    sub.add_parser("mcp", help="Start the MCP stdio server for AI agents")

    args = parser.parse_args(argv)

    if args.command == "tds":
        res = calculate_tds(
            section=args.section,
            amount=args.amount,
            payee_type=args.payee_type,
            pan_available=not args.no_pan,
            is_senior_citizen=args.senior,
            prior_ytd_amount=args.prior_ytd,
            gst_amount=args.gst,
            transaction_date=date.fromisoformat(args.date) if args.date else None,
        )
        print(json.dumps(res.to_dict(), indent=2))
        return 0

    if args.command == "salary":
        res = calculate_salary_tds(
            annual_gross_salary=args.gross,
            regime=args.regime,
            age_category=args.age,
            other_deductions=args.deductions,
        )
        print(json.dumps(res.to_dict(), indent=2))
        return 0

    if args.command == "compliance":
        res = calculate_compliance(
            tds_amount=args.tds,
            deductible_date=date.fromisoformat(args.deductible_date),
            deduction_date=date.fromisoformat(args.deduction_date),
            deposit_date=date.fromisoformat(args.deposit_date),
            return_due_date=date.fromisoformat(args.return_due) if args.return_due else None,
            return_filed_date=date.fromisoformat(args.return_filed) if args.return_filed else None,
            is_government_deductor=args.govt,
            is_challan_cum_statement=args.challan_cum_statement,
        )
        print(json.dumps(res.to_dict(), indent=2))
        return 0

    if args.command == "validate":
        k = args.kind.upper()
        res = {"PAN": validate_pan, "TAN": validate_tan, "GSTIN": validate_gstin}[k](args.value)
        print(json.dumps(res.__dict__, indent=2))
        return 0 if res.valid else 1

    if args.command == "sync":
        if args.approve:
            print(json.dumps(approve_staged_updates(), indent=2))
        else:
            print(json.dumps(check_web_updates(), indent=2))
        return 0

    if args.command == "serve":
        uvicorn.run("tds_calci.api.app:app", host=args.host, port=args.port, reload=False)
        return 0

    if args.command == "mcp":
        from tds_calci.mcp_server import run_stdio_server

        run_stdio_server()
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
