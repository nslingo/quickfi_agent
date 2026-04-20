"""
report_parsers.py — Report-Specific Data Extraction

Extracts business name, EIN, address, and personal info from each report type.
These functions are used by the verification module to match reports to entities.
"""

import re
from typing import Optional
from src.core.utils.models import DocumentRecord, DocumentType


def extract_business_name_from_report(record: DocumentRecord) -> Optional[str]:
    """
    Extract business name from a report based on its type.

    Args:
        record: DocumentRecord for the report

    Returns:
        Business name or None if not found
    """
    if not record.raw_text:
        return None

    text = record.raw_text

    # D&B Report
    if record.doc_type == DocumentType.DNB:
        return extract_dnb_business_name(text)

    # PayNet Report
    elif record.doc_type == DocumentType.PAYNET:
        return extract_paynet_business_name(text)

    # Middesk Report
    elif record.doc_type == DocumentType.MIDDESK:
        return extract_middesk_business_name(text)

    # Risk Inform Business Report
    elif record.doc_type == DocumentType.RISK_INFORM_BUSINESS:
        return extract_risk_inform_business_name(text)

    return None


def extract_ein_from_report(record: DocumentRecord) -> Optional[str]:
    """
    Extract EIN/Tax ID from a report.

    Args:
        record: DocumentRecord for the report

    Returns:
        EIN or None if not found
    """
    if not record.raw_text:
        return None

    text = record.raw_text

    # Generic EIN patterns (works for most reports)
    ein_patterns = [
        r"(?:Tax\s+ID|EIN|Federal\s+Tax\s+ID|FEIN)[:\s#]*(\d{2}[-\s]?\d{7})",
        r"(?:Employer\s+Identification\s+Number)[:\s]*(\d{2}[-\s]?\d{7})",
        r"\b(\d{2}-\d{7})\b",  # Format: XX-XXXXXXX
    ]

    for pattern in ein_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            ein = match.group(1).replace(" ", "").replace("-", "")
            # Validate it's 9 digits
            if len(ein) == 9 and ein.isdigit():
                return ein

    return None


def extract_address_from_report(record: DocumentRecord) -> Optional[str]:
    """
    Extract business address from a report.

    Args:
        record: DocumentRecord for the report

    Returns:
        Address or None if not found
    """
    if not record.raw_text:
        return None

    text = record.raw_text

    # D&B Report
    if record.doc_type == DocumentType.DNB:
        return extract_dnb_address(text)

    # PayNet Report
    elif record.doc_type == DocumentType.PAYNET:
        return extract_paynet_address(text)

    # Middesk Report
    elif record.doc_type == DocumentType.MIDDESK:
        return extract_middesk_address(text)

    # Risk Inform Business Report
    elif record.doc_type == DocumentType.RISK_INFORM_BUSINESS:
        return extract_risk_inform_business_address(text)

    return None


def extract_person_name_from_report(record: DocumentRecord) -> Optional[str]:
    """
    Extract person name from personal/guarantor reports.

    Args:
        record: DocumentRecord for the report

    Returns:
        Person name or None if not found
    """
    if not record.raw_text:
        return None

    text = record.raw_text

    # Equifax Report
    if record.doc_type == DocumentType.EQUIFAX:
        return extract_equifax_person_name(text)

    # Risk Inform Personal Report
    elif record.doc_type == DocumentType.RISK_INFORM_PERSONAL:
        return extract_risk_inform_personal_name(text)

    return None


def extract_ssn_from_report(record: DocumentRecord) -> Optional[str]:
    """
    Extract SSN from personal/guarantor reports.

    Args:
        record: DocumentRecord for the report

    Returns:
        SSN or None if not found
    """
    if not record.raw_text:
        return None

    text = record.raw_text

    # SSN patterns (often partially masked in reports)
    ssn_patterns = [
        r"SSN[:\s]*(\d{3}[-\s]?\d{2}[-\s]?\d{4})",
        r"Social\s+Security\s+Number[:\s]*(\d{3}[-\s]?\d{2}[-\s]?\d{4})",
        r"\b(\d{3}-\d{2}-\d{4})\b",
    ]

    for pattern in ssn_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            ssn = match.group(1).replace(" ", "").replace("-", "")
            # Validate it's 9 digits
            if len(ssn) == 9 and ssn.isdigit():
                return ssn

    return None


# ============================================================================
# D&B Report Parsers
# ============================================================================

def extract_dnb_business_name(text: str) -> Optional[str]:
    """Extract business name from D&B report."""
    patterns = [
        r"D&B\s+Report:\s+([A-Z][^\n]{5,100}?)(?:\s+COMPANY\s+OVERVIEW|\n|$)",
        r"Business\s+Name[:\s]+([^\n]{5,100}?)(?:\n|$)",
        r"Company\s+Name[:\s]+([^\n]{5,100}?)(?:\n|$)",
        r"Legal\s+Name[:\s]+([^\n]{5,100}?)(?:\n|$)",
        r"Subject[:\s]+([^\n]{5,100}?)(?:\n|Tax|EIN|Address)",
    ]

    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            name = match.group(1).strip()
            if len(name) > 3:
                return name

    return None


def extract_dnb_address(text: str) -> Optional[str]:
    """Extract address from D&B report."""
    patterns = [
        r"(?:Business\s+)?Address[:\s]+([^\n]{10,150}?(?:\d{5}|\w{2}\s+\d{5}))",
        r"Location[:\s]+([^\n]{10,150}?(?:\d{5}|\w{2}\s+\d{5}))",
    ]

    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(1).strip()

    return None


# ============================================================================
# PayNet Report Parsers
# ============================================================================

