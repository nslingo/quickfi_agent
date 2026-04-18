"""
extractor.py — Credit Application Data Extraction

Extracts structured data from Credit Application PDFs using pattern matching,
OCR, and optional LLM-based extraction for complex fields.
"""

import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Dict, List, Optional, Tuple

from src.core.modules.extraction.models import (
    ApplicationProfile, DealerInfo, BusinessInfo, ApplicantInfo,
    TransactionInfo, GuarantorInfo, SignatureInfo, FieldExtraction
)
import uuid

# Valid IRS EIN prefixes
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

# OCR common character-to-digit substitutions
_OCR_DIGIT_MAP = str.maketrans("OoIl|[]", "00111  ")


def extract_credit_application(
    doc_id: str,
    filename: str,
    raw_text: str,
    pdf_path: Optional[str] = None
) -> ApplicationProfile:
    """
    Main entry point for extracting structured data from Credit Application.

    Args:
        doc_id: Document ID from DocumentRecord
        filename: Original filename
        raw_text: Extracted text from PDF
        pdf_path: Optional path to PDF for advanced extraction

    Returns:
        ApplicationProfile with all extracted fields

    TODO:
        - Call each section extractor (dealer, business, applicant, etc.)
        - Detect if applicant is also guarantor (compare names/SSN/DOB)
        - Set guarantor_present flag
        - Populate extraction_timestamp
        - Return complete ApplicationProfile
    """
    raise NotImplementedError("TODO: Implement extract_credit_application")


def extract_dealer_info(text: str) -> DealerInfo:
    """
    Extract dealer information from credit application text.

    Args:
        text: Full text of credit application

    Returns:
        DealerInfo with all fields populated

    TODO:
        - Look for "DEALER NAME", "DEALER CONTACT" sections
        - Use regex to extract dealer name, contact, phone, email, address
        - Handle multi-line addresses
        - Set confidence scores based on pattern match strength
        - Mark source_page and source_position for each field
    """
    raise NotImplementedError("TODO: Implement extract_dealer_info")


def extract_business_info(text: str) -> BusinessInfo:
    """
    Extract business/company information from credit application.

    Args:
        text: Full text of credit application

    Returns:
        BusinessInfo with all fields populated

    TODO:
        - Find "COMPANY LEGAL NAME", "DBA", "BUSINESS ADDRESS" sections
        - Extract EIN (format: XX-XXXXXXX) - CRITICAL FIELD
        - Extract business type (LLC, Corporation, Partnership, etc.)
        - Extract years in business (numeric)
        - Extract employee count
        - Validate EIN format
        - Mark critical fields (legal_name, ein)
        - Handle missing vs. blank fields differently
    """
    raise NotImplementedError("TODO: Implement extract_business_info")


def extract_applicant_info(text: str) -> ApplicantInfo:
    """
    Extract applicant information from credit application.

    Args:
        text: Full text of credit application

    Returns:
        ApplicantInfo with all fields populated

    TODO:
        - Find "APPLICANT" section
        - Extract full name - CRITICAL FIELD
        - Extract title/position
        - Extract personal address (different from business address)
        - Extract SSN (format: XXX-XX-XXXX) - CRITICAL FIELD
        - Extract DOB (various date formats)
        - Validate SSN format
        - Validate DOB is realistic (not future, not impossibly old)
        - Mark critical fields
    """
    raise NotImplementedError("TODO: Implement extract_applicant_info")


def extract_transaction_info(text: str) -> TransactionInfo:
    """
    Extract transaction/financing details from credit application.

    Args:
        text: Full text of credit application

    Returns:
        TransactionInfo with all fields populated

    TODO:
        - Find "TRANSACTION INFORMATION" or "EQUIPMENT" section
        - Extract equipment type/description
        - Extract equipment cost (parse currency: $X,XXX.XX)
        - Extract financing amount requested
        - Extract vendor/seller name
        - Extract down payment if present
        - Convert currency strings to numeric values
        - Validate financing amount <= equipment cost
    """
    raise NotImplementedError("TODO: Implement extract_transaction_info")


