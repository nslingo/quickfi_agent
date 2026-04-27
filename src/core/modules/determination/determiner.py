"""
determiner.py — Legal Name & Address Determination Logic (Module 5)

Combines information across all reports and the application to determine
the borrower's definitive legal name and headquarters address.
"""

from typing import List, Dict, Optional, Tuple
from src.core.utils.models import DocumentRecord, DocumentType
from src.core.modules.extraction.models import ApplicationProfile
from src.core.modules.determination.models import (
    DeterminationResult, SourcedValue, AddressInfo, Conflict,
    SourceTrust, ConflictSeverity, AddressType
)


# Source authority ranking
SOURCE_TRUST_MAP = {
    DocumentType.MIDDESK: SourceTrust.HIGHEST,           # Secretary of State filing
    DocumentType.DNB: SourceTrust.HIGH,                  # D&B
    DocumentType.RISK_INFORM_BUSINESS: SourceTrust.HIGH, # Risk Inform Business
    DocumentType.PAYNET: SourceTrust.MEDIUM,             # PayNet
    DocumentType.CREDIT_APPLICATION: SourceTrust.LOW,    # User-entered
}


def determine_legal_name_and_address(
    application_profile: ApplicationProfile,
    doc_records: List[DocumentRecord]
) -> DeterminationResult:
    """
    Main entry point for legal name and address determination.

    Analyzes all available data sources and determines the most authoritative
    legal name and headquarters address using hierarchical ranking.

    Args:
        application_profile: Extracted credit application data
        doc_records: List of all documents (including credit app and reports)

    Returns:
        DeterminationResult with determined legal name, address, and conflicts
    """
    # TODO: Extract all legal names from all sources
    legal_names = _extract_all_legal_names(application_profile, doc_records)

    # TODO: Extract all addresses from all sources
    addresses = _extract_all_addresses(application_profile, doc_records)

    # TODO: Determine the definitive legal name
    determined_legal_name = _determine_legal_name(legal_names)

    # TODO: Determine the definitive headquarters address
    determined_hq_address = _determine_headquarters_address(addresses)

    # TODO: Extract DBA (if applicable)
    dba = _extract_dba(application_profile, doc_records)

    # TODO: Detect conflicts between sources
    conflicts = _detect_conflicts(legal_names, addresses)

    # TODO: Determine if manual review is required
    requires_manual_review = _requires_manual_review(conflicts)

    # TODO: Generate determination notes
    notes = _generate_determination_notes(
        determined_legal_name,
        determined_hq_address,
        conflicts
    )

    # TODO: Build and return final result
    result = DeterminationResult(
        legal_name=determined_legal_name,
        headquarters_address=determined_hq_address,
        dba=dba,
        all_addresses=addresses,
        conflicts_detected=conflicts,
        requires_manual_review=requires_manual_review,
        determination_notes=notes,
    )

    return result


def _extract_all_legal_names(
    application_profile: ApplicationProfile,
    doc_records: List[DocumentRecord]
) -> List[SourcedValue]:
    """
    Extract legal names from all available sources.

    Args:
        application_profile: Credit application data
        doc_records: All document records

    Returns:
        List of SourcedValue objects with legal names from each source
    """
    # TODO: Extract legal name from credit application
    # TODO: Extract legal name from Middesk report
    # TODO: Extract legal name from D&B report
    # TODO: Extract legal name from Risk Inform Business report
    # TODO: Extract legal name from PayNet report
    # TODO: Normalize each name and assign trust level
    # TODO: Return list of SourcedValue objects
    raise NotImplementedError("Module 5: _extract_all_legal_names not yet implemented")


def _extract_all_addresses(
    application_profile: ApplicationProfile,
    doc_records: List[DocumentRecord]
) -> List[AddressInfo]:
    """
    Extract addresses from all available sources.

    Args:
        application_profile: Credit application data
        doc_records: All document records

    Returns:
        List of AddressInfo objects with addresses from each source
    """
    # TODO: Extract address from credit application
    # TODO: Extract address from Middesk report (may have multiple types)
    # TODO: Extract address from D&B report
    # TODO: Extract address from Risk Inform Business report
    # TODO: Extract address from PayNet report
    # TODO: Classify each address type (HQ, registered, mailing, physical)
    # TODO: Normalize each address and assign trust level
    # TODO: Return list of AddressInfo objects
    raise NotImplementedError("Module 5: _extract_all_addresses not yet implemented")


