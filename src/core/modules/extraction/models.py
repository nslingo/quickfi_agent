"""
models.py — Data Models for Credit Application Extraction

Defines structured data models for the extracted application information.
"""

from dataclasses import dataclass, field, asdict
from typing import Optional, List, Dict, Any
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

    def to_dict(self) -> Dict[str, Any]:
        """Convert FieldExtraction to dictionary."""
        return {
            "value": self.value,
            "confidence": self.confidence,
            "source_page": self.source_page,
            "source_position": self.source_position,
            "is_critical": self.is_critical,
            "validation_status": self.validation_status,
            "validation_message": self.validation_message,
            "suggested_correction": self.suggested_correction,
        }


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

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert to dictionary for JSON serialization.

        Recursively converts all nested dataclasses to dictionaries.

        Returns:
            Dictionary representation suitable for JSON serialization
        """
        def _convert_field_extraction(fe: FieldExtraction) -> Dict[str, Any]:
            """Helper to convert FieldExtraction to dict."""
            return fe.to_dict()

        def _convert_info_class(info_obj: Any) -> Dict[str, Any]:
            """Helper to convert info classes (DealerInfo, BusinessInfo, etc.) to dict."""
            result = {}
            for field_name, field_value in info_obj.__dict__.items():
                if isinstance(field_value, FieldExtraction):
                    result[field_name] = _convert_field_extraction(field_value)
                else:
                    result[field_name] = field_value
            return result

        return {
            # Document metadata
            "doc_id": self.doc_id,
            "filename": self.filename,
            "extraction_timestamp": self.extraction_timestamp,

            # Extracted sections (convert nested dataclasses)
            "dealer": _convert_info_class(self.dealer),
            "business": _convert_info_class(self.business),
            "applicant": _convert_info_class(self.applicant),
            "transaction": _convert_info_class(self.transaction),
            "guarantors": [_convert_info_class(g) for g in self.guarantors],
            "signature": _convert_info_class(self.signature),

            # Validation summary
            "has_critical_errors": self.has_critical_errors,
            "critical_errors": self.critical_errors,
            "warnings": self.warnings,

            # Special flags
            "applicant_is_guarantor": self.applicant_is_guarantor,
            "guarantor_present": self.guarantor_present,
        }

    def get_critical_fields(self) -> List[str]:
        """
        Return list of all critical fields that are missing/invalid.

        Iterates through all FieldExtraction objects in the profile and
        identifies those marked as critical with invalid/missing status.

        Returns:
            List of field names (with path) that are critical and have errors
        """
        critical_field_errors = []

        def _check_field(section_name: str, field_name: str, field_obj: FieldExtraction):
            """Helper to check if a field is critical and has errors."""
            if field_obj.is_critical:
                if field_obj.validation_status in ("missing", "invalid"):
                    error_msg = f"{section_name}.{field_name}: {field_obj.validation_status}"
                    if field_obj.validation_message:
                        error_msg += f" - {field_obj.validation_message}"
                    critical_field_errors.append(error_msg)

        # Check business fields
        for field_name, field_value in self.business.__dict__.items():
            if isinstance(field_value, FieldExtraction):
                _check_field("business", field_name, field_value)

        # Check applicant fields
        for field_name, field_value in self.applicant.__dict__.items():
            if isinstance(field_value, FieldExtraction):
                _check_field("applicant", field_name, field_value)

        # Check guarantor fields (if critical)
        for i, guarantor in enumerate(self.guarantors):
            for field_name, field_value in guarantor.__dict__.items():
                if isinstance(field_value, FieldExtraction):
                    _check_field(f"guarantor[{i}]", field_name, field_value)

        # Check dealer fields (if any are marked critical)
        for field_name, field_value in self.dealer.__dict__.items():
            if isinstance(field_value, FieldExtraction):
                _check_field("dealer", field_name, field_value)

        # Check transaction fields (if any are marked critical)
        for field_name, field_value in self.transaction.__dict__.items():
            if isinstance(field_value, FieldExtraction):
                _check_field("transaction", field_name, field_value)

        # Check signature fields (if any are marked critical)
        for field_name, field_value in self.signature.__dict__.items():
            if isinstance(field_value, FieldExtraction):
                _check_field("signature", field_name, field_value)

        return critical_field_errors
