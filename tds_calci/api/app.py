"""FastAPI backend and Web UI for the Income-tax Act, 2025 TDS Calculator."""

from __future__ import annotations

import logging
import mimetypes
import threading
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from tds_calci import __author__, __license__, __mrn__, __version__
from tds_calci.bulk.excel import process_excel_bytes, template_excel_bytes
from tds_calci.engine.compliance import calculate_compliance
from tds_calci.engine.salary import calculate_salary_tds
from tds_calci.engine.tds import calculate_tds
from tds_calci.engine.validators import validate_gstin, validate_pan, validate_tan
from tds_calci.env import load_env_file
from tds_calci.rules.store import get_default_store
from tds_calci.sync.ai_rule_analyzer import (
    fetch_ai_models,
    get_ai_status,
    is_ai_configured,
    ping_and_confirm_model,
    startup_check,
)
from tds_calci.sync.web_sync import (
    analyze_and_stage_text,
    approve_staged_updates,
    check_web_updates,
    get_staged_updates,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"

def _run_startup_ai_check() -> None:
    result = startup_check()
    logging.getLogger("uvicorn.error").info("AI startup check: %s - %s", result["state"], result["detail"])


@asynccontextmanager
async def lifespan(_: FastAPI):
    load_env_file()
    # Background mein, taaki slow ya band endpoint calculator ko na roke.
    threading.Thread(target=_run_startup_ai_check, daemon=True).start()
    yield


app = FastAPI(
    lifespan=lifespan,
    title="TDS Calculator (Income-tax Act, 2025)",
    description=f"In-house TDS calculator, compliance engine, and live official rule-sync. Developed by {__author__} (MRN {__mrn__}).",
    version=__version__,
    contact={"name": f"{__author__} (MRN {__mrn__})"},
    license_info={"name": __license__},
)


class TDSRequest(BaseModel):
    section: str
    amount: float = Field(..., ge=0)
    payee_type: str = "other"
    pan_available: bool = True
    is_senior_citizen: bool = False
    is_specified_person: bool = False
    prior_ytd_amount: float = Field(0.0, ge=0)
    gst_amount: float = Field(0.0, ge=0)
    lower_deduction_rate: float | None = Field(None, ge=0, le=100)
    transaction_date: date | None = None


class SalaryRequest(BaseModel):
    annual_gross_salary: float = Field(..., ge=0)
    regime: str = "new"
    age_category: str = "below_60"
    other_deductions: float = Field(0.0, ge=0)


class ComplianceRequest(BaseModel):
    tds_amount: float = Field(..., ge=0)
    deductible_date: date
    deduction_date: date
    deposit_date: date
    return_due_date: date | None = None
    return_filed_date: date | None = None
    is_government_deductor: bool = False
    is_challan_cum_statement: bool = False


class ValidateRequest(BaseModel):
    kind: str
    value: str


# Windows registry kabhi .js ko text/plain bata deti hai; ES modules tab load nahi hote.
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/css", ".css")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
def serve_ui() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/about")
def api_about() -> dict:
    return {
        "app": "TDSCalci",
        "version": __version__,
        "developed_by": __author__,
        "mrn": __mrn__,
        "license": __license__,
    }


@app.get("/api/sections")
def list_sections() -> dict:
    store = get_default_store()
    return {
        "tax_year": store.tax_year,
        "act": store.act,
        "effective_from": store.raw["effective_from"],
        "last_verified_at": store.raw["last_verified_at"],
        "forms_mapping": store.forms_mapping,
        "sources": store.raw["sources"],
        "sections": store.sections,
    }


@app.post("/api/tds")
def api_calculate_tds(req: TDSRequest) -> dict:
    try:
        res = calculate_tds(
            section=req.section,
            amount=req.amount,
            payee_type=req.payee_type,
            pan_available=req.pan_available,
            is_senior_citizen=req.is_senior_citizen,
            is_specified_person=req.is_specified_person,
            prior_ytd_amount=req.prior_ytd_amount,
            gst_amount=req.gst_amount,
            lower_deduction_rate=req.lower_deduction_rate,
            transaction_date=req.transaction_date,
        )
        return res.to_dict()
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/salary")
def api_calculate_salary(req: SalaryRequest) -> dict:
    try:
        res = calculate_salary_tds(
            annual_gross_salary=req.annual_gross_salary,
            regime=req.regime,
            age_category=req.age_category,
            other_deductions=req.other_deductions,
        )
        return res.to_dict()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/compliance")
def api_calculate_compliance(req: ComplianceRequest) -> dict:
    try:
        res = calculate_compliance(
            tds_amount=req.tds_amount,
            deductible_date=req.deductible_date,
            deduction_date=req.deduction_date,
            deposit_date=req.deposit_date,
            return_due_date=req.return_due_date,
            return_filed_date=req.return_filed_date,
            is_government_deductor=req.is_government_deductor,
            is_challan_cum_statement=req.is_challan_cum_statement,
        )
        return res.to_dict()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/validate")
def api_validate_identifier(req: ValidateRequest) -> dict:
    kind = req.kind.strip().upper()
    if kind == "PAN":
        res = validate_pan(req.value)
    elif kind == "TAN":
        res = validate_tan(req.value)
    elif kind == "GSTIN":
        res = validate_gstin(req.value)
    else:
        raise HTTPException(status_code=400, detail="Kind must be PAN, TAN, or GSTIN.")
    return {
        "valid": res.valid,
        "identifier": res.identifier,
        "kind": res.kind,
        "entity_type": res.entity_type,
        "state_name": res.state_name,
        "embedded_pan": res.embedded_pan,
        "reason": res.reason,
    }


@app.get("/api/bulk/template")
def api_bulk_template() -> Response:
    content = template_excel_bytes()
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="tds_bulk_template.xlsx"'},
    )


