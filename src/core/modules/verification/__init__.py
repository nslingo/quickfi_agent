"""
Module 4: Report Verification Logic

Cross-checks pulled reports against the credit application to confirm
the right reports were pulled for the right entity.
"""

from src.core.modules.verification.verifier import verify_reports
from src.core.modules.verification.models import (
    VerificationResult,
    ReportVerification,
    EntityMatch,
    MatchConfidence,
    ReportStatus,
)

__all__ = [
    "verify_reports",
    "VerificationResult",
    "ReportVerification",
    "EntityMatch",
    "MatchConfidence",
    "ReportStatus",
]
