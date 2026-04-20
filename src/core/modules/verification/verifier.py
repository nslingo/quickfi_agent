"""
verifier.py — Report Verification Logic (Module 4)

Cross-checks pulled reports against the credit application to confirm
the right reports were pulled for the right entity.
"""

import re
from typing import List, Tuple, Optional, Dict
from src.core.utils.models import DocumentRecord, DocumentType
from src.core.modules.extraction.models import ApplicationProfile
from src.core.modules.verification.models import (
    EntityMatch, ReportVerification, VerificationResult,
    MatchConfidence, ReportStatus
)


# Required reports for all applications
REQUIRED_BUSINESS_REPORTS = [
    DocumentType.DNB,
    DocumentType.PAYNET,
    DocumentType.MIDDESK,
    DocumentType.RISK_INFORM_BUSINESS,
]

# Required reports only if guarantor present
REQUIRED_GUARANTOR_REPORTS = [
    DocumentType.EQUIFAX,
    DocumentType.RISK_INFORM_PERSONAL,
]


def verify_reports(
    application_profile: ApplicationProfile,
    doc_records: List[DocumentRecord]
) -> VerificationResult:
    """
    Main entry point for report verification.

    Cross-checks all pulled reports against the credit application to ensure:
    - All required reports are present
    - Reports match the correct entities (name, EIN, address)
    - No unexpected reports were pulled

    Args:
        application_profile: Extracted credit application data
        doc_records: List of all documents (including credit app and reports)

    Returns:
        VerificationResult with complete verification status
    """
    # Initialize result
    result = VerificationResult(
        application_doc_id=application_profile.doc_id,
        business_name=application_profile.business.legal_name.value,
        business_ein=application_profile.business.ein.value,
        guarantor_present=application_profile.guarantor_present,
    )

    # Determine which reports are required
    required_reports = list(REQUIRED_BUSINESS_REPORTS)
    if application_profile.guarantor_present:
        required_reports.extend(REQUIRED_GUARANTOR_REPORTS)

    # Get all report documents (exclude credit application)
    report_records = [
        r for r in doc_records
        if r.doc_type != DocumentType.CREDIT_APPLICATION
        and r.doc_type != DocumentType.UNKNOWN
    ]

    # Track which required reports we've found
    found_reports = set()

    # Verify each report
    for record in report_records:
        verification = verify_single_report(record, application_profile)

        if verification.status == ReportStatus.MATCHED:
            result.verified_reports.append(verification)
            if verification.is_required:
                found_reports.add(record.doc_type)

        elif verification.status == ReportStatus.PROBABLE_MATCH:
            result.verified_reports.append(verification)
            if verification.is_required:
                found_reports.add(record.doc_type)

        elif verification.status == ReportStatus.MISMATCHED:
            result.mismatched_reports.append(verification)

        elif verification.status == ReportStatus.UNREQUESTED:
            result.unrequested_reports.append(verification)

    # Check for missing required reports
    for required_type in required_reports:
        if required_type not in found_reports:
            result.missing_reports.append(required_type.value)

    # Determine overall status
    result.has_all_required = len(result.missing_reports) == 0
    result.verification_passed = (
        result.has_all_required
        and len(result.mismatched_reports) == 0
    )

    # Generate summary
    result.summary = generate_summary(result)

    return result


