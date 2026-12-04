from tds_calci.engine.salary import calculate_salary_tds


def test_new_regime_nil_upto_12_75_lakh():
    res = calculate_salary_tds(1275000, regime="new")
    assert res.standard_deduction == 75000
    assert res.taxable_income == 1200000
    assert res.annual_tds == 0.0
    assert res.monthly_tds == 0.0


def test_new_regime_above_rebate():
    # 20,75,000 gross -> 20,00,000 taxable
    # 0-4L: 0, 4-8L: 20k, 8-12L: 40k, 12-16L: 60k, 16-20L: 80k = 2,00,000 + 4% cess = 2,08,000
    res = calculate_salary_tds(2075000, regime="new")
    assert res.slab_tax == 200000.0
    assert res.health_education_cess == 8000.0
    assert res.annual_tds == 208000.0


def test_old_regime_with_deductions():
    res = calculate_salary_tds(1000000, regime="old", other_deductions=150000)
    # 10L - 50k std - 1.5L = 8L taxable -> 0-2.5L: 0, 2.5-5L: 12.5k, 5-8L: 60k = 72.5k + 4% = 75.4k
    assert res.taxable_income == 800000.0
    assert res.slab_tax == 72500.0
    assert res.annual_tds == 75400.0