def _determine_legal_name(legal_names: List[SourcedValue]) -> SourcedValue:
    """
    Determine the definitive legal name using source hierarchy.

    Ranking:
    1. Middesk (Secretary of State filing) - highest trust
    2. D&B / Risk Inform Business - secondary sources
    3. Credit Application - lowest trust (user-entered)

    Args:
        legal_names: List of legal names from different sources

    Returns:
        The most authoritative legal name
    """
    # TODO: Sort legal names by source trust level (highest first)
    # TODO: If Middesk is available, use it as the primary source
    # TODO: If Middesk is missing, use D&B or Risk Inform Business
    # TODO: If all high-trust sources are missing, use credit application
    # TODO: Return the selected legal name with source attribution
    if not legal_names:
        raise ValueError("No legal names available for determination")

    sorted_names = sorted(
        legal_names,
        key=lambda x: x.source_trust.value,
        reverse=True
    )

    middesk = [n for n in sorted_names if n.source_trust == SourceTrust.HIGHEST]
    high = [n for n in sorted_names if n.source_trust == SourceTrust.HIGH]
    medium = [n for n in sorted_names if n.source_trust == SourceTrust.MEDIUM]
    low = [n for n in sorted_names if n.source_trust == SourceTrust.LOW]

    if middesk:
        return middesk[0]

    if high:
        return high[0]

    if medium:
        return medium[0]

    return low[0]  


def _determine_headquarters_address(addresses: List[AddressInfo]) -> AddressInfo:
    """
    Determine the definitive headquarters address using source hierarchy.

    Same ranking as legal names:
    1. Middesk - highest trust
    2. D&B / Risk Inform Business - secondary sources
    3. Credit Application - lowest trust

    Args:
        addresses: List of addresses from different sources

    Returns:
        The most authoritative headquarters address
    """
    # TODO: Filter addresses by type (prefer HQ or registered over mailing)
    # TODO: Sort addresses by source trust level (highest first)
    # TODO: If Middesk is available, use it as the primary source
    # TODO: If Middesk is missing, use D&B or Risk Inform Business
    # TODO: If all high-trust sources are missing, use credit application
    # TODO: Mark the selected address as primary (is_primary = True)
    # TODO: Return the selected address with source attribution
    if not addresses:
        raise ValueError("No addresses available for determination")

    preferred_types = {AddressType.HEADQUARTERS, AddressType.REGISTERED}

    preferred_addresses = [
        addr for addr in addresses if addr.address_type in preferred_types
    ]

    candidate_addresses = preferred_addresses if preferred_addresses else addresses

    sorted_addresses = sorted(
        candidate_addresses,
        key=lambda x: x.source_trust.value,
        reverse=True
    )


    middesk = [a for a in sorted_addresses if a.source_trust == SourceTrust.HIGHEST]
    high = [a for a in sorted_addresses if a.source_trust == SourceTrust.HIGH]
    medium = [a for a in sorted_addresses if a.source_trust == SourceTrust.MEDIUM]
    low = [a for a in sorted_addresses if a.source_trust == SourceTrust.LOW]


    if middesk:
        selected = middesk[0]
    elif high:
        selected = high[0]
    elif medium:
        selected = medium[0]
    else:
        selected = low[0]

    selected.is_primary = True

    return selected


def _extract_dba(
    application_profile: ApplicationProfile,
    doc_records: List[DocumentRecord]
) -> Optional[SourcedValue]:
    """
    Extract DBA (Doing Business As) name if applicable.

    Args:
        application_profile: Credit application data
        doc_records: All document records

    Returns:
        SourcedValue with DBA name, or None if not found
    """
    # TODO: Check credit application for DBA field
    # TODO: Check if application listed a DBA where legal name was expected
    # TODO: Cross-reference with Middesk to resolve true legal name vs DBA
    # TODO: Return SourcedValue if DBA found, None otherwise
    raise NotImplementedError("Module 5: _extract_dba not yet implemented")


def _detect_conflicts(
    legal_names: List[SourcedValue],
    addresses: List[AddressInfo]
) -> List[Conflict]:
    """
    Detect conflicts between data sources.

    Args:
        legal_names: List of legal names from different sources
        addresses: List of addresses from different sources

    Returns:
        List of detected conflicts
    """
    conflicts = []

    # TODO: Check for conflicting legal names
    # - Normalize all names for comparison
    # - If names differ, create Conflict object
    # - Determine severity (CRITICAL if major difference, WARNING if minor)
    # - List all different values with their sources

    # TODO: Check for conflicting addresses
    # - Normalize all addresses for comparison
    # - If addresses differ meaningfully (not just formatting), create Conflict
    # - Determine if difference is mailing vs HQ vs registered address
    # - Determine severity (CRITICAL if all claim to be HQ, WARNING if different types)

    # TODO: Check for DBA confusion
    # - If application lists DBA where legal name expected, flag it
    # - Create Conflict with INFO severity

    return conflicts