def verify_single_report(
    record: DocumentRecord,
    application_profile: ApplicationProfile
) -> ReportVerification:
    """
    Verify a single report against the credit application.

    Args:
        record: DocumentRecord for the report
        application_profile: Extracted application data

    Returns:
        ReportVerification with match results
    """
    verification = ReportVerification(
        doc_id=record.doc_id,
        doc_type=record.doc_type.value,
        status=ReportStatus.UNREQUESTED,
        is_required=False,
    )

    # Determine if this report is required
    all_required = list(REQUIRED_BUSINESS_REPORTS)
    if application_profile.guarantor_present:
        all_required.extend(REQUIRED_GUARANTOR_REPORTS)

    verification.is_required = record.doc_type in all_required

    # Match report to entity
    if record.doc_type in REQUIRED_BUSINESS_REPORTS:
        # Match to business
        entity_match = match_business_entity(record, application_profile)
        verification.entity_match = entity_match

        # Determine status based on match confidence
        if entity_match.overall_confidence == MatchConfidence.EXACT:
            verification.status = ReportStatus.MATCHED
        elif entity_match.overall_confidence == MatchConfidence.HIGH:
            verification.status = ReportStatus.MATCHED
        elif entity_match.overall_confidence == MatchConfidence.MEDIUM:
            verification.status = ReportStatus.PROBABLE_MATCH
            verification.issues.append(
                f"Match confidence is medium ({entity_match.name_match_score:.0%}). "
                "Please review to confirm correct entity."
            )
        else:
            verification.status = ReportStatus.MISMATCHED
            verification.issues.append(
                f"Low match confidence ({entity_match.name_match_score:.0%}). "
                "Report may be for wrong entity."
            )

    elif record.doc_type in REQUIRED_GUARANTOR_REPORTS:
        # Check if guarantor reports are actually required
        if not verification.is_required:
            # Guarantor reports present but no guarantor in application
            verification.status = ReportStatus.UNREQUESTED
            verification.issues.append(
                f"{record.doc_type.value.title()} report found, but no guarantor in application. "
                "Report may have been pulled unnecessarily."
            )
        else:
            # Match to guarantor(s)
            entity_match = match_guarantor_entity(record, application_profile)
            verification.entity_match = entity_match

            # Determine status based on match confidence
            if entity_match.overall_confidence in [MatchConfidence.EXACT, MatchConfidence.HIGH]:
                verification.status = ReportStatus.MATCHED
            elif entity_match.overall_confidence == MatchConfidence.MEDIUM:
                verification.status = ReportStatus.PROBABLE_MATCH
                verification.issues.append(
                    "Match confidence is medium. Please review to confirm correct entity."
                )
            else:
                verification.status = ReportStatus.MISMATCHED
                verification.issues.append("Low match confidence. Report may be for wrong entity.")

    else:
        # Unexpected report type
        verification.status = ReportStatus.UNREQUESTED
        verification.issues.append(
            f"Unexpected {record.doc_type.value} report. Not required for this application."
        )

    return verification


def match_business_entity(
    record: DocumentRecord,
    application_profile: ApplicationProfile
) -> EntityMatch:
    """
    Match a business report to the business in the credit application.

    Uses weighted matching:
    - EIN (highest weight - unique identifier)
    - Legal name (medium weight)
    - Address (lowest weight)

    Args:
        record: Report document
        application_profile: Application data

    Returns:
        EntityMatch with scores and confidence
    """
    match = EntityMatch(entity_type="business")

    # Get expected values from application
    expected_name = application_profile.business.legal_name.value
    expected_ein = application_profile.business.ein.value
    expected_address = application_profile.business.address.value

    match.entity_name = expected_name
    match.entity_address = expected_address

    # Extract business name, EIN, address from report text
    report_name = extract_business_name_from_report(record)
    report_ein = extract_ein_from_report(record)
    report_address = extract_address_from_report(record)

    match.report_name = report_name
    match.report_address = report_address

    # Match EIN (strongest signal)
    if expected_ein and report_ein:
        match.ein_match = normalize_ein(expected_ein) == normalize_ein(report_ein)
    else:
        match.ein_match = None

    # Match name (fuzzy)
    if expected_name and report_name:
        match.name_match_score = fuzzy_match_business_name(expected_name, report_name)
        if match.name_match_score < 1.0:
            match.match_notes.append(
                f"Name similarity: {match.name_match_score:.0%} "
                f"('{expected_name}' vs '{report_name}')"
            )
    else:
        match.name_match_score = 0.0
        match.match_notes.append("Unable to compare names (missing data)")

    # Match address (fuzzy)
    if expected_address and report_address:
        match.address_match_score = fuzzy_match_address(expected_address, report_address)
        if match.address_match_score < 1.0:
            match.match_notes.append(
                f"Address similarity: {match.address_match_score:.0%}"
            )
    else:
        match.address_match_score = 0.0
        match.match_notes.append("Unable to compare addresses (missing data)")

    # Calculate overall confidence
    match.overall_confidence = calculate_overall_confidence(match)

    return match