def extract_guarantor_info(text: str) -> List[GuarantorInfo]:
    """
    Extract guarantor information from credit application.

    Note: Guarantor section may be missing or partially filled.

    Args:
        text: Full text of credit application

    Returns:
        List of GuarantorInfo (can be empty if no guarantor)

    TODO:
        - Look for "GUARANTOR", "PERSONAL GUARANTEE" sections
        - Support multiple guarantors (some apps have 2-3)
        - Extract name, address, SSN, DOB, ownership %, phone, email
        - Handle partial entries (some fields filled, others blank)
        - If entire section is blank, return empty list
        - If some fields present, extract what's available and flag missing
        - Validate ownership % adds up to <=100% across guarantors
    """
    raise NotImplementedError("TODO: Implement extract_guarantor_info")


def extract_signature_info(text: str) -> SignatureInfo:
    """
    Extract electronic signature verification information.

    Args:
        text: Full text of credit application

    Returns:
        SignatureInfo with signature details

    TODO:
        - Find "ELECTRONIC SIGNATURE", "VERIFICATION" section
        - Extract signer name
        - Extract signature date
        - Extract IP address if present
        - Extract verification status
        - Validate date format
        - Check if signature date is reasonable (not future, not too old)
    """
    raise NotImplementedError("TODO: Implement extract_signature_info")


def detect_applicant_is_guarantor(
    applicant: ApplicantInfo,
    guarantors: List[GuarantorInfo]
) -> bool:
    """
    Detect if the applicant is also listed as a guarantor.

    Args:
        applicant: Applicant information
        guarantors: List of guarantors

    Returns:
        True if applicant matches any guarantor

    TODO:
        - Compare applicant name with each guarantor name (fuzzy match)
        - Compare SSN (exact match if both present)
        - Compare DOB (exact match if both present)
        - If 2+ of (name, SSN, DOB) match, return True
        - Use fuzzy string matching for names (handle typos)
    """
    raise NotImplementedError("TODO: Implement detect_applicant_is_guarantor")


# ============================================================================
# Helper Functions for Pattern Matching
# ============================================================================

def extract_field_with_pattern(
    text: str,
    patterns: List[str],
    field_name: str,
    is_critical: bool = False,
    page_num: Optional[int] = None
) -> FieldExtraction:
    """
    Generic field extraction using regex patterns.

    Args:
        text: Text to search
        patterns: List of regex patterns to try
        field_name: Name of field (for debugging)
        is_critical: Whether this field is critical
        page_num: Page number where found

    Returns:
        FieldExtraction with value and metadata

    TODO:
        - Try each pattern in order
        - Return first successful match
        - Set confidence based on pattern strength
        - Handle multi-line matches
        - Trim whitespace from extracted value
        - Set source_page and source_position
    """
    if not text or not patterns:
        return FieldExtraction(
            value=None, confidence=0.0, source_page=page_num,
            is_critical=is_critical, validation_status="missing",
            validation_message=f"No match for {field_name}",
        )

    for i, pattern in enumerate(patterns):
        try:
            rx = re.compile(pattern, re.IGNORECASE | re.MULTILINE | re.DOTALL)
        except re.error:
            continue
        m = rx.search(text)
        if not m:
            continue
        if m.lastindex:
            val = m.group(1).strip()
            span = m.span(1)
        else:
            val = m.group(0).strip()
            span = m.span(0)
        if not val:
            continue
        confidence = 1.0 if m.lastindex else 0.9
        return FieldExtraction(
            value=val,
            confidence=confidence,
            source_page=page_num,
            source_position=f"{span[0]}:{span[1]}",
            is_critical=is_critical,
            validation_status="valid",
        )

    return FieldExtraction(
        value=None, confidence=0.0, source_page=page_num,
        is_critical=is_critical, validation_status="missing",
        validation_message=f"No match for {field_name}",
    )


