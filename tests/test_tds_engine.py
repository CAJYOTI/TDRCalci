from datetime import date

import pytest

from tds_calci.engine.tds import calculate_tds


def test_contractor_individual_vs_company():
    res_ind = calculate_tds("393(1)-6(i)", 50000, payee_type="individual")
    assert res_ind.applicable_rate == 1.0
    assert res_ind.tds_amount == 500.0
    assert res_ind.net_payable == 49500.0

    res_co = calculate_tds("194C", 50000, payee_type="other")
    assert res_co.section_code == "393(1)-6(i)"
    assert res_co.applicable_rate == 2.0
    assert res_co.tds_amount == 1000.0


def test_contractor_below_single_and_annual_threshold():
    res = calculate_tds("393(1)-6(i)", 25000, prior_ytd_amount=50000)
    assert res.threshold_exceeded is False
    assert res.tds_amount == 0.0


def test_purchase_of_goods_excess_only_and_no_pan():
    # Gross 60L, threshold 50L -> 0.1% on 10L = 1,000
    res = calculate_tds("393(1)-8(ii)", 6000000)
    assert res.threshold_exceeded is True
    assert res.tds_amount == 1000.0

    # Without PAN -> 5% special rate under Sec 397 on excess 10L = 50,000
    res_nopan = calculate_tds("393(1)-8(ii)", 6000000, pan_available=False)
    assert res_nopan.no_pan_applied is True
    assert res_nopan.applicable_rate == 5.0
    assert res_nopan.tds_amount == 50000.0


def test_professional_fee_gst_excluded_and_no_pan():
    # Gross 1,18,000 with 18,000 GST -> taxable 1,00,000 @ 10% = 10,000
    res = calculate_tds("194J(b)", 118000, gst_amount=18000)
    assert res.section_code == "393(1)-6(iii)-prof"
    assert res.taxable_amount == 100000.0
    assert res.tds_amount == 10000.0
    assert res.net_payable == 108000.0

    # No PAN -> 20%
    res_nopan = calculate_tds("393(1)-6(iii)-prof", 100000, pan_available=False)
    assert res_nopan.applicable_rate == 20.0
    assert res_nopan.tds_amount == 20000.0


def test_senior_citizen_bank_interest_threshold():
    res_reg = calculate_tds("393(1)-5(ii)", 80000, is_senior_citizen=False)
    assert res_reg.threshold_exceeded is True
    assert res_reg.tds_amount == 8000.0

    res_sr = calculate_tds("393(1)-5(ii)", 80000, is_senior_citizen=True)
    assert res_sr.threshold_exceeded is False
    assert res_sr.tds_amount == 0.0


def test_transition_date_governing_act():
    res_old = calculate_tds("393(1)-6(iii)-prof", 100000, transaction_date=date(2026, 3, 28))
    assert "1961" in res_old.governing_act

    res_new = calculate_tds("393(1)-6(iii)-prof", 100000, transaction_date=date(2026, 4, 1))
    assert "2025" in res_new.governing_act


def test_partner_remuneration_194t_mapping():
    res = calculate_tds("194T", 30000)
    assert res.section_code == "393(3)-partner"
    assert res.applicable_rate == 10.0
    assert res.tds_amount == 3000.0


def test_vda_crypto_specified_person_threshold():
    res_gen = calculate_tds("393(1)-8(vi)", 30000, is_specified_person=False)
    assert res_gen.threshold_exceeded is True
    assert res_gen.tds_amount == 300.0

    res_spec = calculate_tds("393(1)-8(vi)", 30000, is_specified_person=True)
    assert res_spec.threshold_exceeded is False
    assert res_spec.tds_amount == 0.0