def match_guarantor_entity(
    record: DocumentRecord,
    application_profile: ApplicationProfile
) -> EntityMatch:
    """
    Match a personal/guarantor report to a guarantor in the credit application.

    Args:
        record: Report document
        application_profile: Application data

    Returns:
        EntityMatch with scores and confidence
    """
    match = EntityMatch(entity_type="guarantor")

    # Get guarantors from application
    if not application_profile.guarantors:
        match.match_notes.append("No guarantors in application")
        match.overall_confidence = MatchConfidence.LOW
        return match

    # TODO: Extract guarantor name and SSN from report
    # For now, use placeholder
    report_name = extract_person_name_from_report(record)
    report_ssn = extract_ssn_from_report(record)

    match.report_name = report_name

    # Try to match to any guarantor
    best_match_score = 0.0
    best_guarantor_name = None

    for guarantor in application_profile.guarantors:
        expected_name = guarantor.full_name.value
        expected_ssn = guarantor.ssn.value

        # Match on SSN (strongest signal)
        if expected_ssn and report_ssn:
            if normalize_ssn(expected_ssn) == normalize_ssn(report_ssn):
                match.ein_match = True  # Reuse field for SSN match
                best_guarantor_name = expected_name
                best_match_score = 1.0
                break

        # Match on name (fuzzy)
        if expected_name and report_name:
            name_score = fuzzy_match_person_name(expected_name, report_name)
            if name_score > best_match_score:
                best_match_score = name_score
                best_guarantor_name = expected_name

    match.entity_name = best_guarantor_name
    match.name_match_score = best_match_score

    if best_match_score < 1.0:
        match.match_notes.append(
            f"Best name match: {best_match_score:.0%} "
            f"('{best_guarantor_name}' vs '{report_name}')"
        )

    # Calculate overall confidence
    if match.ein_match:  # SSN matched
        match.overall_confidence = MatchConfidence.EXACT
    elif match.name_match_score >= 0.85:
        match.overall_confidence = MatchConfidence.HIGH
    elif match.name_match_score >= 0.60:
        match.overall_confidence = MatchConfidence.MEDIUM
    else:
        match.overall_confidence = MatchConfidence.LOW

    return match


def calculate_overall_confidence(match: EntityMatch) -> MatchConfidence:
    """
    Calculate overall match confidence based on weighted scores.

    Weighting (when all fields available):
    - EIN match: 50% weight (strongest signal)
    - Name match: 35% weight
    - Address match: 15% weight

    When EIN is not available in the report, weights are redistributed:
    - Name match: 70% weight
    - Address match: 30% weight

    Args:
        match: EntityMatch with individual scores

    Returns:
        MatchConfidence level
    """
    name_score = match.name_match_score
    address_score = match.address_match_score

    # Check if EIN data is available for comparison
    if match.ein_match is not None:
        # EIN is available - use standard weighting
        ein_weight = 0.50
        name_weight = 0.35
        address_weight = 0.15

        ein_score = 1.0 if match.ein_match else 0.0

        weighted_score = (
            ein_score * ein_weight +
            name_score * name_weight +
            address_score * address_weight
        )

        # EXACT confidence requires EIN match
        if weighted_score >= 0.95 and match.ein_match:
            return MatchConfidence.EXACT
        elif weighted_score >= 0.85:
            return MatchConfidence.HIGH
        elif weighted_score >= 0.60:
            return MatchConfidence.MEDIUM
        else:
            return MatchConfidence.LOW
    else:
        # EIN not available - redistribute weights to name and address
        name_weight = 0.70
        address_weight = 0.30

        weighted_score = (
            name_score * name_weight +
            address_score * address_weight
        )

        # Cannot achieve EXACT confidence without EIN
        if weighted_score >= 0.90:
            return MatchConfidence.HIGH
        elif weighted_score >= 0.70:
            return MatchConfidence.MEDIUM
        else:
            return MatchConfidence.LOW


def normalize_ein(ein: str) -> str:
    """Normalize EIN for comparison."""
    return ein.replace("-", "").replace(" ", "").strip()


def normalize_ssn(ssn: str) -> str:
    """Normalize SSN for comparison."""
    return ssn.replace("-", "").replace(" ", "").strip()


def fuzzy_match_business_name(name1: str, name2: str) -> float:
    """
    Fuzzy match two business names with normalization.

    Normalizations:
    - Strip punctuation
    - Standardize entity suffixes (LLC, Inc, Corp, etc.)
    - Case-insensitive

    Args:
        name1: First business name
        name2: Second business name

    Returns:
        Similarity score (0.0-1.0)
    """
    norm1 = normalize_business_name(name1)
    norm2 = normalize_business_name(name2)

    if norm1 == norm2:
        return 1.0

    # Use Levenshtein distance
    return calculate_similarity(norm1, norm2)


def normalize_business_name(name: str) -> str:
    """
    Normalize business name for comparison.

    - Convert to lowercase
    - Remove punctuation
    - Standardize entity suffixes
    """
    name = name.lower().strip()

    # Standardize entity suffixes
    suffixes = {
        " l.l.c.": " llc",
        " l.l.c": " llc",
        " l l c": " llc",
        " limited liability company": " llc",
        " incorporated": " inc",
        " corporation": " corp",
        " company": " co",
    }

    for old, new in suffixes.items():
        name = name.replace(old, new)

    # Remove all punctuation
    name = re.sub(r"[^\w\s]", "", name)

    # Normalize whitespace
    name = " ".join(name.split())

    return name


