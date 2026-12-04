"""Demo ke liye sample register banata hai. Saare naam aur PAN banavati (DEMO) hain.

    .venv/Scripts/python.exe docs/demo/make_demo_data.py
"""
from __future__ import annotations

import sys
from io import BytesIO
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tds_calci.bulk.excel import TEMPLATE_HEADERS, process_excel_bytes  # noqa: E402

DATA = Path(__file__).resolve().parent / "data"

# party, pan, section, gross, gst, payee_type, prior_ytd, senior, date
ROWS = [
    ["DEMO Contractor Pvt Ltd", "DEMCA0001A", "194C", 118000, 18000, "other", 0, False, "2026-04-15"],
    ["DEMO Painter", "DEMPB0002B", "194C", 25000, 0, "individual", 0, False, "2026-04-20"],
    ["DEMO Painter", "DEMPB0002B", "194C", 25000, 0, "individual", 0, False, "2026-05-20"],
    ["DEMO Painter", "DEMPB0002B", "194C", 28000, 0, "individual", 0, False, "2026-06-20"],
    ["DEMO Painter", "DEMPB0002B", "194C", 29000, 0, "individual", 0, False, "2026-07-20"],
    ["DEMO Consultant", "DEMPC0003C", "194J(b)", 80000, 0, "individual", 0, False, "2026-04-25"],
    ["DEMO Landlord", "DEMPL0004D", "194I(b)", 60000, 0, "individual", 0, False, "2026-04-30"],
    ["DEMO Vendor Without PAN", "", "194C", 50000, 0, "other", 0, False, "2026-05-05"],
    ["DEMO Wrong Section Row", "DEMCE0005E", "194Z", 10000, 0, "other", 0, False, "2026-05-10"],
]


def main() -> int:
    DATA.mkdir(exist_ok=True)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "TDS_Input"
    ws.append(TEMPLATE_HEADERS)
    for row in ROWS:
        ws.append(row)
    for column, width in zip("ABCDEFGHI", (28, 14, 10, 14, 12, 12, 18, 18, 18)):
        ws.column_dimensions[column].width = width
    target = DATA / "demo_register.xlsx"
    wb.save(target)

    # Expected result asli engine se, haath se nahi likha.
    out, summary = process_excel_bytes(target.read_bytes())
    print(summary)
    result = openpyxl.load_workbook(BytesIO(out))["TDS_Calculated"]
    for r in list(result.iter_rows(values_only=True))[1:]:
        print(f"{r[0]:26} {str(r[2]):8} rate={r[8]!s:5} tds={r[9]!s:8} net={r[10]!s:9} {r[12]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
