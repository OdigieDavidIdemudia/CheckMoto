from app.vin import check_digit_ok, validate_vin


def test_letters_p_to_z_transliterate_per_iso_3779() -> None:
    # 2016 Mercedes-Benz C300 from the CarHaki sample report. Its check digit
    # (position 9 = "3") is valid, and NHTSA vPIC confirms it. The P-Z range
    # uses P=7 R=9 S=2 T=3 U=4 V=5 W=6 X=7 Y=8 Z=9.
    assert check_digit_ok("55SWF4JB3GU099875")
    assert validate_vin("55SWF4JB3GU099875") == (True, [])


def test_known_north_american_vin_still_valid() -> None:
    assert validate_vin("1HGCM82633A004352") == (True, [])


def test_tampered_check_digit_is_flagged() -> None:
    _, warnings = validate_vin("55SWF4JB8GU099875")
    assert any("Check digit" in warning for warning in warnings), warnings
