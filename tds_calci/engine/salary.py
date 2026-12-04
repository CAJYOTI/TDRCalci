"""Basic Salary TDS estimator under Section 392 of the Income-tax Act, 2025."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from tds_calci.rules.store import RuleStore, get_default_store


@dataclass(frozen=True)
class SalaryTDSResult:
    section: str
    legacy_section: str
    regime: str
    age_category: str
    annual_gross_salary: float
    standard_deduction: float
    other_deductions: float
    taxable_income: float
    slab_tax: float
    rebate_amount: float
    tax_after_rebate: float
    health_education_cess: float
    annual_tds: float
    monthly_tds: float
    effective_rate_percent: float
    return_form: str
    certificate_form: str
    explanation: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _compute_slab_tax(taxable_income: float, slabs: list[dict[str, Any]]) -> float:
    tax = 0.0
    prev_limit = 0.0
    for slab in slabs:
        upto = slab["upto"]
        rate = float(slab["rate"])
        if upto is None:
            if taxable_income > prev_limit:
                tax += (taxable_income - prev_limit) * rate / 100.0
            break
        limit = float(upto)
        if taxable_income > prev_limit:
            band = min(taxable_income, limit) - prev_limit
            tax += band * rate / 100.0
        prev_limit = limit
        if taxable_income <= limit:
            break
    return round(tax, 2)


def calculate_salary_tds(
    annual_gross_salary: float,
    *,
    regime: str = "new",
    age_category: str = "below_60",
    other_deductions: float = 0.0,
    store: RuleStore | None = None,
) -> SalaryTDSResult:
    """Estimate annual and monthly Salary TDS under Section 392 (Tax Year 2026-27)."""
    if annual_gross_salary < 0:
        raise ValueError("Annual gross salary cannot be negative.")
    if other_deductions < 0:
        raise ValueError("Other deductions cannot be negative.")

    active_store = store or get_default_store()
    cfg = active_store.salary_regimes
    reg_key = regime.strip().lower()
    if reg_key not in ("new", "old"):
        raise ValueError("Regime must be 'new' or 'old'.")

    explanation: list[str] = []
    if reg_key == "new":
        reg_cfg = cfg["new_regime"]
        std_ded = float(reg_cfg["standard_deduction"])
        slabs = reg_cfg["slabs"]
        applied_other = 0.0
        if other_deductions > 0:
            explanation.append(
                "New Tax Regime selected: Chapter VI-A deductions ignored (only standard deduction applies)."
            )
    else:
        reg_cfg = cfg["old_regime"]
        std_ded = float(reg_cfg["standard_deduction"])
        applied_other = other_deductions
        age_norm = age_category.strip().lower()
        if age_norm in ("senior", "60_80"):
            slabs = reg_cfg["slabs_senior_60_80"]
        elif age_norm in ("super_senior", "80_plus"):
            slabs = reg_cfg["slabs_super_senior_80_plus"]
        else:
            slabs = reg_cfg["slabs_below_60"]

    taxable_income = max(0.0, round(annual_gross_salary - std_ded - applied_other, 2))
    explanation.append(
        f"Taxable salary = Rs. {annual_gross_salary:,.2f} - Rs. {std_ded:,.0f} (std. ded.) "
        f"- Rs. {applied_other:,.2f} = Rs. {taxable_income:,.2f}."
    )

    slab_tax = _compute_slab_tax(taxable_income, slabs)
    rebate_limit = float(reg_cfg["rebate_max_taxable_income"])
    rebate_cap = float(reg_cfg["rebate_max_amount"])

    if taxable_income <= rebate_limit:
        rebate = min(slab_tax, rebate_cap)
        explanation.append(
            f"Taxable income <= Rs. {rebate_limit:,.0f}: rebate of Rs. {rebate:,.2f} applied."
        )
    else:
        rebate = 0.0

    tax_after_rebate = round(max(0.0, slab_tax - rebate), 2)
    cess = round(tax_after_rebate * float(cfg["cess_percent"]) / 100.0, 2)
    annual_tds = round(tax_after_rebate + cess, 2)
    monthly_tds = round(annual_tds / 12.0, 2)
    eff_rate = round((annual_tds / annual_gross_salary) * 100.0, 2) if annual_gross_salary > 0 else 0.0

    explanation.append(
        f"Slab tax Rs. {slab_tax:,.2f} - rebate Rs. {rebate:,.2f} + 4% cess Rs. {cess:,.2f} "
        f"= Annual TDS Rs. {annual_tds:,.2f} (Monthly Rs. {monthly_tds:,.2f})."
    )

    return SalaryTDSResult(
        section=cfg["section"],
        legacy_section=cfg["legacy_section"],
        regime=reg_key,
        age_category=age_category,
        annual_gross_salary=round(annual_gross_salary, 2),
        standard_deduction=std_ded,
        other_deductions=applied_other,
        taxable_income=taxable_income,
        slab_tax=slab_tax,
        rebate_amount=rebate,
        tax_after_rebate=tax_after_rebate,
        health_education_cess=cess,
        annual_tds=annual_tds,
        monthly_tds=monthly_tds,
        effective_rate_percent=eff_rate,
        return_form=active_store.forms_mapping["salary_return"]["new"],
        certificate_form=active_store.forms_mapping["salary_certificate"]["new"],
        explanation=explanation,
    )