def extract_ssn(text: str, section_name: str = "applicant") -> FieldExtraction:
    """
    Extract and validate SSN from text.

    Args:
        text: Text containing SSN
        section_name: Which section (for error messages)

    Returns:
        FieldExtraction with SSN or validation error

    TODO:
        - Match SSN patterns: XXX-XX-XXXX or XXXXXXXXX
        - Validate format
        - Check for obviously fake SSNs (000-00-0000, 123-45-6789)
        - Redact in logs for security
        - Mark as critical field
    """
    if not text:
        return FieldExtraction(
            value=None, confidence=0.0, is_critical=True,
            validation_status="missing",
            validation_message=f"No SSN found in {section_name}",
        )

    def _ssn_groups_valid(area, group, serial):
        if area == "000" or group == "00" or serial == "0000":
            return False
        if area == "666" or area.startswith("9"):
            return False
        if area == "078" and group == "05" and serial == "1120":
            return False
        if area == "219" and group == "09" and serial == "9999":
            return False
        return True

    def _normalize_ssn(digits):
        if len(digits) != 9 or not digits.isdigit():
            return None
        a, g, s = digits[:3], digits[3:5], digits[5:]
        if not _ssn_groups_valid(a, g, s):
            return None
        return f"{a}-{g}-{s}"

    ssn_patterns = [
        (re.compile(r"\b(\d{3})[-\s./](\d{2})[-\s./](\d{4})\b"), 1.0),
        (re.compile(r"\b(\d{9})\b"), 0.8),
    ]

    best = None
    for rx, base_conf in ssn_patterns:
        for m in rx.finditer(text):
            if m.lastindex == 3:
                digits = m.group(1) + m.group(2) + m.group(3)
            else:
                digits = m.group(1)
            span = m.span(0)
            conf = base_conf
            status = "valid"
            msg = None

            normalized = _normalize_ssn(digits)

            # Try OCR correction if direct normalization fails
            if normalized is None:
                cleaned = re.sub(r"\D", "", digits.translate(_OCR_DIGIT_MAP))
                if len(cleaned) == 9:
                    normalized = _normalize_ssn(cleaned)
                    if normalized:
                        conf = min(0.85, base_conf * 0.8)
                        status = "suspicious"
                        msg = "Possible OCR correction applied"

            if normalized is None:
                if digits in ("000000000", "123456789"):
                    return FieldExtraction(
                        value=None, confidence=0.0,
                        source_position=f"{span[0]}:{span[1]}",
                        is_critical=True, validation_status="invalid",
                        validation_message=f"Placeholder SSN in {section_name}",
                    )
                continue

            fe = FieldExtraction(
                value=normalized, confidence=conf,
                source_position=f"{span[0]}:{span[1]}",
                is_critical=True, validation_status=status,
                validation_message=msg,
            )
            if best is None or conf > best.confidence:
                best = fe

    if best:
        return best

    return FieldExtraction(
        value=None, confidence=0.0, is_critical=True,
        validation_status="missing",
        validation_message=f"No valid SSN found in {section_name}",
    )


