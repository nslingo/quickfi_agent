"""
validator.py — Credit Application Data Validation

Validates extracted application data for completeness, correctness, and
cross-field consistency. Detects typos and suggests corrections.
"""

from typing import List, Tuple, Dict, Optional
from src.core.modules.extraction.models import (
    ApplicationProfile, FieldExtraction
)
from datetime import datetime
import re

# Valid IRS EIN prefixes (imported from extractor logic)
_VALID_EIN_PREFIXES = frozenset({
    "01", "02", "03", "04", "05", "06",
    "10", "11", "12", "13", "14", "15", "16",
    "20", "21", "22", "23", "24", "25", "26", "27",
    "30", "31", "32", "33", "34", "35", "36", "37", "38", "39",
    "40", "41", "42", "43", "44", "45", "46", "47", "48",
    "50", "51", "52", "53", "54", "55", "56", "57", "58", "59",
    "60", "61", "62", "63", "64", "65", "66", "67", "68",
    "71", "72", "73", "74", "75", "76", "77",
    "80", "81", "82", "83", "84", "85", "86", "87", "88",
    "90", "91", "92", "93", "94", "95", "98", "99",
})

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
    """
    warnings = []

    # Check financing_amount <= equipment_cost
    try:
        financing = float(profile.transaction.financing_amount.value.replace(",", "").replace("$", ""))
        cost = float(profile.transaction.equipment_cost.value.replace(",", "").replace("$", ""))
        if financing > cost:
            warnings.append("Financing amount exceeds equipment cost.")
    except (ValueError, AttributeError, TypeError):
        pass

    # Check guarantor ownership % sum <= 100%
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

    # Check signature_date is after DOB
    if profile.signature.signature_date.value and profile.applicant.dob.value:
        try:
            formats = ["%m/%d/%Y", "%Y-%m-%d", "%m-%d-%Y", "%d/%m/%Y"]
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

    # Check signature_date is not in future
    if profile.signature.signature_date.value:
        try:
            formats = ["%m/%d/%Y", "%Y-%m-%d", "%m-%d-%Y", "%d/%m/%Y"]
            sig_date = None
            for fmt in formats:
                try:
                    sig_date = datetime.strptime(profile.signature.signature_date.value, fmt)
                    break
                except ValueError:
                    continue
            if sig_date:
                today = datetime.today()
                if sig_date > today:
                    warnings.append("Signature date is in the future.")
        except Exception:
            pass

    # Check years_in_business is reasonable
    if profile.business.years_in_business.value:
        try:
            years = float(profile.business.years_in_business.value)
            if years < 0:
                warnings.append("Years in business cannot be negative.")
            elif years > 200:
                warnings.append(f"Years in business ({years}) seems unreasonably high.")
        except (ValueError, AttributeError, TypeError):
            pass

    return warnings


def detect_typos_and_suggest_corrections(
    profile: ApplicationProfile,
    reference_data: Optional[Dict] = None
) -> ApplicationProfile:
    """
    Detect potential typos by comparing against reference data from reports.

    Args:
        profile: ApplicationProfile with extracted data
        reference_data: Dict with data from D&B, Middesk, etc. reports
                       Expected keys: 'business_name', 'business_address', 'applicant_name'

    Returns:
        Updated ApplicationProfile with suggested corrections
    """
    if not reference_data:
        return profile

    # Compare business legal name with reference
    if reference_data.get('business_name') and profile.business.legal_name.value:
        extracted_name = profile.business.legal_name.value
        reference_name = reference_data['business_name']

        is_match, similarity = fuzzy_match_name(extracted_name, reference_name)

        # If similar but not exact, suggest correction
        if is_match and extracted_name.lower() != reference_name.lower():
            profile.business.legal_name.suggested_correction = reference_name
            profile.business.legal_name.validation_status = "suspicious"
            profile.business.legal_name.validation_message = (
                f"Extracted name differs from reference data (similarity: {similarity:.2%}). "
                f"Consider: '{reference_name}'"
            )
            profile.warnings.append(
                f"Business name may have typo: '{extracted_name}' vs reference '{reference_name}'"
            )

    # Compare business address with reference
    if reference_data.get('business_address') and profile.business.address.value:
        extracted_addr = profile.business.address.value
        reference_addr = reference_data['business_address']

        is_match, similarity = fuzzy_match_address(extracted_addr, reference_addr)

        # If similar but not exact, suggest correction
        if is_match and extracted_addr.lower() != reference_addr.lower():
            profile.business.address.suggested_correction = reference_addr
            profile.business.address.validation_status = "suspicious"
            profile.business.address.validation_message = (
                f"Extracted address differs from reference data (similarity: {similarity:.2%}). "
                f"Consider: '{reference_addr}'"
            )
            profile.warnings.append(
                f"Business address may have typo: '{extracted_addr}' vs reference '{reference_addr}'"
            )

    # Compare applicant full name with reference
    if reference_data.get('applicant_name') and profile.applicant.full_name.value:
        extracted_name = profile.applicant.full_name.value
        reference_name = reference_data['applicant_name']

        is_match, similarity = fuzzy_match_name(extracted_name, reference_name)

        # If similar but not exact, suggest correction
        if is_match and extracted_name.lower() != reference_name.lower():
            profile.applicant.full_name.suggested_correction = reference_name
            profile.applicant.full_name.validation_status = "suspicious"
            profile.applicant.full_name.validation_message = (
                f"Extracted name differs from reference data (similarity: {similarity:.2%}). "
                f"Consider: '{reference_name}'"
            )
            profile.warnings.append(
                f"Applicant name may have typo: '{extracted_name}' vs reference '{reference_name}'"
            )

    return profile


def fuzzy_match_name(name1: str, name2: str) -> Tuple[bool, float]:
    """
    Fuzzy match two names to detect near-matches using Levenshtein distance.

    Args:
        name1: First name
        name2: Second name

    Returns:
        Tuple of (is_match, similarity_score)
    """
    if not name1 or not name2:
        return (False, 0.0)

    # Normalize names
    def normalize(name: str) -> str:
        # Lowercase and remove common suffixes
        name = name.lower().strip()
        # Remove common name suffixes
        suffixes = [" jr.", " sr.", " jr", " sr", " ii", " iii", " iv"]
        for suffix in suffixes:
            if name.endswith(suffix):
                name = name[:-len(suffix)].strip()
        # Remove punctuation except spaces
        name = re.sub(r"[^\w\s]", "", name)
        # Normalize whitespace
        name = " ".join(name.split())
        return name

    norm1 = normalize(name1)
    norm2 = normalize(name2)

    # Exact match after normalization
    if norm1 == norm2:
        return (True, 1.0)

    # Calculate Levenshtein distance
    def levenshtein_distance(s1: str, s2: str) -> int:
        if len(s1) < len(s2):
            return levenshtein_distance(s2, s1)
        if len(s2) == 0:
            return len(s1)

        previous_row = range(len(s2) + 1)
        for i, c1 in enumerate(s1):
            current_row = [i + 1]
            for j, c2 in enumerate(s2):
                # Cost of insertions, deletions, or substitutions
                insertions = previous_row[j + 1] + 1
                deletions = current_row[j] + 1
                substitutions = previous_row[j] + (c1 != c2)
                current_row.append(min(insertions, deletions, substitutions))
            previous_row = current_row

        return previous_row[-1]

    distance = levenshtein_distance(norm1, norm2)
    max_len = max(len(norm1), len(norm2))

    if max_len == 0:
        return (False, 0.0)

    similarity = 1.0 - (distance / max_len)
    is_match = similarity >= 0.80

    return (is_match, similarity)


def fuzzy_match_address(addr1: str, addr2: str) -> Tuple[bool, float]:
    """
    Fuzzy match two addresses to detect near-matches.

    Args:
        addr1: First address
        addr2: Second address

    Returns:
        Tuple of (is_match, similarity_score)
    """
    if not addr1 or not addr2:
        return (False, 0.0)

    # Normalize addresses
    def normalize_address(addr: str) -> str:
        addr = addr.lower().strip()

        # Standardize common address abbreviations
        abbreviations = {
            " street": " st", " avenue": " ave", " road": " rd",
            " boulevard": " blvd", " drive": " dr", " lane": " ln",
            " court": " ct", " place": " pl", " circle": " cir",
            " north": " n", " south": " s", " east": " e", " west": " w",
            " northeast": " ne", " northwest": " nw", " southeast": " se", " southwest": " sw",
            " apartment": " apt", " suite": " ste", " unit": " unit",
        }
        for full, abbr in abbreviations.items():
            addr = addr.replace(full, abbr)

        # Handle OCR errors
        ocr_fixes = {
            "o": "0", "l": "1", "|": "1"
        }
        # Only apply OCR fixes to numeric parts (simple heuristic)
        tokens = addr.split()
        fixed_tokens = []
        for token in tokens:
            if any(char.isdigit() for char in token):
                # Token contains digits, apply OCR fixes
                for old, new in ocr_fixes.items():
                    token = token.replace(old, new)
            fixed_tokens.append(token)
        addr = " ".join(fixed_tokens)

        # Remove punctuation
        addr = re.sub(r"[^\w\s]", "", addr)

        # Remove unit/apt/suite numbers (after #, apt, unit, ste, suite)
        addr = re.sub(r"\b(apt|unit|ste|suite|#)\s*\w+\b", "", addr, flags=re.IGNORECASE)

        # Normalize whitespace
        addr = " ".join(addr.split())
        return addr

    norm1 = normalize_address(addr1)
    norm2 = normalize_address(addr2)

    # Exact match after normalization
    if norm1 == norm2:
        return (True, 1.0)

    # Calculate token-based similarity (Jaccard)
    tokens1 = set(norm1.split())
    tokens2 = set(norm2.split())

    if not tokens1 or not tokens2:
        return (False, 0.0)

    intersection = len(tokens1 & tokens2)
    union = len(tokens1 | tokens2)

    if union == 0:
        return (False, 0.0)

    similarity = intersection / union
    is_match = similarity >= 0.75

    return (is_match, similarity)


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

    ssn = ssn.strip()

    # Check format: must be either XXX-XX-XXXX or XXXXXXXXX
    if not re.fullmatch(r"\d{3}-\d{2}-\d{4}", ssn) and not re.fullmatch(r"\d{9}", ssn):
        return (False, "SSN must be in format XXX-XX-XXXX.")

    cleaned = ssn.replace("-", "")
    
    fake_ssns = {"000000000", "111111111", "222222222", "333333333", "444444444",
                  "555555555", "666666666", "777777777", "888888888", "999999999"}
    if cleaned in fake_ssns:
        return (False, "SSN appears to be invalid or fake.")
    
    if cleaned[:3] in {"000", "666"} or 900 <= int(cleaned[:3]) <= 999:
        return (False, "SSN has an invalid area number.")
    
    return (True, "")


def validate_ein_format(ein: str) -> Tuple[bool, str]:
    """
    Validate EIN format using comprehensive IRS prefix validation.

    Args:
        ein: EIN string to validate

    Returns:
        Tuple of (is_valid, error_message)
    """
    if not ein:
        return (False, "EIN is missing.")

    cleaned = ein.replace("-", "").replace(" ", "").strip()

    if not re.fullmatch(r"\d{9}", cleaned):
        return (False, "EIN must be in format XX-XXXXXXX.")

    prefix = cleaned[:2]
    serial = cleaned[2:]

    # Check for all-zero serial number
    if serial == "0000000":
        return (False, "EIN has an invalid serial number (all zeros).")

    # Validate prefix against IRS valid prefixes
    if prefix not in _VALID_EIN_PREFIXES:
        return (False, f"EIN has an invalid IRS prefix: {prefix}.")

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
