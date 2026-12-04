"""Non-salary TDS calculation engine under Section 393 of the Income-tax Act, 2025."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date
from typing import Any

from tds_calci.rules.store import RuleStore, get_default_store


@dataclass(frozen=True)
class TDSCalculationResult:
    section_code: str
    act_section: str
    legacy_section: str
    category: str
    governing_act: str
    gross_amount: float
    gst_excluded: float
    taxable_amount: float
    applicable_rate: float
    tds_amount: float
    net_payable: float
    threshold_applied: float | None
    threshold_exceeded: bool
    no_pan_applied: bool
    return_form: str
    source_url: str
    explanation: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _select_base_rate(rule: dict[str, Any], payee_type: str, override_rate: float | None) -> float:
    if override_rate is not None:
        return float(override_rate)
    rates = rule["rates"]
    if payee_type in ("individual", "huf", "individual_huf") and "individual_huf" in rates:
        return float(rates["individual_huf"])
    if payee_type == "other" and "other" in rates:
        return float(rates["other"])
    return float(rates["default"])


def _check_thresholds(
    rule: dict[str, Any],
    taxable_amount: float,
    prior_ytd_amount: float,
    is_senior_citizen: bool,
    is_specified_person: bool = False,
) -> tuple[bool, float | None, float, str]:
    """Return (exceeded, threshold_value, base_for_tds, reason)."""
    if rule.get("threshold_monthly") is not None:
        thresh = float(rule["threshold_monthly"])
        exceeded = taxable_amount > thresh
        return exceeded, thresh, taxable_amount if exceeded else 0.0, (
            f"Monthly threshold Rs. {thresh:,.0f}: "
            f"{'exceeded' if exceeded else 'not exceeded'} (amount Rs. {taxable_amount:,.2f})."
        )

    if rule.get("threshold_single") is not None and rule.get("threshold_annual") is None:
        thresh = float(rule["threshold_single"])
        # Property transfer 393(1)-3(i) triggers at >= Rs. 50 lakh
        exceeded = taxable_amount >= thresh if rule["code"] == "393(1)-3(i)" else taxable_amount > thresh
        return exceeded, thresh, taxable_amount if exceeded else 0.0, (
            f"Single transaction threshold Rs. {thresh:,.0f}: "
            f"{'triggered' if exceeded else 'not triggered'}."
        )

    annual_thresh = rule.get("threshold_annual")
    if is_senior_citizen and rule.get("threshold_annual_senior") is not None:
        annual_thresh = rule["threshold_annual_senior"]
    elif is_specified_person and rule.get("threshold_annual_specified_person") is not None:
        annual_thresh = rule["threshold_annual_specified_person"]

    single_thresh = rule.get("threshold_single")
    cumulative = prior_ytd_amount + taxable_amount

    if single_thresh is not None and annual_thresh is not None:
        s_val = float(single_thresh)
        a_val = float(annual_thresh)
        exceeded = taxable_amount > s_val or cumulative > a_val
        return exceeded, a_val, taxable_amount if exceeded else 0.0, (
            f"Single threshold Rs. {s_val:,.0f} / Annual aggregate Rs. {a_val:,.0f}: "
            f"cumulative Rs. {cumulative:,.2f} -> {'TDS applies' if exceeded else 'exempt'}."
        )

    if annual_thresh is not None:
        a_val = float(annual_thresh)
        if a_val == 0:
            return True, 0.0, taxable_amount, "Nil threshold: TDS applies from first rupee."
        exceeded = cumulative > a_val
        if not exceeded:
            return False, a_val, 0.0, (
                f"Annual threshold Rs. {a_val:,.0f}: cumulative Rs. {cumulative:,.2f} <= threshold (exempt)."
            )
        if rule.get("threshold_excess_only"):
            excess_base = min(taxable_amount, cumulative - a_val)
            return True, a_val, max(0.0, excess_base), (
                f"Threshold Rs. {a_val:,.0f} (excess-only rule): TDS applies on Rs. {excess_base:,.2f}."
            )
        return True, a_val, taxable_amount, (
            f"Annual threshold Rs. {a_val:,.0f} exceeded (cumulative Rs. {cumulative:,.2f})."
        )

    return True, None, taxable_amount, "No monetary threshold; TDS applies."


def calculate_tds(
    section: str,
    amount: float,
    *,
    payee_type: str = "other",
    pan_available: bool = True,
    is_senior_citizen: bool = False,
    is_specified_person: bool = False,
    prior_ytd_amount: float = 0.0,
    gst_amount: float = 0.0,
    lower_deduction_rate: float | None = None,
    transaction_date: date | None = None,
    store: RuleStore | None = None,
) -> TDSCalculationResult:
    """Calculate TDS under Section 393 of the Income-tax Act, 2025."""
    if amount < 0:
        raise ValueError("Amount cannot be negative.")
    if prior_ytd_amount < 0:
        raise ValueError("Prior YTD amount cannot be negative.")
    if gst_amount < 0 or gst_amount > amount:
        raise ValueError("GST amount must be between 0 and gross amount.")

    active_store = store or get_default_store()
    rule = active_store.find_section(section)
    explanation: list[str] = []

    tx_date = transaction_date or date(2026, 4, 1)
    if tx_date < date(2026, 4, 1):
        governing_act = f"Income-tax Act, 1961 (Legacy Section {rule['legacy_section']})"
        explanation.append(
            f"Transaction date {tx_date.isoformat()} is before 2026-04-01 -> governed by {governing_act}."
        )
    else:
        governing_act = f"{active_store.act} ({rule['act_section']})"
        explanation.append(
            f"Transaction date {tx_date.isoformat()} >= 2026-04-01 -> governed by {governing_act} "
            f"(replaces {rule['legacy_section']})."
        )

    taxable_amount = round(amount - gst_amount, 2)
    if gst_amount > 0:
        explanation.append(
            f"Excluded separately shown GST of Rs. {gst_amount:,.2f} -> taxable base Rs. {taxable_amount:,.2f}."
        )

    exceeded, thresh_val, base_for_tds, thresh_msg = _check_thresholds(
        rule, taxable_amount, prior_ytd_amount, is_senior_citizen, is_specified_person
    )
    explanation.append(thresh_msg)

    base_rate = _select_base_rate(rule, payee_type.lower(), lower_deduction_rate)
    no_pan_applied = False
    applicable_rate = base_rate

    if not pan_available:
        no_pan_cfg = active_store.no_pan_rule
        special = no_pan_cfg.get("special_rates_percent", {})
        penalty_rate = float(special.get(rule["code"], no_pan_cfg["default_rate_percent"]))
        if penalty_rate > base_rate:
            applicable_rate = penalty_rate
            no_pan_applied = True
            explanation.append(
                f"PAN missing/inoperative ({no_pan_cfg['section']}): rate raised from {base_rate}% to {applicable_rate}%."
            )

    if not exceeded:
        applicable_rate_out = 0.0
        tds_amount = 0.0
    else:
        applicable_rate_out = applicable_rate
        tds_amount = round(base_for_tds * applicable_rate / 100.0, 2)
        explanation.append(
            f"Computed TDS: {applicable_rate}% of Rs. {base_for_tds:,.2f} = Rs. {tds_amount:,.2f}."
        )

    net_payable = round(amount - tds_amount, 2)

    return TDSCalculationResult(
        section_code=rule["code"],
        act_section=rule["act_section"],
        legacy_section=rule["legacy_section"],
        category=rule["category"],
        governing_act=governing_act,
        gross_amount=round(amount, 2),
        gst_excluded=round(gst_amount, 2),
        taxable_amount=taxable_amount,
        applicable_rate=applicable_rate_out,
        tds_amount=tds_amount,
        net_payable=net_payable,
        threshold_applied=thresh_val,
        threshold_exceeded=exceeded,
        no_pan_applied=no_pan_applied,
        return_form=rule["return_form"],
        source_url=rule["source_url"],
        explanation=explanation,
    )