def extract_ein(text: str) -> FieldExtraction:
    """
    Extract and validate EIN (Employer Identification Number).

    Args:
        text: Text containing EIN

    Returns:
        FieldExtraction with EIN or validation error

    TODO:
        - Match EIN patterns: XX-XXXXXXX
        - Validate format (first 2 digits valid range)
        - Mark as critical field
    """
    if not text:
        return FieldExtraction(
            value=None, confidence=0.0, is_critical=True,
            validation_status="missing",
            validation_message="No EIN found",
        )

    def _ein_valid(prefix, serial):
        if not prefix.isdigit() or not serial.isdigit():
            return False
        if prefix not in _VALID_EIN_PREFIXES:
            return False
        if serial == "0000000":
            return False
        return True

    rx = re.compile(r"\b(\d{2})[-\s]?(\d{7})\b")
    best = None

    for m in rx.finditer(text):
        prefix, serial = m.group(1), m.group(2)
        span = m.span(0)
        conf = 1.0 if ("-" in m.group(0) or " " in m.group(0)) else 0.85

        if not _ein_valid(prefix, serial):
            cleaned = re.sub(r"\D", "", (prefix + serial).translate(_OCR_DIGIT_MAP))
            if len(cleaned) == 9:
                p2, s2 = cleaned[:2], cleaned[2:]
                if _ein_valid(p2, s2):
                    prefix, serial = p2, s2
                    conf = min(0.8, conf * 0.85)
                else:
                    continue
            else:
                continue

        value = f"{prefix}-{serial}"
        fe = FieldExtraction(
            value=value, confidence=conf,
            source_position=f"{span[0]}:{span[1]}",
            is_critical=True, validation_status="valid",
        )
        if best is None or conf > best.confidence:
            best = fe

    if best:
        return best

    return FieldExtraction(
        value=None, confidence=0.0, is_critical=True,
        validation_status="invalid",
        validation_message="No EIN with valid IRS prefix found",
    )


def extract_date(text: str, field_name: str) -> FieldExtraction:
    """
    Extract and parse date from various formats.

    Args:
        text: Text containing date
        field_name: Name of date field

    Returns:
        FieldExtraction with parsed date

    TODO:
        - Support multiple date formats: MM/DD/YYYY, MM-DD-YYYY, etc.
        - Parse to standard ISO format
        - Validate date is realistic (not future for DOB, not too old, etc.)
        - Handle common OCR errors in dates (O vs 0, l vs 1)
    """
    if not text:
        return FieldExtraction(
            value=None, confidence=0.0,
            validation_status="missing",
            validation_message=f"No date found for {field_name}",
        )

    date_formats = (
        "%m/%d/%Y", "%m/%d/%y", "%m-%d-%Y", "%m-%d-%y",
        "%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y",
        "%b %d, %Y", "%b %d %Y", "%B %d, %Y", "%B %d %Y",
        "%d-%b-%Y", "%d %b %Y",
    )

    date_re = re.compile(
        r"\b("
        r"\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|"
        r"\d{4}-\d{1,2}-\d{1,2}|"
        r"[A-Za-z]{3,9}\.?\s+\d{1,2},?\s+\d{4}|"
        r"\d{1,2}[-\s][A-Za-z]{3,9}[-\s]\d{2,4}"
        r")\b"
    )

    for m in date_re.finditer(text):
        raw = m.group(1).strip()
        token = raw.translate(_OCR_DIGIT_MAP).strip()
        span = m.span(1)

        for fmt in date_formats:
            try:
                dt = datetime.strptime(token, fmt)
                if dt.year < 1950 and "%y" in fmt:
                    dt = dt.replace(year=dt.year + 100)
                iso = dt.date().isoformat()

                conf = 0.95 if fmt.startswith("%d/") else 1.0
                status = "valid"
                msg = None

                if fmt.startswith("%d/"):
                    msg = "Ambiguous d/m vs m/d format"

                today = datetime.now().date()
                parsed = dt.date()
                low = field_name.lower()
                if "dob" in low or "birth" in low:
                    if parsed > today:
                        status = "invalid"
                        msg = "DOB cannot be in the future"
                        conf *= 0.7
                    elif (today.year - parsed.year) > 120:
                        status = "suspicious"
                        msg = "DOB over 120 years ago"
                        conf *= 0.7

                return FieldExtraction(
                    value=iso, confidence=conf,
                    source_position=f"{span[0]}:{span[1]}",
                    validation_status=status,
                    validation_message=msg,
                )
            except ValueError:
                continue

    return FieldExtraction(
        value=None, confidence=0.0,
        validation_status="missing",
        validation_message=f"No parseable date for {field_name}",
    )


