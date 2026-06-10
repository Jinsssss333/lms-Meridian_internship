import phonenumbers
from typing import Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)

def normalize_phone(phone: str, default_region: str = "IN") -> Dict[str, Any]:
    """
    Parses, validates, and normalizes a phone number using python-phonenumbers.
    Returns a dictionary of parsed metadata.
    """
    if not phone:
        return {
            "raw_phone": phone,
            "country_code": None,
            "national_number": None,
            "phone_e164": None,
            "phone_international": None,
            "phone_national": None,
            "is_possible": False,
            "is_valid": False,
        }

    try:
        parsed = phonenumbers.parse(phone, default_region)
        is_possible = phonenumbers.is_possible_number(parsed)
        is_valid = phonenumbers.is_valid_number(parsed)

        return {
            "raw_phone": phone,
            "country_code": str(parsed.country_code) if parsed.country_code else None,
            "national_number": str(parsed.national_number) if parsed.national_number else None,
            "phone_e164": phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164) if is_valid else None,
            "phone_international": phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.INTERNATIONAL) if is_valid else None,
            "phone_national": phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.NATIONAL) if is_valid else None,
            "is_possible": is_possible,
            "is_valid": is_valid,
        }
    except phonenumbers.NumberParseException as e:
        logger.warning(f"Phone number parsing failed for {phone}: {e}")
        return {
            "raw_phone": phone,
            "country_code": None,
            "national_number": None,
            "phone_e164": None,
            "phone_international": None,
            "phone_national": None,
            "is_possible": False,
            "is_valid": False,
        }
