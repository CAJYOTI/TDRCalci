"""Bulk Excel (.xlsx) TDS calculation and template generator."""

from __future__ import annotations

from datetime import date
from io import BytesIO
from typing import Any

import openpyxl

from tds_calci.engine.tds import calculate_tds
from tds_calci.rules.store import RuleStore, get_default_store

TEMPLATE_HEADERS = [
    "party_name",
    "pan",
    "section",
    "gross_amount",
    "gst_amount",
    "payee_type",
    "prior_ytd_amount",
    "is_senior_citizen",
    "transaction_date",
]


def template_excel_bytes() -> bytes:
    """Generate a ready-to-fill Excel template for bulk TDS calculations."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "TDS_Input"
    ws.append(TEMPLATE_HEADERS)
    ws.append(["ABC Contractors Pvt Ltd", "AABCA1234C", "393(1)-6(i)", 150000, 27000, "other", 0, False, "2026-04-15"])
    ws.append(["Dr. Meera Sharma", "ABCPS1234D", "194J(b)", 80000, 0, "individual", 0, False, "2026-04-20"])
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def process_excel_bytes(raw_bytes: bytes, *, store: RuleStore | None = None) -> tuple[bytes, dict[str, Any]]:
    """Process an uploaded .xlsx file and return (output_xlsx_bytes, summary)."""
    active_store = store or get_default_store()
    try:
        wb = openpyxl.load_workbook(BytesIO(raw_bytes), data_only=True)
    except Exception as exc:  # openpyxl kharab file par kai tarah ke error deta hai
        raise ValueError("This file is not a readable .xlsx workbook. Save it again from Excel and retry.") from exc
    ws = wb.active

    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        raise ValueError("Uploaded Excel sheet is empty.")

    headers = [str(h).strip().lower() if h is not None else "" for h in rows[0]]
    col_idx = {name: i for i, name in enumerate(headers)}
    for required in ("section", "gross_amount"):
        if required not in col_idx:
            raise ValueError(f"Missing required column '{required}' in Excel header.")

    out_wb = openpyxl.Workbook()
    out_ws = out_wb.active
    out_ws.title = "TDS_Calculated"
    out_ws.append(
        [
            "party_name",
            "pan",
            "input_section",
            "act_section",
            "legacy_section",
            "gross_amount",
            "gst_excluded",
            "taxable_amount",
            "rate_pct",
            "tds_amount",
            "net_payable",
            "return_form",
            "status",
        ]
    )

    total_gross = 0.0
    total_tds = 0.0
    processed = 0
    errors = 0
    ytd_tracker: dict[tuple[str, str], dict[str, float]] = {}
    summary_rows: dict[tuple[str, str, str], dict[str, Any]] = {}

    for row_num, row in enumerate(rows[1:], start=2):
        if all(cell is None or str(cell).strip() == "" for cell in row):
            continue

        def _get(col: str, default: Any = None) -> Any:
            idx = col_idx.get(col)
            if idx is None or idx >= len(row):
                return default
            return row[idx] if row[idx] is not None else default

        party = str(_get("party_name", f"Row {row_num}"))
        pan = str(_get("pan", "")).strip().upper()
        section = str(_get("section", "")).strip()
        try:
            gross = float(_get("gross_amount", 0))
            gst = float(_get("gst_amount", 0) or 0)
            payee_type = str(_get("payee_type", "other") or "other").strip().lower()
            prior_ytd_col = float(_get("prior_ytd_amount", 0) or 0)
            senior_raw = _get("is_senior_citizen", False)
            is_senior = str(senior_raw).strip().lower() in ("true", "1", "yes")
            tx_raw = _get("transaction_date", None)
            tx_date = date.fromisoformat(str(tx_raw)[:10]) if tx_raw else date(2026, 4, 1)

            rule = active_store.find_section(section)
            tracker_key = (pan or party, rule["code"])
            state = ytd_tracker.setdefault(tracker_key, {"ytd": prior_ytd_col, "tds_deducted": 0.0})

            res = calculate_tds(
                section=rule["code"],
                amount=gross,
                payee_type=payee_type,
                pan_available=bool(pan),
                is_senior_citizen=is_senior,
                prior_ytd_amount=state["ytd"],
                gst_amount=gst,
                transaction_date=tx_date,
                store=active_store,
            )

            # Aggregate catch-up: if annual threshold just crossed and prior rows had 0 TDS,
            # catch up TDS on the entire cumulative taxable base (unless excess-only like 194Q/393(1)-8(ii)).
            row_tds = res.tds_amount
            if (
                res.threshold_exceeded
                and state["tds_deducted"] == 0.0
                and state["ytd"] > 0
                and not rule.get("threshold_excess_only")
                and rule.get("threshold_monthly") is None
            ):
                catchup_tds = round((state["ytd"] + res.taxable_amount) * res.applicable_rate / 100.0, 2)
                row_tds = catchup_tds

            state["ytd"] += res.taxable_amount
            state["tds_deducted"] += row_tds
            net_payable = round(res.gross_amount - row_tds, 2)

            out_ws.append(
                [
                    party,
                    pan or "NO PAN",
                    section,
                    res.act_section,
                    res.legacy_section,
                    res.gross_amount,
                    res.gst_excluded,
                    res.taxable_amount,
                    res.applicable_rate,
                    row_tds,
                    net_payable,
                    res.return_form,
                    "OK",
                ]
            )
            total_gross += res.gross_amount
            total_tds += row_tds
            processed += 1

            sum_key = (party, pan or "NO PAN", res.act_section)
            s_entry = summary_rows.setdefault(
                sum_key,
                {"gross": 0.0, "taxable": 0.0, "tds": 0.0, "count": 0},
            )
            s_entry["gross"] += res.gross_amount
            s_entry["taxable"] += res.taxable_amount
            s_entry["tds"] += row_tds
            s_entry["count"] += 1
        except Exception as exc:
            errors += 1
            out_ws.append([party, pan, section, "", "", _get("gross_amount", ""), "", "", "", "", "", "", f"ERROR: {exc}"])

    sum_ws = out_wb.create_sheet("Party_Section_Summary")
    sum_ws.append(["party_name", "pan", "act_section", "transactions", "total_gross", "total_taxable", "total_tds"])
    for (party, pan, act_sec), agg in summary_rows.items():
        sum_ws.append([party, pan, act_sec, agg["count"], round(agg["gross"], 2), round(agg["taxable"], 2), round(agg["tds"], 2)])

    out_buf = BytesIO()
    out_wb.save(out_buf)
    return out_buf.getvalue(), {
        "rows_processed": processed,
        "rows_with_errors": errors,
        "total_gross": round(total_gross, 2),
        "total_tds": round(total_tds, 2),
    }
