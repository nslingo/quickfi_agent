"""
models.py — Shared data models used across all modules.

These dataclasses / enums define the standard shape of data
as it flows through the pipeline. All modules should import from here
rather than defining their own structures.
"""

from dataclasses import dataclass, field
from typing import Any, Optional
from enum import Enum


class DocumentType(str, Enum):
    """
    All recognized report types in the QuickFi pipeline.
    UNKNOWN is assigned when classification confidence is below threshold.
    """
    CREDIT_APPLICATION    = "credit_application"
    DNB                   = "dnb"
    PAYNET                = "paynet"
    MIDDESK               = "middesk"
    EQUIFAX               = "equifax"
    RISK_INFORM_BUSINESS  = "risk_inform_business"
    RISK_INFORM_PERSONAL  = "risk_inform_personal"
    UNKNOWN               = "unknown"


class FileStatus(str, Enum):
    """
    Lifecycle status of a file as it moves through the ingestion pipeline.

    PENDING      — File has been uploaded but not yet validated or parsed
    VALID        — File passed validation and text was successfully extracted
    INVALID      — File failed validation (corrupted, empty, password-protected,
                   or unsupported type). See error_message for reason.
    DUPLICATE    — A report of this doc_type was already uploaded in this session.
                   If contents are identical, one is discarded. If contents differ,
                   both are kept but flagged for review.
    UNKNOWN_TYPE — File was parsed successfully but could not be classified
                   with sufficient confidence. Flagged for manual review.
    """
    PENDING      = "pending"
    VALID        = "valid"
    INVALID      = "invalid"
    DUPLICATE    = "duplicate"
    UNKNOWN_TYPE = "unknown_type"


@dataclass
class DocumentRecord:
    """
    The core data object for a single uploaded file.

    Created by Module 1 (ingestion) and passed through every subsequent module.
    Each module reads from and writes to this object — nothing else is passed
    between modules directly.

    Fields
    ------
    doc_id : str
        Unique identifier assigned at upload time (UUID4).
        Used to track the file through the entire pipeline.

    filename : str
        Original filename from the upload (e.g. 'DnBReport.pdf').

    file_type : str
        Detected file format: 'pdf' or 'html'.
        Determined by MIME type and file extension in uploader.detect_file_type().

    status : FileStatus
        Current pipeline status. Starts as PENDING, updated by each module.
        Downstream modules should skip records that are not VALID.

    raw_text : Optional[str]
        Plain text extracted from the file by parser.py.
        None until extraction is complete.

    doc_type : Optional[DocumentType]
        Classified report type, set by classifier.py (Module 2).
        None until classification is complete.

    classification_confidence : Optional[float]
        Confidence score (0.0–1.0) for the assigned doc_type.
        None until classification is complete.
        Scores below 0.85 trigger the LLM fallback in classifier.py.

    classification_scores : dict
        Per-type confidence scores from keyword matching.
        e.g. { "dnb": 0.91, "paynet": 0.12, "middesk": 0.04, ... }
        Populated even for UNKNOWN_TYPE records — surfaced to the user
        in Module 9 output so they can manually identify the document.

    error_message : Optional[str]
        Human-readable explanation of why a file is INVALID or UNKNOWN_TYPE.
        Displayed directly to the user in the frontend.

    metadata : dict
        Supplementary file info populated at upload time.
        Includes: upload_timestamp, file_size_bytes, page_count (PDFs only).
    """
    doc_id: str
    filename: str
    file_type: str
    status: FileStatus                        = FileStatus.PENDING
    raw_text: Optional[str]                   = None
    doc_type: Optional[DocumentType]          = None
    classification_confidence: Optional[float] = None
    classification_scores: dict               = field(default_factory=dict)
    error_message: Optional[str]              = None
    metadata: dict                            = field(default_factory=dict)
    # Typed as Any for now to avoid a hard dependency between utils and the extraction submodule...?
    application_profile: Optional[Any]        = None


    def is_processable(self) -> bool:
        """
        Returns True if this record is in a state where downstream
        modules should process it (i.e. status is VALID).

        Use this guard at the start of each module to skip bad records:
            if not record.is_processable():
                continue
        """
        return self.status == FileStatus.VALID


    def mark_invalid(self, reason: str) -> None:
        """
        Convenience method to mark a record as invalid with a reason.
        Sets status to INVALID and populates error_message.

        Args:
            reason — Human-readable explanation (shown to user in frontend)
        """
        self.status = FileStatus.INVALID
        self.error_message = reason


    def mark_unknown_type(self, scores: dict) -> None:
        """
        Convenience method to mark a record as unclassifiable.
        Sets status to UNKNOWN_TYPE and stores all per-type scores
        so the user can see what the classifier found.

        Args:
            scores — Dict of { doc_type_string: confidence_float }
        """
        self.status = FileStatus.UNKNOWN_TYPE
        self.classification_scores = scores
        self.error_message = (
            "This file could not be automatically classified. "
            "Please review it manually and identify the report type."
        )


    def to_dict(self) -> dict:
        """
        Serializes the DocumentRecord to a plain dict for JSON output.
        Used by the pipeline summary and frontend response.
        """
        return {
            "doc_id":                    self.doc_id,
            "filename":                  self.filename,
            "file_type":                 self.file_type,
            "status":                    self.status.value,
            "doc_type":                  self.doc_type.value if self.doc_type else None,
            "classification_confidence": self.classification_confidence,
            "classification_scores":     self.classification_scores,
            "error_message":             self.error_message,
            "metadata":                  self.metadata,
        }