def _requires_manual_review(conflicts: List[Conflict]) -> bool:
    """
    Determine if manual review is required based on conflicts.

    Args:
        conflicts: List of detected conflicts

    Returns:
        True if manual review is needed, False otherwise
    """
    # TODO: Check if any CRITICAL conflicts exist
    # TODO: Check if multiple WARNING conflicts exist
    # TODO: Return True if manual review needed, False otherwise
    raise NotImplementedError("Module 5: _requires_manual_review not yet implemented")


def _generate_determination_notes(
    legal_name: SourcedValue,
    headquarters_address: AddressInfo,
    conflicts: List[Conflict]
) -> List[str]:
    """
    Generate human-readable notes about the determination.

    Args:
        legal_name: Determined legal name
        headquarters_address: Determined headquarters address
        conflicts: List of detected conflicts

    Returns:
        List of note strings
    """
    notes = []

    # TODO: Add note about legal name source
    # - "Legal name determined from Middesk (highest trust)"
    # - "Legal name from credit application (no higher-trust sources available)"

    # TODO: Add note about address source
    # - "Headquarters address determined from Middesk (highest trust)"
    # - "Address from D&B report (Middesk not available)"

    # TODO: Add notes about conflicts
    # - "Conflict detected: Legal name differs between Middesk and credit application"
    # - "Multiple addresses found - review recommended"

    # TODO: Add notes about data quality
    # - "High confidence - all sources agree"
    # - "Low confidence - limited high-trust sources available"

    return notes


# ============================================================================
# Helper Functions
# ============================================================================

def _normalize_legal_name(name: str) -> str:
    """
    Normalize legal name for comparison.

    Args:
        name: Raw legal name

    Returns:
        Normalized legal name
    """
    # TODO: Import and use normalize_business_name from verifier.py
    # TODO: Apply additional normalization specific to legal names
    raise NotImplementedError("Module 5: _normalize_legal_name not yet implemented")


def _normalize_address(address: str) -> str:
    """
    Normalize address for comparison.

    Args:
        address: Raw address

    Returns:
        Normalized address
    """
    # TODO: Import and use normalize_address from verifier.py
    # TODO: Apply additional normalization specific to addresses
    raise NotImplementedError("Module 5: _normalize_address not yet implemented")


def _classify_address_type(
    address: str,
    doc_type: DocumentType,
    context: str = ""
) -> AddressType:
    """
    Classify the type of address based on context.

    Args:
        address: The address string
        doc_type: Type of document the address came from
        context: Additional context (label, surrounding text, etc.)

    Returns:
        AddressType classification
    """
    # TODO: Check context for keywords like "mailing", "registered", "headquarters"
    # TODO: For Middesk, check if it's from "Registered Office Address" field
    # TODO: For other reports, use heuristics to classify
    # TODO: Default to PHYSICAL if unclear
    raise NotImplementedError("Module 5: _classify_address_type not yet implemented")


def _get_source_trust(doc_type: DocumentType) -> SourceTrust:
    """
    Get the trust level for a document type.

    Args:
        doc_type: Type of document

    Returns:
        Trust level for that source
    """
    return SOURCE_TRUST_MAP.get(doc_type, SourceTrust.LOW)


def _calculate_name_confidence(
    name: str,
    source: str,
    all_names: List[SourcedValue]
) -> float:
    """
    Calculate confidence score for a legal name.

    Args:
        name: The legal name
        source: Source of the name
        all_names: All legal names from all sources

    Returns:
        Confidence score (0.0-1.0)
    """
    # TODO: Start with base confidence from source trust level
    # TODO: Increase confidence if multiple sources agree
    # TODO: Decrease confidence if sources conflict
    # TODO: Return final confidence score
    raise NotImplementedError("Module 5: _calculate_name_confidence not yet implemented")


def _calculate_address_confidence(
    address: str,
    source: str,
    all_addresses: List[AddressInfo]
) -> float:
    """
    Calculate confidence score for an address.

    Args:
        address: The address
        source: Source of the address
        all_addresses: All addresses from all sources

    Returns:
        Confidence score (0.0-1.0)
    """
    # TODO: Start with base confidence from source trust level
    # TODO: Increase confidence if multiple sources agree
    # TODO: Decrease confidence if sources conflict
    # TODO: Return final confidence score
    raise NotImplementedError("Module 5: _calculate_address_confidence not yet implemented")
