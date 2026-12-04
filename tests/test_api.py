from fastapi.testclient import TestClient

from tds_calci.api.app import app

client = TestClient(app)


def test_ui_and_sections():
    r_ui = client.get("/")
    assert r_ui.status_code == 200
    assert "Income-tax Act, 2025" in r_ui.text
    assert "CA Jyoti Asrani" in r_ui.text
    assert "079966" in r_ui.text
    assert 'data-set-theme="dusk"' in r_ui.text
    assert 'data-set-theme="daylight"' in r_ui.text
    assert 'data-set-theme="cobalt"' in r_ui.text
    assert "Wix+Madefor+Display" in r_ui.text
    assert 'class="bottom-nav"' in r_ui.text

    r_about = client.get("/api/about")
    assert r_about.status_code == 200
    assert r_about.json()["developed_by"] == "CA Jyoti Asrani"
    assert r_about.json()["mrn"] == "079966"
    assert r_about.json()["license"] == "MIT"

    r_sec = client.get("/api/sections")
    assert r_sec.status_code == 200
    assert r_sec.json()["tax_year"] == "2026-27"


def test_api_endpoints():
    r_tds = client.post("/api/tds", json={"section": "393(1)-6(i)", "amount": 100000, "payee_type": "other"})
    assert r_tds.status_code == 200
    assert r_tds.json()["tds_amount"] == 2000.0

    r_vda = client.post("/api/tds", json={"section": "393(1)-8(vi)", "amount": 30000, "is_specified_person": True})
    assert r_vda.status_code == 200
    assert r_vda.json()["tds_amount"] == 0.0

    r_sal = client.post("/api/salary", json={"annual_gross_salary": 1275000, "regime": "new"})
    assert r_sal.status_code == 200
    assert r_sal.json()["annual_tds"] == 0.0

    r_val = client.post("/api/validate", json={"kind": "PAN", "value": "AABCA1234C"})
    assert r_val.status_code == 200
    assert r_val.json()["valid"] is True


def test_bulk_excel_roundtrip():
    tpl = client.get("/api/bulk/template")
    assert tpl.status_code == 200
    files = {"file": ("template.xlsx", tpl.content, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}
    res = client.post("/api/bulk/excel", files=files)
    assert res.status_code == 200
    assert "X-TDS-Summary" in res.headers


def test_bulk_excel_aggregate_catchup_and_summary():
    from io import BytesIO
    import openpyxl
    from tds_calci.bulk.excel import process_excel_bytes

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["party_name", "pan", "section", "gross_amount", "payee_type"])
    ws.append(["Ram Contractors", "ABCPE1234F", "194C", 25000, "individual"])
    ws.append(["Ram Contractors", "ABCPE1234F", "194C", 25000, "individual"])
    ws.append(["Ram Contractors", "ABCPE1234F", "194C", 60000, "individual"])
    buf = BytesIO()
    wb.save(buf)

    out_bytes, summary = process_excel_bytes(buf.getvalue())
    assert summary["rows_processed"] == 3
    assert summary["total_tds"] == 1100.0

    out_wb = openpyxl.load_workbook(BytesIO(out_bytes), data_only=True)
    assert "Party_Section_Summary" in out_wb.sheetnames
    rows = list(out_wb["TDS_Calculated"].iter_rows(values_only=True))
    assert [r[9] for r in rows[1:]] == [0.0, 0.0, 1100.0]



def test_ui_static_assets_served_with_correct_types():
    # Har asset jo page maangta hai wo sahi content type ke saath milna chahiye.
    assets = ["app.css"] + [
        f"js/{name}.js"
        for name in ("main", "core", "rules", "tds", "register", "salary", "compliance", "tools", "sync")
    ]
    for asset in assets:
        r = client.get(f"/static/{asset}")
        assert r.status_code == 200, asset
        expected = "text/css" if asset.endswith(".css") else "text/javascript"
        assert r.headers["content-type"].startswith(expected), asset
    assert client.get("/static/../app.py").status_code == 404
