import phonenumbers

def normalize_phone(raw: str, default_region: str = "IN") -> dict:
    result = {
        "raw_value": raw,
        "normalized_value": None,
        "country_code": None,
        "national_number": None,
        "parse_status": "invalid",
        "parse_confidence": 0.0
    }
    if not raw:
        return result
        
    try:
        parsed = phonenumbers.parse(raw, default_region)
        if phonenumbers.is_valid_number(parsed):
            result["normalized_value"] = phonenumbers.format_number(
                parsed, phonenumbers.PhoneNumberFormat.E164
            )
            result["country_code"] = str(parsed.country_code)
            result["national_number"] = str(parsed.national_number)
            result["parse_status"] = "valid"
            result["parse_confidence"] = 1.0
        else:
            result["parse_status"] = "uncertain"
            result["parse_confidence"] = 0.4
    except Exception:
        result["parse_status"] = "invalid"
        result["parse_confidence"] = 0.0
        
    return result