def extract_paynet_business_name(text: str) -> Optional[str]:
    """Extract business name from PayNet report."""
    patterns = [
        r"Company\s+Name\s+([A-Z][^\n]{5,100}?)\s+PayNet\s+MasterScore",
        r"(?:Company|Business)\s+Name[:\s]+([^\n]{5,100}?)(?:\n|$)",
        r"Subject[:\s]+([^\n]{5,100}?)(?:\n|Tax|EIN|Address)",
        r"Commercial\s+Credit\s+Report\s+(?:for|-)?\s*([^\n]{5,100}?)(?:\n|Tax|$)",
    ]

    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            name = match.group(1).strip()
            if len(name) > 3:
                return name

    return None


def extract_paynet_address(text: str) -> Optional[str]:
    """Extract address from PayNet report."""
    patterns = [
        r"Address/Phone\s+([^\n]+?\d{5}(?:-\d{4})?)",
        r"(?:Business\s+)?Address[:\s]+([^\n]{10,150}?(?:\d{5}|\w{2}\s+\d{5}))",
        r"Location[:\s]+([^\n]{10,150}?(?:\d{5}|\w{2}\s+\d{5}))",
    ]

    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            # Clean up the address (remove phone numbers)
            addr = match.group(1).strip()
            # Remove phone number if present
            addr = re.sub(r'\(\d{3}\)\s*\d{3}-\d{4}', '', addr).strip()
            return addr

    return None


# ============================================================================
# Middesk Report Parsers
# ============================================================================

def extract_middesk_business_name(text: str) -> Optional[str]:
    """Extract business name from Middesk report."""
    patterns = [
        # Middesk format: "Business Name DEW LANDSCAPING & EXCAVATING L Similar Match"
        r"Business\s+Name\s+([A-Z][A-Z\s&,\.]+?)(?:\s+Similar\s+Match|\s+Exact\s+Match|\n)",
        # Standard formats
        r"(?:Company|Business|Legal)\s+Name[:\s]+([^\n]{5,100}?)(?:\n|$)",
        r"Subject[:\s]+([^\n]{5,100}?)(?:\n|Tax|EIN|Address)",
        r"Business\s+Verification\s+(?:Report\s+)?(?:for|-)?\s*([^\n]{5,100}?)(?:\n|$)",
    ]

    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            name = match.group(1).strip()
            # Clean up common suffixes and validate length
            if len(name) > 3 and not name.endswith('Business Record'):
                return name

    return None


def extract_middesk_address(text: str) -> Optional[str]:
    """Extract address from Middesk report."""
    patterns = [
        r"(?:Business\s+)?Address[:\s]+([^\n]{10,150}?(?:\d{5}|\w{2}\s+\d{5}))",
        r"(?:Physical|Mailing)\s+Address[:\s]+([^\n]{10,150}?(?:\d{5}|\w{2}\s+\d{5}))",
        r"Location[:\s]+([^\n]{10,150}?(?:\d{5}|\w{2}\s+\d{5}))",
    ]

    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(1).strip()

    return None


# ============================================================================
# Risk Inform Business Report Parsers
# ============================================================================

def extract_risk_inform_business_name(text: str) -> Optional[str]:
    """Extract business name from Risk Inform Business report."""
    patterns = [
        # Risk Inform format: "Risk Inform Business Report | DEW LANDSCAPING & EXCAVATING L |"
        r"Risk\s+Inform\s+Business\s+Report\s+\|\s+([A-Z][A-Z\s&,\.]+?)\s+\|",
        # Standard formats
        r"(?:Company|Business|Legal)\s+Name[:\s]+([^\n]{5,100}?)(?:\n|$)",
        r"Subject[:\s]+([^\n]{5,100}?)(?:\n|Tax|EIN|Address)",
        r"Business\s+Report\s+(?:for|-)?\s*([^\n]{5,100}?)(?:\n|$)",
    ]

    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            name = match.group(1).strip()
            if len(name) > 3:
                return name

    return None


def extract_risk_inform_business_address(text: str) -> Optional[str]:
    """Extract address from Risk Inform Business report."""
    patterns = [
        r"(?:Business\s+)?Address[:\s]+([^\n]{10,150}?(?:\d{5}|\w{2}\s+\d{5}))",
        r"(?:Physical|Mailing)\s+Address[:\s]+([^\n]{10,150}?(?:\d{5}|\w{2}\s+\d{5}))",
        r"Location[:\s]+([^\n]{10,150}?(?:\d{5}|\w{2}\s+\d{5}))",
    ]

    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(1).strip()

    return None


# ============================================================================
# Equifax Report Parsers
# ============================================================================

def extract_equifax_person_name(text: str) -> Optional[str]:
    """Extract person name from Equifax personal credit report."""
    patterns = [
        r"(?:Consumer|Subject|Name)[:\s]+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)",
        r"Personal\s+Credit\s+Report\s+(?:for|-)?\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)",
    ]

    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            name = match.group(1).strip()
            # Validate it looks like a name (at least 2 words)
            if len(name.split()) >= 2:
                return name

    return None


# ============================================================================
# Risk Inform Personal Report Parsers
# ============================================================================

def extract_risk_inform_personal_name(text: str) -> Optional[str]:
    """Extract person name from Risk Inform Personal report."""
    patterns = [
        r"(?:Consumer|Subject|Name)[:\s]+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)",
        r"Personal\s+Report\s+(?:for|-)?\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)",
    ]

    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            name = match.group(1).strip()
            # Validate it looks like a name (at least 2 words)
            if len(name.split()) >= 2:
                return name

    return None
