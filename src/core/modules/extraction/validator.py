"""
validator.py — Credit Application Data Validation

Validates extracted application data for completeness, correctness, and
cross-field consistency. Detects typos and suggests corrections.
"""

from typing import List, Tuple
from src.core.modules.extraction.models import (
    ApplicationProfile, FieldExtraction
)
from datetime import datetime
import re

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
    critical_errors = check_critical_fields(profile)
    profile.critical_errors = critical_errors
    profile.has_critical_errors = len(critical_errors) > 0

    warnings = []
    warnings.extend(validate_field_formats(profile))
    warnings.extend(check_cross_field_consistency(profile))
    profile.warnings = warnings

    return profile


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
    errors = []

    if not profile.business.legal_name.value:
        errors.append("Critical field missing: Business legal name.")
    
    if not profile.business.ein.value:
        errors.append("Critical field missing: Business EIN.")
    else:
        valid, msg = validate_ein_format(profile.business.ein.value)
        if not valid:
            errors.append(f"Critical field invalid: EIN — {msg}")

    if not profile.applicant.full_name.value:
        errors.append("Critical field missing: Applicant full name.")
    
    if not profile.applicant.ssn.value:
        errors.append("Critical field missing: Applicant SSN.")
    else:
        valid, msg = validate_ssn_format(profile.applicant.ssn.value)
        if not valid:
            errors.append(f"Critical field invalid: SSN — {msg}")

    return errors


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
    warnings = []

    def warn(valid, msg):
        if not valid:
            warnings.append(msg)

    # SSN (applicant)
    if profile.applicant.ssn.value:
        valid, msg = validate_ssn_format(profile.applicant.ssn.value)
        warn(valid, f"Applicant SSN: {msg}")

    # EIN
    if profile.business.ein.value:
        valid, msg = validate_ein_format(profile.business.ein.value)
        warn(valid, f"Business EIN: {msg}")

    # Emails
    for label, field in [
        ("Applicant email", profile.applicant.email),
        ("Business email", profile.business.email),
        ("Dealer email", profile.dealer.email),
    ]:
        if field.value:
            valid, msg = validate_email_format(field.value)
            warn(valid, f"{label}: {msg}")

    # Phones
    for label, field in [
        ("Applicant phone", profile.applicant.phone),
        ("Business phone", profile.business.phone),
        ("Dealer phone", profile.dealer.phone),
    ]:
        if field.value:
            valid, msg = validate_phone_format(field.value)
            warn(valid, f"{label}: {msg}")

    # Dates
    for label, field in [
        ("Applicant DOB", profile.applicant.dob),
        ("Signature date", profile.signature.signature_date),
    ]:
        if field.value:
            valid, msg = validate_date_format(field.value, label)
            warn(valid, msg)

    return warnings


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
    warnings = []

    try:
        financing = float(profile.transaction.financing_amount.value.replace(",", "").replace("$", ""))
        cost = float(profile.transaction.equipment_cost.value.replace(",", "").replace("$", ""))
        if financing > cost:
            warnings.append("Financing amount exceeds equipment cost.")
    except (ValueError, AttributeError, TypeError):
        pass

    try:
        total_ownership = sum(
            float(g.ownership_percent.value.replace("%", "").strip())
            for g in profile.guarantors
            if g.ownership_percent.value
        )
        if total_ownership > 100:
            warnings.append(f"Total guarantor ownership ({total_ownership}%) exceeds 100%.")
    except (ValueError, AttributeError, TypeError):
        pass

    if profile.signature.signature_date.value and profile.applicant.dob.value:
        try:
            formats = ["%m/%d/%Y", "%Y-%m-%d", "%m-%d-%Y"]
            sig_date = dob_date = None
            for fmt in formats:
                try:
                    sig_date = datetime.strptime(profile.signature.signature_date.value, fmt)
                    dob_date = datetime.strptime(profile.applicant.dob.value, fmt)
                    break
                except ValueError:
                    continue
            if sig_date and dob_date and sig_date <= dob_date:
                warnings.append("Signature date is not after applicant date of birth.")
        except Exception:
            pass

    return warnings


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
    if not ssn:
        return (False, "SSN is missing.")
    
    cleaned = ssn.replace("-", "").strip()
    
    if not re.fullmatch(r"\d{9}", cleaned):
        return (False, "SSN must be in format XXX-XX-XXXX.")
    
    fake_ssns = {"000000000", "123456789", "111111111"}
    if cleaned in fake_ssns:
        return (False, "SSN appears to be invalid or fake.")
    
    if cleaned[:3] in {"000", "666"} or 900 <= int(cleaned[:3]) <= 999:
        return (False, "SSN has an invalid area number.")
    
    return (True, "")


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
    if not ein:
        return (False, "EIN is missing.")
    
    cleaned = ein.replace("-", "").strip()
    
    if not re.fullmatch(r"\d{9}", cleaned):
        return (False, "EIN must be in format XX-XXXXXXX.")
    
    prefix = int(cleaned[:2])
    invalid_prefixes = {0, 7, 8, 9}
    if prefix in invalid_prefixes:
        return (False, f"EIN has an invalid prefix: {cleaned[:2]}.")
    
    return (True, "")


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
    if not date_str:
        return (False, f"{field_name} is missing.")
    
    formats = ["%m/%d/%Y", "%Y-%m-%d", "%m-%d-%Y", "%d/%m/%Y"]
    parsed = None
    for fmt in formats:
        try:
            parsed = datetime.strptime(date_str.strip(), fmt)
            break
        except ValueError:
            continue
    
    if not parsed:
        return (False, f"{field_name} could not be parsed as a valid date.")
    
    today = datetime.today()
    if parsed.year < 1900:
        return (False, f"{field_name} is before 1900, which is not valid.")
    if parsed > today:
        return (False, f"{field_name} cannot be in the future.")
    
    return (True, "")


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
    if not email:
        return (False, "Email is missing.")
    
    pattern = r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$"
    if not re.fullmatch(pattern, email.strip()):
        return (False, f"'{email}' is not a valid email address.")
    
    return (True, "")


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
    if not phone:
        return (False, "Phone number is missing.")
    
    cleaned = re.sub(r"[\s\-().+]", "", phone)
    
    if not re.fullmatch(r"\d{10}", cleaned):
        return (False, "Phone number must be 10 digits.")
    
    if cleaned[:3] in {"000", "999"}:
        return (False, "Phone number has an invalid area code.")
    
    return (True, "")
