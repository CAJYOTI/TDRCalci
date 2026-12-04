from datetime import date

from tds_calci.engine.compliance import calculate_compliance, get_deposit_due_date, get_return_due_date


def test_due_dates():
    assert get_deposit_due_date(date(2026, 4, 15)) == date(2026, 5, 7)
    assert get_deposit_due_date(date(2026, 3, 20)) == date(2026, 4, 30)
    assert get_deposit_due_date(date(2026, 3, 20), is_government_deductor=True) == date(2026, 4, 7)
    assert get_deposit_due_date(date(2026, 4, 10), is_challan_cum_statement=True) == date(2026, 5, 30)
    assert get_return_due_date("Q1", 2026) == date(2026, 7, 31)
    assert get_return_due_date("Q4", 2026) == date(2027, 5, 31)


def test_interest_and_late_fee_capped():
    res = calculate_compliance(
        tds_amount=10000,
        deductible_date=date(2026, 4, 10),
        deduction_date=date(2026, 4, 10),
        deposit_date=date(2026, 5, 20),
        return_due_date=date(2026, 7, 31),
        return_filed_date=date(2026, 8, 10),
    )
    # Deducted Apr 10, deposited May 20 -> 2 months @ 1.5% = 300
    assert res.months_late_deposit == 2
    assert res.interest_late_deposit == 300.0
    # 10 days late @ 200/day = 2000
    assert res.days_late_return == 10
    assert res.late_filing_fee == 2000.0
    assert res.total_payable_with_tds == 12300.0


def test_transition_split_flag():
    res = calculate_compliance(
        tds_amount=10000,
        deductible_date=date(2026, 1, 15),
        deduction_date=date(2026, 1, 15),
        deposit_date=date(2026, 5, 10),
    )
    assert res.transition_split_applied is True
