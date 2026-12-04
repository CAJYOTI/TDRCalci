"""TDS Compliance, Due Dates, Interest (Sec 398(3) / 201(1A)) & Late Fee (Sec 427 / 234E)."""

from __future__ import annotations

import calendar
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from typing import Any

from tds_calci.rules.store import RuleStore, get_default_store


@dataclass(frozen=True)
class ComplianceResult:
    tds_amount: float
    deposit_due_date: str
    interest_late_deduction: float
    months_late_deduction: int
    interest_late_deposit: float
    months_late_deposit: int
    total_interest: float
    late_filing_fee: float
    days_late_return: int
    total_payable_with_tds: float
    transition_split_applied: bool
    governing_sections: dict[str, str]
    explanation: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _count_calendar_months_part_thereof(start: date, end: date) -> int:
    """Count months or part of a month between start (exclusive) and end (inclusive)."""
    if end <= start:
        return 0
    months = (end.year - start.year) * 12 + (end.month - start.month)
    if end.day > start.day or months == 0:
        months += 1
    return months


def get_deposit_due_date(
    deduction_date: date,
    *,
    is_government_deductor: bool = False,
    is_challan_cum_statement: bool = False,
) -> date:
    """Compute TDS deposit due date per Rule 218, Income-tax Rules, 2026."""
    if is_challan_cum_statement:
        last_day = calendar.monthrange(deduction_date.year, deduction_date.month)[1]
        month_end = date(deduction_date.year, deduction_date.month, last_day)
        return month_end + timedelta(days=30)

    if deduction_date.month == 3:
        if is_government_deductor:
            return date(deduction_date.year, 4, 7)
        return date(deduction_date.year, 4, 30)

    if deduction_date.month == 12:
        return date(deduction_date.year + 1, 1, 7)
    return date(deduction_date.year, deduction_date.month + 1, 7)


def get_return_due_date(quarter: str, tax_year_start: int = 2026) -> date:
    """Return quarterly TDS statement due date (Form 138/140/144) for Q1-Q4."""
    q = quarter.strip().upper()
    mapping = {
        "Q1": date(tax_year_start, 7, 31),
        "Q2": date(tax_year_start, 10, 31),
        "Q3": date(tax_year_start + 1, 1, 31),
        "Q4": date(tax_year_start + 1, 5, 31),
    }
    if q not in mapping:
        raise ValueError("Quarter must be Q1, Q2, Q3, or Q4.")
    return mapping[q]


def calculate_compliance(
    tds_amount: float,
    deductible_date: date,
    deduction_date: date,
    deposit_date: date,
    *,
    return_due_date: date | None = None,
    return_filed_date: date | None = None,
    is_government_deductor: bool = False,
    is_challan_cum_statement: bool = False,
    store: RuleStore | None = None,
) -> ComplianceResult:
    """Calculate interest for late deduction/deposit and late return filing fee."""
    if tds_amount < 0:
        raise ValueError("TDS amount cannot be negative.")

    active_store = store or get_default_store()
    comp = active_store.compliance_rules
    explanation: list[str] = []

    due_date = get_deposit_due_date(
        deduction_date,
        is_government_deductor=is_government_deductor,
        is_challan_cum_statement=is_challan_cum_statement,
    )

    months_ded = _count_calendar_months_part_thereof(deductible_date, deduction_date)
    rate_ded = float(comp["interest_failure_to_deduct_pct_per_month"])
    interest_ded = round(tds_amount * (rate_ded / 100.0) * months_ded, 2)
    if months_ded > 0:
        explanation.append(
            f"Late deduction ({months_ded} month(s) @ {rate_ded}%/mo): Rs. {interest_ded:,.2f}."
        )

    # Deposit interest runs from date of deduction to date of deposit if deposited after due date
    transition_split = False
    if deposit_date > due_date:
        months_dep = _count_calendar_months_part_thereof(deduction_date, deposit_date)
        rate_dep = float(comp["interest_failure_to_deposit_pct_per_month"])
        interest_dep = round(tds_amount * (rate_dep / 100.0) * months_dep, 2)
        if deduction_date < date(2026, 4, 1) <= deposit_date:
            transition_split = True
            explanation.append(
                "Delay spans 2026-04-01 transition: period up to 2026-03-31 governed by IT Act 1961 "
                "(Sec 201(1A)) and from 2026-04-01 by IT Act 2025 (Sec 398(3)(a)(ii)); rate 1.5%/mo in both."
            )
        explanation.append(
            f"Late deposit after due date {due_date.isoformat()} ({months_dep} month(s) @ {rate_dep}%/mo): "
            f"Rs. {interest_dep:,.2f}."
        )
    else:
        months_dep = 0
        interest_dep = 0.0
        explanation.append(f"Deposited on or before due date {due_date.isoformat()}: no deposit interest.")

    days_late = 0
    late_fee = 0.0
    if return_due_date and return_filed_date and return_filed_date > return_due_date:
        days_late = (return_filed_date - return_due_date).days
        per_day = float(comp["late_filing_fee_per_day"])
        late_fee = round(min(tds_amount, days_late * per_day), 2)
        explanation.append(
            f"Late return filing ({days_late} day(s) @ Rs. {per_day:,.0f}/day, capped at TDS): "
            f"Rs. {late_fee:,.2f}."
        )

    total_interest = round(interest_ded + interest_dep, 2)
    total_payable = round(tds_amount + total_interest + late_fee, 2)

    return ComplianceResult(
        tds_amount=round(tds_amount, 2),
        deposit_due_date=due_date.isoformat(),
        interest_late_deduction=interest_ded,
        months_late_deduction=months_ded,
        interest_late_deposit=interest_dep,
        months_late_deposit=months_dep,
        total_interest=total_interest,
        late_filing_fee=late_fee,
        days_late_return=days_late,
        total_payable_with_tds=total_payable,
        transition_split_applied=transition_split,
        governing_sections={
            "interest": comp["interest_section"],
            "legacy_interest": comp["legacy_interest_section"],
            "late_fee": comp["late_filing_fee_section"],
            "legacy_late_fee": comp["legacy_late_filing_fee_section"],
            "rules": comp["rules_reference"],
        },
        explanation=explanation,
    )
