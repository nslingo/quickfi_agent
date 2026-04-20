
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
    """
    # Extract all sections
    dealer = extract_dealer_info(raw_text)
    business = extract_business_info(raw_text)
    applicant = extract_applicant_info(raw_text)
    transaction = extract_transaction_info(raw_text)
    guarantors = extract_guarantor_info(raw_text)
    signature = extract_signature_info(raw_text)

    # Detect if applicant is also a guarantor
    applicant_is_guarantor = detect_applicant_is_guarantor(applicant, guarantors)
    guarantor_present = len(guarantors) > 0

    # Collect critical errors and warnings
    critical_errors = []
    warnings = []

    # Check critical fields in business
    if not business.legal_name.value or business.legal_name.validation_status != "valid":
        critical_errors.append("Business legal name is missing or invalid")

    if not business.ein.value or business.ein.validation_status != "valid":
        critical_errors.append("Business EIN is missing or invalid")

    # Check critical fields in applicant
    if not applicant.full_name.value or applicant.full_name.validation_status != "valid":
        critical_errors.append("Applicant full name is missing or invalid")

    if not applicant.ssn.value or applicant.ssn.validation_status != "valid":
        critical_errors.append("Applicant SSN is missing or invalid")

    # Check for suspicious fields
    if business.ein.validation_status == "suspicious":
        warnings.append(f"Business EIN may have OCR errors: {business.ein.validation_message}")

    if applicant.ssn.validation_status == "suspicious":
        warnings.append(f"Applicant SSN may have OCR errors: {applicant.ssn.validation_message}")

    # Check for missing guarantor when ownership info suggests one should exist
    if not guarantor_present and not applicant_is_guarantor:
        warnings.append("No guarantor information found")

    # Create timestamp
    extraction_timestamp = datetime.now().isoformat()

    # Build and return ApplicationProfile
    profile = ApplicationProfile(
        doc_id=doc_id,
        filename=filename,
        extraction_timestamp=extraction_timestamp,
        dealer=dealer,
        business=business,
        applicant=applicant,
        transaction=transaction,
        guarantors=guarantors,
        signature=signature,
        applicant_is_guarantor=applicant_is_guarantor,
        guarantor_present=guarantor_present,
        has_critical_errors=len(critical_errors) > 0,
        critical_errors=critical_errors,
        warnings=warnings,
    )

    return profile


def extract_dealer_info(text: str) -> DealerInfo:
    """
    Extract dealer information from credit application text.

    Args:
        text: Full text of credit application

    Returns:
        DealerInfo with all fields populated
    """
    dealer = DealerInfo()

    # Extract dealer name
    name_patterns = [
        r"DEALER\s+NAME\s+CONTACT\s+([A-Za-z0-9\s&',.-]+?)\s+PHONE",
        r"DEALER\s+NAME\s+([A-Za-z0-9\s&',.-]+?)\s+CONTACT",
        r"DEALER\s+NAME[:\s]+([A-Za-z0-9\s&',.-]+?)(?:\n|CONTACT|$)",
        r"DEALER[:\s]+([A-Za-z0-9\s&',.-]+?)(?:\n|DEALER CONTACT)",
        r"(?:FROM|SUBMITTED BY)[:\s]+([A-Za-z0-9\s&',.-]+?)(?:\n|$)",
    ]
    dealer.name = extract_field_with_pattern(text, name_patterns, "dealer_name")

    # Extract dealer contact name
    contact_patterns = [
        r"DEALER\s+CONTACT[:\s]+([A-Za-z\s.'-]+?)(?:\n|$)",
        r"CONTACT\s+NAME[:\s]+([A-Za-z\s.'-]+?)(?:\n|$)",
        r"REP(?:RESENTATIVE)?[:\s]+([A-Za-z\s.'-]+?)(?:\n|$)",
    ]
    dealer.contact_name = extract_field_with_pattern(text, contact_patterns, "dealer_contact")

    # Extract dealer phone (look specifically in dealer section)
    dealer_section_match = re.search(r"DEALER.*?(?:APPLICANT|PERSONAL INFORMATION)", text, re.DOTALL)
    if dealer_section_match:
        dealer_section = dealer_section_match.group(0)
        dealer.phone = extract_phone(dealer_section, "dealer_phone")
        dealer.email = extract_email(dealer_section, "dealer_email")
    else:
        dealer.phone = extract_phone(text, "dealer_phone")
        dealer.email = extract_email(text, "dealer_email")

    # Extract dealer address
    address_patterns = [
        r"DEALER.*?ADDRESS\s+EMAIL\s+([^\n]{10,120}?(?:\d{5}|\w{2}\s+\d{5}))",
        r"DEALER.*?ADDRESS\s+([^\n]{10,120}?(?:\d{5}|\w{2}\s+\d{5}))",
        r"DEALER\s+ADDRESS[:\s]+(.+?)(?:\n\n|\nAPPLICANT|$)",
    ]
    dealer.address = extract_field_with_pattern(text, address_patterns, "dealer_address")

    return dealer


def extract_business_info(text: str) -> BusinessInfo:
    """
    Extract business/company information from credit application.

    Args:
        text: Full text of credit application

    Returns:
        BusinessInfo with all fields populated
    """
    business = BusinessInfo()

    # Extract legal name - CRITICAL FIELD
    legal_name_patterns = [
        r"COMPANY\s+LEGAL\s+NAME\s+TAX\s+ID[^\n]*?\s+([A-Z][A-Za-z0-9\s&',.-]+?(?:LLC|Inc|Corp|Ltd|LP|LLP))[,\s]+",
        r"(?:COMPANY\s+)?LEGAL\s+NAME[:\s]+([A-Za-z0-9\s&',.-]+?)(?:\n|TAX|$)",
        r"BUSINESS\s+(?:LEGAL\s+)?NAME[:\s]+([A-Za-z0-9\s&',.-]+?)(?:\n|$)",
        r"COMPANY\s+NAME[:\s]+([A-Za-z0-9\s&',.-]+?)(?:\n|DBA|$)",
    ]
    business.legal_name = extract_field_with_pattern(text, legal_name_patterns, "legal_name", is_critical=True)

    # Extract DBA
    dba_patterns = [
        r"DBA[:\s]+([A-Za-z0-9\s&',.-]+?)(?:\n|$)",
        r"DOING\s+BUSINESS\s+AS[:\s]+([A-Za-z0-9\s&',.-]+?)(?:\n|$)",
    ]
    business.dba = extract_field_with_pattern(text, dba_patterns, "dba")

    # Extract EIN - CRITICAL FIELD
    business.ein = extract_ein(text)

    # Extract business address
    address_patterns = [
        r"HEADQUARTERS\s+ADDRESS\s+([^\n]{10,120}?(?:\d{5}|\w{2}\s+\d{5}))",
        r"BUSINESS\s+ADDRESS[:\s]+(.+?)(?:\n\n|\nCITY|$)",
        r"COMPANY\s+ADDRESS[:\s]+(.+?)(?:\n\n|$)",
        r"(?:PRINCIPAL|PHYSICAL)\s+ADDRESS[:\s]+(.+?)(?:\n\n|$)",
    ]
    business.address = extract_field_with_pattern(text, address_patterns, "business_address")

    # Extract business phone
    business.phone = extract_phone(text, "business_phone")

    # Extract business email
    business.email = extract_email(text, "business_email")

    # Extract business type
    type_patterns = [
        r"BUSINESS\s+TYPE[:\s]+([A-Za-z\s]+?)(?:\n|$)",
        r"ENTITY\s+TYPE[:\s]+([A-Za-z\s]+?)(?:\n|$)",
        r"TYPE\s+OF\s+(?:BUSINESS|ENTITY)[:\s]+([A-Za-z\s]+?)(?:\n|$)",
    ]
    business.business_type = extract_field_with_pattern(text, type_patterns, "business_type")

    # Extract years in business
    years_patterns = [
        r"YEARS\s+IN\s+BUSINESS[:\s]+(\d+)",
        r"BUSINESS\s+START(?:ED)?\s+(?:DATE|YEAR)[:\s]+(\d{4})",
        r"(?:TIME|LENGTH)\s+IN\s+BUSINESS[:\s]+(\d+)",
    ]
    business.years_in_business = extract_field_with_pattern(text, years_patterns, "years_in_business")

    # Extract employee count
    employee_patterns = [
        r"(?:NUMBER\s+OF\s+)?EMPLOYEES[:\s]+(\d+)",
        r"EMPLOYEE\s+COUNT[:\s]+(\d+)",
        r"(?:TOTAL\s+)?STAFF[:\s]+(\d+)",
    ]
    business.employee_count = extract_field_with_pattern(text, employee_patterns, "employee_count")

    # Extract state of incorporation
    state_patterns = [
        r"STATE\s+OF\s+(?:INCORPORATION|FORMATION)[:\s]+([A-Z]{2})",
        r"INCORPORATED\s+IN[:\s]+([A-Z]{2})",
        r"FORMED\s+IN[:\s]+([A-Z]{2})",
    ]
    business.state_of_incorporation = extract_field_with_pattern(text, state_patterns, "state_of_incorporation")

    return business


def extract_applicant_info(text: str) -> ApplicantInfo:
    """
    Extract applicant information from credit application.

    Args:
        text: Full text of credit application

    Returns:
        ApplicantInfo with all fields populated
    """
    applicant = ApplicantInfo()

    # Extract full name - CRITICAL FIELD
    name_patterns = [
        r"NAME\s+TITLE\s+PHONE\s+EMAIL\s+([A-Z][a-z]+\s+[A-Z][a-z]+)\s+(?:Owner|President|CEO|Manager)",
        r"NAME\s+OF\s+OWNER\s+#1[^\n]*?\s+([A-Z][a-z]+\s+[A-Z][a-z]+)\s+",
        r"APPLICANT\s+(?:FULL\s+)?NAME[:\s]+([A-Za-z\s.'-]+?)(?:\n|$)",
        r"PRIMARY\s+(?:OWNER|CONTACT)\s+NAME[:\s]+([A-Za-z\s.'-]+?)(?:\n|$)",
        r"NAME\s+OF\s+APPLICANT[:\s]+([A-Za-z\s.'-]+?)(?:\n|$)",
    ]
    applicant.full_name = extract_field_with_pattern(text, name_patterns, "applicant_name", is_critical=True)

    # Extract title/position
    title_patterns = [
        r"NAME\s+TITLE\s+PHONE\s+EMAIL\s+[A-Z][a-z]+\s+[A-Z][a-z]+\s+(Owner|President|CEO|Manager|Partner|Member|CFO|COO)",
        r"(?:APPLICANT\s+)?TITLE[:\s]+([A-Za-z\s/]+?)(?:\n|$)",
        r"POSITION[:\s]+([A-Za-z\s/]+?)(?:\n|$)",
        r"ROLE[:\s]+([A-Za-z\s/]+?)(?:\n|$)",
    ]
    applicant.title = extract_field_with_pattern(text, title_patterns, "applicant_title")

    # Extract SSN - CRITICAL FIELD
    applicant.ssn = extract_ssn(text, "applicant")

    # Extract DOB
    dob_patterns = [
        r"(?:APPLICANT\s+)?(?:DATE\s+OF\s+BIRTH|DOB)[:\s]+(.+?)(?:\n|$)",
        r"BIRTH\s+DATE[:\s]+(.+?)(?:\n|$)",
    ]
    dob_match = extract_field_with_pattern(text, dob_patterns, "applicant_dob")
    if dob_match.value:
        applicant.dob = extract_date(dob_match.value, "applicant_dob")
    else:
        applicant.dob = dob_match

    # Extract personal address
    address_patterns = [
        r"HOME\s+ADDRESS\s+([^\n]{10,120}?(?:\d{5}|\w{2}\s+\d{5}))",
        r"APPLICANT\s+ADDRESS[:\s]+(.+?)(?:\n\n|\nCITY|$)",
        r"PERSONAL\s+ADDRESS[:\s]+(.+?)(?:\n\n|$)",
    ]
    applicant.address = extract_field_with_pattern(text, address_patterns, "applicant_address")

    # Extract personal phone
    applicant.phone = extract_phone(text, "applicant_phone")

    # Extract personal email
    applicant.email = extract_email(text, "applicant_email")

    return applicant


def extract_transaction_info(text: str) -> TransactionInfo:
    """
    Extract transaction/financing details from credit application.

    Args:
        text: Full text of credit application

    Returns:
        TransactionInfo with all fields populated
    """
    transaction = TransactionInfo()

    # Extract equipment type/description
    equipment_patterns = [
        r"EQUIPMENT\s+DESCRIPTION\s+EQUIPMENT\s+CONDITION[^\n]*?\s+([A-Za-z0-9\s]{5,60}?)\s+(?:New|Used)",
        r"EQUIPMENT\s+(?:TYPE|DESCRIPTION)[:\s]+([^\n]{5,100}?)(?:\s+EQUIPMENT|\n|$)",
        r"ASSET\s+(?:TYPE|DESCRIPTION)[:\s]+([^\n]{5,100}?)(?:\n|$)",
        r"ITEM\s+DESCRIPTION[:\s]+([^\n]{5,100}?)(?:\n|$)",
    ]
    transaction.equipment_type = extract_field_with_pattern(text, equipment_patterns, "equipment_type")

    # Extract equipment cost
    cost_patterns = [
        r"EQUIPMENT\s+(?:COST|PRICE)[:\s]+(.+?)(?:\n|$)",
        r"TOTAL\s+COST[:\s]+(.+?)(?:\n|$)",
        r"PURCHASE\s+PRICE[:\s]+(.+?)(?:\n|$)",
    ]
    cost_match = extract_field_with_pattern(text, cost_patterns, "equipment_cost")
    if cost_match.value:
        transaction.equipment_cost = extract_currency(cost_match.value, "equipment_cost")
    else:
        transaction.equipment_cost = cost_match

    # Extract financing amount
    financing_patterns = [
        r"FINANCING\s+AMOUNT[:\s]+(.+?)(?:\n|$)",
        r"AMOUNT\s+REQUESTED[:\s]+(.+?)(?:\n|$)",
        r"LOAN\s+AMOUNT[:\s]+(.+?)(?:\n|$)",
    ]
    financing_match = extract_field_with_pattern(text, financing_patterns, "financing_amount")
    if financing_match.value:
        transaction.financing_amount = extract_currency(financing_match.value, "financing_amount")
    else:
        transaction.financing_amount = financing_match

    # Extract vendor/seller name
    vendor_patterns = [
        r"VENDOR[:\s]+([A-Za-z0-9\s&',.-]+?)(?:\n|$)",
        r"SELLER[:\s]+([A-Za-z0-9\s&',.-]+?)(?:\n|$)",
        r"SUPPLIER[:\s]+([A-Za-z0-9\s&',.-]+?)(?:\n|$)",
    ]
    transaction.vendor_name = extract_field_with_pattern(text, vendor_patterns, "vendor_name")

    # Extract down payment
    down_patterns = [
        r"DOWN\s+PAYMENT[:\s]+(.+?)(?:\n|$)",
        r"DEPOSIT[:\s]+(.+?)(?:\n|$)",
        r"INITIAL\s+PAYMENT[:\s]+(.+?)(?:\n|$)",
    ]
    down_match = extract_field_with_pattern(text, down_patterns, "down_payment")
    if down_match.value:
        transaction.down_payment = extract_currency(down_match.value, "down_payment")
    else:
        transaction.down_payment = down_match

    return transaction


def extract_guarantor_info(text: str) -> List[GuarantorInfo]:
    """
    Extract guarantor information from credit application.

    Note: Guarantor section may be missing or partially filled.

    Args:
        text: Full text of credit application

    Returns:
        List of GuarantorInfo (can be empty if no guarantor)
    """
    guarantors = []

    # Try to find guarantor sections (could be multiple)
    # Look for "GUARANTOR 1", "GUARANTOR 2", or just "GUARANTOR"
    guarantor_section_pattern = re.compile(
        r"GUARANTOR\s*(?:\d+)?[:\s]*(.*?)(?=GUARANTOR\s*\d+|SIGNATURE|$)",
        re.IGNORECASE | re.DOTALL
    )

    matches = guarantor_section_pattern.findall(text)
    if not matches:
        # Try alternative patterns
        if re.search(r"PERSONAL\s+GUARANTEE", text, re.IGNORECASE):
            # Extract the entire guarantor section
            alt_pattern = re.compile(
                r"PERSONAL\s+GUARANTEE[:\s]*(.*?)(?=SIGNATURE|$)",
                re.IGNORECASE | re.DOTALL
            )
            matches = alt_pattern.findall(text)

    if not matches:
        return []  # No guarantor section found

    for section in matches:
        if not section.strip():
            continue

        guarantor = GuarantorInfo()
        has_any_data = False

        # Extract guarantor name
        name_patterns = [
            r"(?:GUARANTOR\s+)?(?:FULL\s+)?NAME[:\s]+([A-Za-z\s.'-]+?)(?:\n|$)",
            r"NAME[:\s]+([A-Za-z\s.'-]+?)(?:\n|SSN|ADDRESS|$)",
        ]
        guarantor.full_name = extract_field_with_pattern(section, name_patterns, "guarantor_name")
        if guarantor.full_name.value:
            has_any_data = True

        # Extract guarantor SSN
        guarantor.ssn = extract_ssn(section, "guarantor")
        if guarantor.ssn.value:
            has_any_data = True

        # Extract guarantor DOB
        dob_patterns = [
            r"(?:GUARANTOR\s+)?(?:DATE\s+OF\s+BIRTH|DOB)[:\s]+(.+?)(?:\n|$)",
            r"BIRTH\s+DATE[:\s]+(.+?)(?:\n|$)",
        ]
        dob_match = extract_field_with_pattern(section, dob_patterns, "guarantor_dob")
        if dob_match.value:
            guarantor.dob = extract_date(dob_match.value, "guarantor_dob")
            has_any_data = True
        else:
            guarantor.dob = dob_match

        # Extract guarantor address
        address_patterns = [
            r"(?:GUARANTOR\s+)?ADDRESS[:\s]+(.+?)(?:\n\n|\nCITY|$)",
            r"HOME\s+ADDRESS[:\s]+(.+?)(?:\n\n|$)",
        ]
        guarantor.address = extract_field_with_pattern(section, address_patterns, "guarantor_address")
        if guarantor.address.value:
            has_any_data = True

        # Extract ownership percentage
        ownership_patterns = [
            r"OWNERSHIP\s*%?[:\s]+(\d+)",
            r"(?:PERCENT|%)?\s*OWNER(?:SHIP)?[:\s]+(\d+)",
            r"(\d+)\s*%\s*OWNER",
        ]
        guarantor.ownership_percent = extract_field_with_pattern(section, ownership_patterns, "ownership_percent")
        if guarantor.ownership_percent.value:
            has_any_data = True

        # Extract guarantor phone
        guarantor.phone = extract_phone(section, "guarantor_phone")
        if guarantor.phone.value:
            has_any_data = True

        # Extract guarantor email
        guarantor.email = extract_email(section, "guarantor_email")
        if guarantor.email.value:
            has_any_data = True

        # Only add guarantor if at least some data was found
        if has_any_data:
            guarantors.append(guarantor)

    return guarantors


def extract_signature_info(text: str) -> SignatureInfo:
    """
    Extract electronic signature verification information.

    Args:
        text: Full text of credit application

    Returns:
        SignatureInfo with signature details
    """
    signature = SignatureInfo()

    # Extract signer name
    signer_patterns = [
        r"(?:ELECTRONIC\s+)?SIGNATURE[:\s]+([A-Za-z\s.'-]+?)(?:\n|$)",
        r"SIGNED\s+BY[:\s]+([A-Za-z\s.'-]+?)(?:\n|$)",
        r"SIGNER\s+NAME[:\s]+([A-Za-z\s.'-]+?)(?:\n|$)",
    ]
    signature.signer_name = extract_field_with_pattern(text, signer_patterns, "signer_name")

    # Extract signature date
    sig_date_patterns = [
        r"SIGNATURE\s+VERIFICATION\s+DATE\s+IP\s+ADDRESS\s+([0-9/]+\s+[0-9:]+\s+[AP]M)",
        r"ELECTRONIC\s+SIGNATURE\s+VERIFICATION\s+DATE\s+([0-9/]+\s+[0-9:]+\s+[AP]M)",
        r"SIGNATURE\s+VERIFICATION\s+DATE\s+([0-9/]+\s+[0-9:]+\s+[AP]M)",
        r"SIGNATURE\s+DATE[:\s]+(.+?)(?:\n|IP|$)",
        r"SIGNED\s+ON[:\s]+(.+?)(?:\n|$)",
        r"DATE\s+SIGNED[:\s]+(.+?)(?:\n|$)",
    ]
    date_match = extract_field_with_pattern(text, sig_date_patterns, "signature_date")
    signature.signature_date = date_match

    # Extract IP address
    ip_patterns = [
        r"DATE\s+IP\s+ADDRESS\s+[0-9/]+\s+[0-9:]+\s+[AP]M\s+((?:\d{1,3}\.){3}\d{1,3})",
        r"[0-9/]+\s+[0-9:]+\s+[AP]M\s+((?:\d{1,3}\.){3}\d{1,3})",
        r"IP\s+ADDRESS[:\s]+((?:\d{1,3}\.){3}\d{1,3})",
        r"FROM\s+IP[:\s]+((?:\d{1,3}\.){3}\d{1,3})",
    ]
    signature.ip_address = extract_field_with_pattern(text, ip_patterns, "ip_address")

    # Extract verification status
    verification_patterns = [
        r"VERIFICATION\s+STATUS[:\s]+([A-Za-z\s]+?)(?:\n|$)",
        r"STATUS[:\s]+([A-Za-z\s]+?)(?:\n|$)",
        r"VERIFIED[:\s]+([A-Za-z\s]+?)(?:\n|$)",
    ]
    signature.verification_status = extract_field_with_pattern(text, verification_patterns, "verification_status")

    return signature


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
    """
    if not guarantors:
        return False

    applicant_name = applicant.full_name.value
    applicant_ssn = applicant.ssn.value
    applicant_dob = applicant.dob.value

    if not applicant_name and not applicant_ssn and not applicant_dob:
        return False  # No data to compare

    for guarantor in guarantors:
        match_score = 0

        # Compare SSN (exact match)
        if applicant_ssn and guarantor.ssn.value:
            if applicant_ssn == guarantor.ssn.value:
                match_score += 1

        # Compare DOB (exact match)
        if applicant_dob and guarantor.dob.value:
            if applicant_dob == guarantor.dob.value:
                match_score += 1

        # Compare name (fuzzy match)
        if applicant_name and guarantor.full_name.value:
            name_similarity = _calculate_name_similarity(
                applicant_name.lower(),
                guarantor.full_name.value.lower()
            )
            if name_similarity >= 0.85:  # High similarity threshold
                match_score += 1

        # If 2 or more attributes match, consider it the same person
        if match_score >= 2:
            return True

    return False


def _calculate_name_similarity(name1: str, name2: str) -> float:
    """
    Calculate similarity between two names using fuzzy matching.

    Args:
        name1: First name (lowercase)
        name2: Second name (lowercase)

    Returns:
        Similarity score between 0.0 and 1.0
    """
    # Normalize names
    name1 = re.sub(r'[^a-z\s]', '', name1).strip()
    name2 = re.sub(r'[^a-z\s]', '', name2).strip()

    if name1 == name2:
        return 1.0

    # Split into tokens for comparison
    tokens1 = set(name1.split())
    tokens2 = set(name2.split())

    if not tokens1 or not tokens2:
        return 0.0

    # Calculate Jaccard similarity
    intersection = len(tokens1 & tokens2)
    union = len(tokens1 | tokens2)

    if union == 0:
        return 0.0

    return intersection / union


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

    for pattern in patterns:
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