def fuzzy_match_person_name(name1: str, name2: str) -> float:
    """Fuzzy match two person names."""
    norm1 = normalize_person_name(name1)
    norm2 = normalize_person_name(name2)

    if norm1 == norm2:
        return 1.0

    return calculate_similarity(norm1, norm2)


def normalize_person_name(name: str) -> str:
    """Normalize person name for comparison."""
    name = name.lower().strip()

    # Remove suffixes (Jr, Sr, etc.)
    suffixes = [" jr.", " sr.", " jr", " sr", " ii", " iii", " iv"]
    for suffix in suffixes:
        if name.endswith(suffix):
            name = name[:-len(suffix)].strip()

    # Remove punctuation
    name = re.sub(r"[^\w\s]", "", name)

    # Normalize whitespace
    name = " ".join(name.split())

    return name


def fuzzy_match_address(addr1: str, addr2: str) -> float:
    """Fuzzy match two addresses."""
    norm1 = normalize_address(addr1)
    norm2 = normalize_address(addr2)

    if norm1 == norm2:
        return 1.0

    # Token-based similarity (Jaccard)
    tokens1 = set(norm1.split())
    tokens2 = set(norm2.split())

    if not tokens1 or not tokens2:
        return 0.0

    intersection = len(tokens1 & tokens2)
    union = len(tokens1 | tokens2)

    return intersection / union if union > 0 else 0.0


def normalize_address(addr: str) -> str:
    """Normalize address for comparison."""
    addr = addr.lower().strip()

    # Standardize state names to abbreviations
    state_names = {
        " new jersey": " nj",
        " new york": " ny",
        " pennsylvania": " pa",
        " california": " ca",
        " texas": " tx",
        " florida": " fl",
        " illinois": " il",
        " ohio": " oh",
        " michigan": " mi",
        " north carolina": " nc",
        " south carolina": " sc",
        " georgia": " ga",
        " virginia": " va",
        " massachusetts": " ma",
        " maryland": " md",
        " washington": " wa",
        " colorado": " co",
        " arizona": " az",
        " oregon": " or",
        " connecticut": " ct",
    }

    for full, abbr in state_names.items():
        addr = addr.replace(full, abbr)

    # Standardize street abbreviations
    street_abbreviations = {
        " street": " st",
        " avenue": " ave",
        " road": " rd",
        " boulevard": " blvd",
        " drive": " dr",
        " lane": " ln",
        " court": " ct",
        " place": " pl",
        " circle": " cir",
        " north": " n",
        " south": " s",
        " east": " e",
        " west": " w",
    }

    for full, abbr in street_abbreviations.items():
        addr = addr.replace(full, abbr)

    # Remove punctuation
    addr = re.sub(r"[^\w\s]", "", addr)

    # Normalize whitespace
    addr = " ".join(addr.split())

    return addr


def calculate_similarity(s1: str, s2: str) -> float:
    """
    Calculate similarity using Levenshtein distance.

    Returns:
        Similarity score (0.0-1.0)
    """
    if len(s1) < len(s2):
        s1, s2 = s2, s1

    if len(s2) == 0:
        return 0.0

    previous_row = range(len(s2) + 1)
    for i, c1 in enumerate(s1):
        current_row = [i + 1]
        for j, c2 in enumerate(s2):
            insertions = previous_row[j + 1] + 1
            deletions = current_row[j] + 1
            substitutions = previous_row[j] + (c1 != c2)
            current_row.append(min(insertions, deletions, substitutions))
        previous_row = current_row

    distance = previous_row[-1]
    max_len = max(len(s1), len(s2))

    return 1.0 - (distance / max_len) if max_len > 0 else 0.0


def generate_summary(result: VerificationResult) -> str:
    """
    Generate human-readable summary of verification results.

    Args:
        result: VerificationResult

    Returns:
        Summary string
    """
    lines = []

    if result.verification_passed:
        lines.append("✅ Verification PASSED")
        lines.append(f"All {len(result.verified_reports)} required reports matched successfully.")
    else:
        lines.append("❌ Verification FAILED")

        if result.missing_reports:
            lines.append(
                f"Missing {len(result.missing_reports)} required report(s): "
                f"{', '.join(result.missing_reports)}"
            )

        if result.mismatched_reports:
            lines.append(
                f"{len(result.mismatched_reports)} report(s) failed to match expected entities."
            )

    if result.unrequested_reports:
        lines.append(
            f"⚠️  {len(result.unrequested_reports)} unrequested report(s) found."
        )

    return " ".join(lines)


# Import report-specific parsing functions
from src.core.modules.verification.report_parsers import (
    extract_business_name_from_report,
    extract_ein_from_report,
    extract_address_from_report,
    extract_person_name_from_report,
    extract_ssn_from_report,
)
