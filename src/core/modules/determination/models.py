"""
models.py — Data Models for Legal Name & Address Determination (Module 5)

Defines structured data models for determination results.
"""

from dataclasses import dataclass, field
from typing import List, Optional, Dict
from enum import Enum


class SourceTrust(str, Enum):
    """Trust levels for data sources."""
    HIGHEST = "highest"      # Middesk (Secretary of State filing)
    HIGH = "high"            # D&B, Risk Inform Business
    MEDIUM = "medium"        # PayNet, other business reports
    LOW = "low"              # Credit Application (user-entered)


class ConflictSeverity(str, Enum):
    """Severity of conflicts detected."""
    CRITICAL = "critical"    # Major discrepancies requiring manual review
    WARNING = "warning"      # Minor differences (formatting, abbreviations)
    INFO = "info"            # Informational only


class AddressType(str, Enum):
    """Type of address."""
    HEADQUARTERS = "headquarters"
    REGISTERED = "registered"
    MAILING = "mailing"
    PHYSICAL = "physical"


@dataclass
class SourcedValue:
    """
    A value with its source attribution and confidence.

    Attributes:
        value: The actual value (name, address, etc.)
        source: Document type that provided this value
        source_trust: Trust level of the source
        confidence_score: Confidence in this value (0.0-1.0)
        raw_value: Original value before normalization
    """
    value: str
    source: str
    source_trust: SourceTrust
    confidence_score: float = 1.0
    raw_value: Optional[str] = None

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "value": self.value,
            "source": self.source,
            "source_trust": self.source_trust.value,
            "confidence_score": self.confidence_score,
            "raw_value": self.raw_value or self.value,
        }


@dataclass
class Conflict:
    """
    Represents a conflict between data sources.

    Attributes:
        field_name: Name of the field with conflict (legal_name, address, etc.)
        severity: Severity level of the conflict
        description: Human-readable description of the conflict
        values: List of conflicting values from different sources
        resolution: How the conflict was resolved (if applicable)
    """
    field_name: str
    severity: ConflictSeverity
    description: str
    values: List[SourcedValue]
    resolution: Optional[str] = None

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "field_name": self.field_name,
            "severity": self.severity.value,
            "description": self.description,
            "values": [v.to_dict() for v in self.values],
            "resolution": self.resolution,
        }


@dataclass
class AddressInfo:
    """
    Complete address information with metadata.

    Attributes:
        address: The address value
        address_type: Type of address (HQ, registered, mailing)
        source: Document type that provided this address
        source_trust: Trust level of the source
        confidence_score: Confidence in this address (0.0-1.0)
        is_primary: Whether this is the primary address
        raw_value: Original address before normalization
    """
    address: str
    address_type: AddressType
    source: str
    source_trust: SourceTrust
    confidence_score: float = 1.0
    is_primary: bool = False
    raw_value: Optional[str] = None

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "address": self.address,
            "address_type": self.address_type.value,
            "source": self.source,
            "source_trust": self.source_trust.value,
            "confidence_score": self.confidence_score,
            "is_primary": self.is_primary,
            "raw_value": self.raw_value or self.address,
        }


@dataclass
class DeterminationResult:
    """
    Final determination of legal name and address.

    Attributes:
        legal_name: Determined legal name with source attribution
        headquarters_address: Determined HQ address with source attribution
        dba: Doing Business As name (if applicable)
        all_addresses: All addresses found across sources
        conflicts_detected: List of conflicts found
        requires_manual_review: Whether manual review is needed
        determination_notes: Additional notes about the determination
    """
    legal_name: SourcedValue
    headquarters_address: AddressInfo
    dba: Optional[SourcedValue] = None
    all_addresses: List[AddressInfo] = field(default_factory=list)
    conflicts_detected: List[Conflict] = field(default_factory=list)
    requires_manual_review: bool = False
    determination_notes: List[str] = field(default_factory=list)

    @property
    def has_conflicts(self) -> bool:
        """Check if any conflicts were detected."""
        return len(self.conflicts_detected) > 0

    @property
    def has_critical_conflicts(self) -> bool:
        """Check if any critical conflicts were detected."""
        return any(c.severity == ConflictSeverity.CRITICAL for c in self.conflicts_detected)

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        result = {
            "legal_name": self.legal_name.to_dict(),
            "headquarters_address": self.headquarters_address.to_dict(),
            "dba": self.dba.to_dict() if self.dba else None,
            "all_addresses": [addr.to_dict() for addr in self.all_addresses],
            "conflicts_detected": [c.to_dict() for c in self.conflicts_detected],
            "requires_manual_review": self.requires_manual_review,
            "determination_notes": self.determination_notes,
            "has_conflicts": self.has_conflicts,
            "has_critical_conflicts": self.has_critical_conflicts,
        }
        return result
