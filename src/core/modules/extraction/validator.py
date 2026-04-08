"""
validator.py — Credit Application Data Validation

Validates extracted application data for completeness, correctness, and
cross-field consistency. Detects typos and suggests corrections.
"""

from typing import List, Tuple
from src.core.modules.extraction.models import (
    ApplicationProfile, FieldExtraction
)


def validate_application_data(profile: ApplicationProfile) -> ApplicationProfile:
    """
    Validate extracted application data and update validation fields.

    Args:
        profile: ApplicationProfile with extracted data

    Returns:
        Updated ApplicationProfile with validation results

    TODO:
        - Check for critical missing fields
        - Validate field formats (SSN, EIN, dates, emails, phones)
        - Check cross-field consistency
        - Detect typos and suggest corrections
        - Populate has_critical_errors, critical_errors, warnings
        - Update each FieldExtraction's validation_status
    """
    raise NotImplementedError("TODO: Implement validate_application_data")


def check_critical_fields(profile: ApplicationProfile) -> List[str]:
    """
    Check that all critical fields are present and valid.

    Critical fields:
        - Business: legal_name, ein
        - Applicant: full_name, ssn

    Args:
        profile: ApplicationProfile to check

    Returns:
        List of critical errors (empty if all OK)

    TODO:
        - Check business.legal_name is not empty
        - Check business.ein is present and valid format
        - Check applicant.full_name is not empty
        - Check applicant.ssn is present and valid format
        - Return error messages for each missing/invalid critical field
    """
    raise NotImplementedError("TODO: Implement check_critical_fields")


def validate_field_formats(profile: ApplicationProfile) -> List[str]:
    """
    Validate format of all extracted fields.

    Args:
        profile: ApplicationProfile to validate

    Returns:
        List of validation warnings

    TODO:
        - Validate SSN format: XXX-XX-XXXX
        - Validate EIN format: XX-XXXXXXX
        - Validate email format
        - Validate phone format
        - Validate dates are realistic
        - Validate currency amounts are positive
        - Return warnings for invalid formats
    """
    raise NotImplementedError("TODO: Implement validate_field_formats")


def check_cross_field_consistency(profile: ApplicationProfile) -> List[str]:
    """
    Check consistency between related fields.

    Args:
        profile: ApplicationProfile to check

    Returns:
        List of consistency warnings

    TODO:
        - Check financing_amount <= equipment_cost
        - Check guarantor ownership % sum <= 100%
        - Check signature_date is after DOB
        - Check signature_date is not in future
        - Check years_in_business is reasonable
        - Return warnings for inconsistencies
    """
    raise NotImplementedError("TODO: Implement check_cross_field_consistency")


def detect_typos_and_suggest_corrections(
    profile: ApplicationProfile,
    reference_data: dict
) -> ApplicationProfile:
    """
    Detect potential typos by comparing against reference data from reports.

    Args:
        profile: ApplicationProfile with extracted data
        reference_data: Dict with data from D&B, Middesk, etc. reports

    Returns:
        Updated ApplicationProfile with suggested corrections

    TODO:
        - Compare business.legal_name with D&B/Middesk name
        - Compare business.address with D&B/Middesk address
        - Compare applicant.full_name with Equifax/Risk Inform name
        - Use fuzzy string matching (Levenshtein distance)
        - If similarity > 80% but not exact match, suggest correction
        - Store suggestion in FieldExtraction.suggested_correction
        - Never auto-correct, only suggest
    """
    raise NotImplementedError("TODO: Implement detect_typos_and_suggest_corrections")


def fuzzy_match_name(name1: str, name2: str) -> Tuple[bool, float]:
    """
    Fuzzy match two names to detect near-matches.

    Args:
        name1: First name
        name2: Second name

    Returns:
        Tuple of (is_match, similarity_score)

    TODO:
        - Normalize names (lowercase, remove punctuation)
        - Calculate Levenshtein distance or similar metric
        - Return True if similarity > 80%
        - Return similarity score 0.0-1.0
        - Handle common variations (Jr., Sr., middle initials)
    """
    raise NotImplementedError("TODO: Implement fuzzy_match_name")


def fuzzy_match_address(addr1: str, addr2: str) -> Tuple[bool, float]:
    """
    Fuzzy match two addresses to detect near-matches.

    Args:
        addr1: First address
        addr2: Second address

    Returns:
        Tuple of (is_match, similarity_score)

    TODO:
        - Normalize addresses (remove unit numbers, standardize abbreviations)
        - Calculate similarity
        - Handle common OCR errors (O vs 0, l vs 1)
        - Return True if similarity > 75%
        - Return similarity score
    """
    raise NotImplementedError("TODO: Implement fuzzy_match_address")


def validate_ssn_format(ssn: str) -> Tuple[bool, str]:
    """
    Validate SSN format and detect obviously fake SSNs.

    Args:
        ssn: SSN string to validate

    Returns:
        Tuple of (is_valid, error_message)

    TODO:
        - Check format: XXX-XX-XXXX or XXXXXXXXX
        - Reject 000-00-0000, 123-45-6789, 111-11-1111
        - Reject SSNs starting with 000, 666, 900-999
        - Return (True, "") if valid
        - Return (False, error_msg) if invalid
    """
    raise NotImplementedError("TODO: Implement validate_ssn_format")


def validate_ein_format(ein: str) -> Tuple[bool, str]:
    """
    Validate EIN format.

    Args:
        ein: EIN string to validate

    Returns:
        Tuple of (is_valid, error_message)

    TODO:
        - Check format: XX-XXXXXXX
        - Validate first 2 digits are in valid range (01-99 excluding some)
        - Return (True, "") if valid
        - Return (False, error_msg) if invalid
    """
    raise NotImplementedError("TODO: Implement validate_ein_format")


def validate_date_format(date_str: str, field_name: str) -> Tuple[bool, str]:
    """
    Validate date format and reasonableness.

    Args:
        date_str: Date string to validate
        field_name: Name of field (for context in error message)

    Returns:
        Tuple of (is_valid, error_message)

    TODO:
        - Try parsing with multiple date formats
        - Check date is not in future (for DOB, signature_date if historical)
        - Check DOB is not impossibly old (e.g., not before 1900)
        - Check signature_date is within reasonable range
        - Return (True, "") if valid
        - Return (False, error_msg) if invalid
    """
    raise NotImplementedError("TODO: Implement validate_date_format")


def validate_email_format(email: str) -> Tuple[bool, str]:
    """
    Validate email format.

    Args:
        email: Email string to validate

    Returns:
        Tuple of (is_valid, error_message)

    TODO:
        - Use regex to validate basic email format
        - Check for @ symbol, domain, TLD
        - Detect common OCR errors
        - Return (True, "") if valid
        - Return (False, error_msg) if invalid
    """
    raise NotImplementedError("TODO: Implement validate_email_format")


def validate_phone_format(phone: str) -> Tuple[bool, str]:
    """
    Validate phone number format.

    Args:
        phone: Phone string to validate

    Returns:
        Tuple of (is_valid, error_message)

    TODO:
        - Remove formatting characters
        - Check length (10 digits for US)
        - Validate area code is not 000 or 999
        - Return (True, "") if valid
        - Return (False, error_msg) if invalid
    """
    raise NotImplementedError("TODO: Implement validate_phone_format")