@app.post("/api/bulk/excel")
async def api_bulk_excel(file: UploadFile = File(...)) -> Response:
    if not file.filename or not file.filename.lower().endswith(".xlsx"):
        raise HTTPException(status_code=400, detail="Please upload an .xlsx Excel file.")
    raw = await file.read()
    try:
        out_bytes, summary = process_excel_bytes(raw)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return Response(
        content=out_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": 'attachment; filename="tds_calculated_output.xlsx"',
            "X-TDS-Summary": str(summary),
        },
    )


class AIModelsRequest(BaseModel):
    base_url: str
    api_key: str = ""


class AIPingRequest(BaseModel):
    base_url: str
    model: str
    api_key: str = ""


class SyncCheckRequest(BaseModel):
    use_ai: bool = False


class SyncAnalyzeRequest(BaseModel):
    text: str = Field(..., min_length=10)
    source_url: str = "manual-input"


@app.get("/api/ai/status")
def api_ai_status() -> dict:
    return get_ai_status()


@app.post("/api/ai/models")
def api_ai_models(req: AIModelsRequest) -> dict:
    try:
        return fetch_ai_models(base_url=req.base_url, api_key=req.api_key)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Endpoint check failed: {exc}") from exc


@app.post("/api/ai/ping")
def api_ai_ping(req: AIPingRequest) -> dict:
    try:
        return ping_and_confirm_model(base_url=req.base_url, model=req.model, api_key=req.api_key)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Model ping failed: {exc}") from exc


@app.get("/api/sync/status")
def api_sync_status() -> dict:
    store = get_default_store()
    return {
        "tax_year": store.tax_year,
        "last_verified_at": store.raw["last_verified_at"],
        "ai_configured": is_ai_configured(),
        "ai_status": get_ai_status(),
        "staged": get_staged_updates(),
    }


@app.post("/api/sync/check")
def api_sync_check(req: SyncCheckRequest | None = None) -> dict:
    use_ai = req.use_ai if req else False
    return check_web_updates(use_ai=use_ai)


@app.post("/api/sync/analyze")
def api_sync_analyze(req: SyncAnalyzeRequest) -> dict:
    try:
        return analyze_and_stage_text(text=req.text, source_url=req.source_url)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/sync/approve")
def api_sync_approve() -> dict:
    try:
        return approve_staged_updates()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
