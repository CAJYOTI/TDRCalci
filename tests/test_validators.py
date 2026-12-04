from tds_calci.engine.validators import validate_gstin, validate_pan, validate_tan


def test_pan_validation():
    ok = validate_pan("AABCA1234C")
    assert ok.valid is True
    assert ok.entity_type == "Company"

    bad = validate_pan("INVALID123")
    assert bad.valid is False


def test_tan_validation():
    assert validate_tan("MUMM12345A").valid is True
    assert validate_tan("1234567890").valid is False


def test_gstin_validation():
    # Known valid GSTIN checksum example: 27AAPFU0939F1ZV
    ok = validate_gstin("27AAPFU0939F1ZV")
    assert ok.valid is True
    assert ok.entity_type == "Firm / LLP"
    assert ok.state_name == "Maharashtra"
    assert ok.embedded_pan == "AAPFU0939F"

    bad_chk = validate_gstin("27AAPFU0939F1ZA")
    assert bad_chk.valid is False
