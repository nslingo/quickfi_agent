"""
models.py — Data Models for Credit Application Extraction

Defines structured data models for the extracted application information.
"""

from dataclasses import dataclass, field
from typing import Optional, List, Dict
from datetime import date


@dataclass
class FieldExtraction:
    """
    Represents a single extracted field with metadata.

    Attributes:
        value: The extracted value (can be None if missing)
        confidence: Confidence score 0.0-1.0 for extraction accuracy
        source_page: PDF page number where this was extracted
        source_position: Approximate position on page (for debugging)
        is_critical: Whether this field is critical for pipeline continuation
        validation_status: 'valid', 'missing', 'suspicious', 'invalid'
        validation_message: Human-readable message about validation
        suggested_correction: If typo detected, suggested correct value
    """
    value: Optional[str] = None
    confidence: float = 0.0
    source_page: Optional[int] = None
    source_position: Optional[str] = None
    is_critical: bool = False
    validation_status: str = "valid"
    validation_message: Optional[str] = None
    suggested_correction: Optional[str] = None


@dataclass
class DealerInfo:
    """Dealer information from credit application."""
    name: FieldExtraction = field(default_factory=FieldExtraction)
    contact_name: FieldExtraction = field(default_factory=FieldExtraction)
    phone: FieldExtraction = field(default_factory=FieldExtraction)
    email: FieldExtraction = field(default_factory=FieldExtraction)
    address: FieldExtraction = field(default_factory=FieldExtraction)


@dataclass
class BusinessInfo:
    """Business/company information from credit application."""
    legal_name: FieldExtraction = field(default_factory=FieldExtraction)
    dba: FieldExtraction = field(default_factory=FieldExtraction)
    address: FieldExtraction = field(default_factory=FieldExtraction)
    phone: FieldExtraction = field(default_factory=FieldExtraction)
    email: FieldExtraction = field(default_factory=FieldExtraction)
    ein: FieldExtraction = field(default_factory=FieldExtraction)
    business_type: FieldExtraction = field(default_factory=FieldExtraction)
    years_in_business: FieldExtraction = field(default_factory=FieldExtraction)
    employee_count: FieldExtraction = field(default_factory=FieldExtraction)
    state_of_incorporation: FieldExtraction = field(default_factory=FieldExtraction)


@dataclass
class ApplicantInfo:
    """Applicant (person submitting application) information."""
    full_name: FieldExtraction = field(default_factory=FieldExtraction)
    title: FieldExtraction = field(default_factory=FieldExtraction)
    address: FieldExtraction = field(default_factory=FieldExtraction)
    ssn: FieldExtraction = field(default_factory=FieldExtraction)
    dob: FieldExtraction = field(default_factory=FieldExtraction)
    phone: FieldExtraction = field(default_factory=FieldExtraction)
    email: FieldExtraction = field(default_factory=FieldExtraction)


@dataclass
class TransactionInfo:
    """Transaction/financing details."""
    equipment_type: FieldExtraction = field(default_factory=FieldExtraction)
    equipment_cost: FieldExtraction = field(default_factory=FieldExtraction)
    financing_amount: FieldExtraction = field(default_factory=FieldExtraction)
    vendor_name: FieldExtraction = field(default_factory=FieldExtraction)
    down_payment: FieldExtraction = field(default_factory=FieldExtraction)


@dataclass
class GuarantorInfo:
    """Guarantor (personally liable party) information."""
    full_name: FieldExtraction = field(default_factory=FieldExtraction)
    address: FieldExtraction = field(default_factory=FieldExtraction)
    ssn: FieldExtraction = field(default_factory=FieldExtraction)
    dob: FieldExtraction = field(default_factory=FieldExtraction)
    ownership_percent: FieldExtraction = field(default_factory=FieldExtraction)
    phone: FieldExtraction = field(default_factory=FieldExtraction)
    email: FieldExtraction = field(default_factory=FieldExtraction)


@dataclass
class SignatureInfo:
    """Electronic signature verification information."""
    signer_name: FieldExtraction = field(default_factory=FieldExtraction)
    signature_date: FieldExtraction = field(default_factory=FieldExtraction)
    ip_address: FieldExtraction = field(default_factory=FieldExtraction)
    verification_status: FieldExtraction = field(default_factory=FieldExtraction)


@dataclass
class ApplicationProfile:
    """
    Complete structured profile extracted from Credit Application PDF.

    This is the authoritative reference for all downstream modules.
    """
    # Document metadata
    doc_id: str
    filename: str
    extraction_timestamp: str

    # Extracted sections
    dealer: DealerInfo = field(default_factory=DealerInfo)
    business: BusinessInfo = field(default_factory=BusinessInfo)
    applicant: ApplicantInfo = field(default_factory=ApplicantInfo)
    transaction: TransactionInfo = field(default_factory=TransactionInfo)
    guarantors: List[GuarantorInfo] = field(default_factory=list)
    signature: SignatureInfo = field(default_factory=SignatureInfo)

    # Validation summary
    has_critical_errors: bool = False
    critical_errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    # Special flags
    applicant_is_guarantor: bool = False
    guarantor_present: bool = False

    def to_dict(self) -> Dict:
        """Convert to dictionary for JSON serialization."""
        # TODO: Implement recursive dict conversion
        raise NotImplementedError("TODO: Convert ApplicationProfile to dict")

    def get_critical_fields(self) -> List[str]:
        """Return list of all critical fields that are missing/invalid."""
        # TODO: Iterate through all FieldExtraction objects marked as critical
        raise NotImplementedError("TODO: Get list of critical field errors")
