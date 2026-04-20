"""
models.py — Data Models for Report Verification (Module 4)

Defines structured data models for verification results.
"""

from dataclasses import dataclass, field
from typing import List, Optional, Dict
from enum import Enum


class MatchConfidence(str, Enum):
    """Confidence levels for entity matching."""
    HIGH = "high"              # 85%+ similarity, all fields match
    MEDIUM = "medium"          # 60-85% similarity, needs review
    LOW = "low"                # <60% similarity, likely mismatch
    EXACT = "exact"            # 100% match on all fields


class ReportStatus(str, Enum):
    """Status of a pulled report."""
    MATCHED = "matched"                    # Correctly matched to entity
    PROBABLE_MATCH = "probable_match"      # Likely match, needs confirmation
    MISMATCHED = "mismatched"              # Wrong entity
    MISSING = "missing"                    # Required but not found
    UNREQUESTED = "unrequested"            # Extra report not requested


@dataclass
class EntityMatch:
    """
    Results of matching a report to an entity from the credit application.

    Attributes:
        entity_type: Type of entity (business, personal/guarantor)
        entity_name: Expected name from application
        report_name: Name found in report
        name_match_score: Fuzzy match score for names (0.0-1.0)
        ein_match: Whether EIN matches (if applicable)
        address_match_score: Fuzzy match score for addresses (0.0-1.0)
        entity_address: Expected address from application
        report_address: Address found in report
        overall_confidence: Overall match confidence level
        match_notes: List of notes about the match (discrepancies, normalizations)
    """
    entity_type: str
    entity_name: Optional[str] = None
    report_name: Optional[str] = None
    name_match_score: float = 0.0
    ein_match: Optional[bool] = None
    address_match_score: float = 0.0
    entity_address: Optional[str] = None
    report_address: Optional[str] = None
    overall_confidence: MatchConfidence = MatchConfidence.LOW
    match_notes: List[str] = field(default_factory=list)


@dataclass
class ReportVerification:
    """
    Verification results for a single report.

    Attributes:
        doc_id: Document ID from pipeline
        doc_type: Type of report (dnb, paynet, equifax, etc.)
        status: Verification status
        entity_match: Match results if applicable
        is_required: Whether this report was required
        issues: List of issues found
    """
    doc_id: str
    doc_type: str
    status: ReportStatus
    entity_match: Optional[EntityMatch] = None
    is_required: bool = False
    issues: List[str] = field(default_factory=list)


@dataclass
class VerificationResult:
    """
    Complete verification results for all reports in a batch.

    Attributes:
        application_doc_id: Document ID of the credit application
        business_name: Business name from application
        business_ein: EIN from application
        guarantor_present: Whether guarantor exists in application

        verified_reports: List of successfully matched reports
        missing_reports: List of required reports that are missing
        unrequested_reports: List of extra reports that weren't expected
        mismatched_reports: List of reports that don't match expected entities

        has_all_required: Whether all required reports are present and matched
        verification_passed: Overall pass/fail status
        summary: Human-readable summary of verification
    """
    application_doc_id: str
    business_name: Optional[str] = None
    business_ein: Optional[str] = None
    guarantor_present: bool = False

    verified_reports: List[ReportVerification] = field(default_factory=list)
    missing_reports: List[str] = field(default_factory=list)
    unrequested_reports: List[ReportVerification] = field(default_factory=list)
    mismatched_reports: List[ReportVerification] = field(default_factory=list)

    has_all_required: bool = False
    verification_passed: bool = False
    summary: str = ""

    def to_dict(self) -> Dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "application_doc_id": self.application_doc_id,
            "business_name": self.business_name,
            "business_ein": self.business_ein,
            "guarantor_present": self.guarantor_present,
            "verified_reports": [
                {
                    "doc_id": r.doc_id,
                    "doc_type": r.doc_type,
                    "status": r.status.value,
                    "is_required": r.is_required,
                    "entity_match": {
                        "entity_type": r.entity_match.entity_type,
                        "entity_name": r.entity_match.entity_name,
                        "report_name": r.entity_match.report_name,
                        "name_match_score": r.entity_match.name_match_score,
                        "ein_match": r.entity_match.ein_match,
                        "address_match_score": r.entity_match.address_match_score,
                        "overall_confidence": r.entity_match.overall_confidence.value,
                        "match_notes": r.entity_match.match_notes,
                    } if r.entity_match else None,
                    "issues": r.issues,
                }
                for r in self.verified_reports
            ],
            "missing_reports": self.missing_reports,
            "unrequested_reports": [
                {
                    "doc_id": r.doc_id,
                    "doc_type": r.doc_type,
                    "status": r.status.value,
                }
                for r in self.unrequested_reports
            ],
            "mismatched_reports": [
                {
                    "doc_id": r.doc_id,
                    "doc_type": r.doc_type,
                    "status": r.status.value,
                    "issues": r.issues,
                }
                for r in self.mismatched_reports
            ],
            "has_all_required": self.has_all_required,
            "verification_passed": self.verification_passed,
            "summary": self.summary,
        }