def extract_currency(text: str, field_name: str) -> FieldExtraction:
    """
    Extract and parse currency amounts.

    Args:
        text: Text containing currency
        field_name: Name of currency field

    Returns:
        FieldExtraction with numeric value

    TODO:
        - Match currency patterns: $X,XXX.XX, $X,XXX, etc.
        - Remove $ and commas
        - Convert to float
        - Validate is positive number
        - Store as string to preserve precision
    """
    if not text:
        return FieldExtraction(
            value=None, confidence=0.0,
            validation_status="missing",
            validation_message=f"No currency found for {field_name}",
        )

    cur_re = re.compile(
        r"(?P<sign>-?)\s*(?P<sym>\$?)\s*(?P<num>\d[\d,]*(?:\.\d{1,2})?|\d+\.\d{2})\b"
    )

    for m in cur_re.finditer(text):
        sign = "-" if m.group("sign") else ""
        num = m.group("num").replace(",", "")
        if "." not in num:
            num += ".00"
        try:
            dec = Decimal(sign + num)
        except InvalidOperation:
            continue

        has_dollar = m.group("sym") == "$"
        has_comma = "," in m.group("num")
        intpart = num.split(".")[0]
        if not has_dollar and not has_comma and len(intpart) < 3:
            continue
        if dec < 0:
            continue

        span = m.span(0)
        return FieldExtraction(
            value=format(dec, "f"),
            confidence=1.0 if has_dollar else 0.75,
            source_position=f"{span[0]}:{span[1]}",
            validation_status="valid",
        )

    return FieldExtraction(
        value=None, confidence=0.0,
        validation_status="missing",
        validation_message=f"No currency found for {field_name}",
    )


def extract_phone(text: str, field_name: str) -> FieldExtraction:
    """
    Extract and normalize phone numbers.

    Args:
        text: Text containing phone number
        field_name: Name of phone field

    Returns:
        FieldExtraction with normalized phone

    TODO:
        - Match phone patterns: (XXX) XXX-XXXX, XXX-XXX-XXXX, etc.
        - Normalize to standard format
        - Validate length (10 digits for US)
    """
    if not text:
        return FieldExtraction(
            value=None, confidence=0.0,
            validation_status="missing",
            validation_message=f"No phone found for {field_name}",
        )

    phone_re = re.compile(
        r"(?:\+?\s*1[-.\s)]?)?"
        r"(?:\(\s*(\d{3})\s*\)|(\d{3}))[-.\s)]?"
        r"(\d{3})[-.\s]?(\d{4})\b"
    )

    for m in phone_re.finditer(text):
        area = m.group(1) or m.group(2)
        digits = area + m.group(3) + m.group(4)
        if len(digits) != 10 or digits[0] in "01":
            continue
        span = m.span(0)
        return FieldExtraction(
            value=digits,
            confidence=1.0,
            source_position=f"{span[0]}:{span[1]}",
            validation_status="valid",
        )

    return FieldExtraction(
        value=None, confidence=0.0,
        validation_status="missing",
        validation_message=f"No valid US phone for {field_name}",
    )


def extract_email(text: str, field_name: str) -> FieldExtraction:
    """
    Extract and validate email addresses.

    Args:
        text: Text containing email
        field_name: Name of email field

    Returns:
        FieldExtraction with validated email

    TODO:
        - Match email pattern
        - Validate format (basic regex)
        - Convert to lowercase
        - Handle OCR errors (common substitutions)
    """
    if not text:
        return FieldExtraction(
            value=None, confidence=0.0,
            validation_status="missing",
            validation_message=f"No email found for {field_name}",
        )

    email_re = re.compile(
        r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
        re.IGNORECASE,
    )

    for m in email_re.finditer(text):
        raw = m.group(0)
        lower = raw.lower()
        local, _, domain = lower.partition("@")
        if not local or not domain or ".." in local:
            continue
        if local[0] in ".@" or local[-1] in ".@":
            continue
        span = m.span(0)
        return FieldExtraction(
            value=lower,
            confidence=1.0,
            source_position=f"{span[0]}:{span[1]}",
            validation_status="valid",
        )

    return FieldExtraction(
        value=None, confidence=0.0,
        validation_status="missing",
        validation_message=f"No valid email for {field_name}",
    )
