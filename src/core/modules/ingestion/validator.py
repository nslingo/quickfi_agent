"""
validator.py — Module 1: File Validation

Responsible for:
  - Validating uploaded files before they enter the parsing pipeline
  - Detecting corrupted, empty, or password-protected files
  - Returning clear error reasons so the frontend can notify the user
  - Marking DocumentRecords with INVALID status when validation fails

Validation runs immediately after upload, before any text extraction.
"""

from src.utils.models import DocumentRecord, FileStatus
import os


def validate_file(doc_record: DocumentRecord, file_path: str) -> DocumentRecord:
    """
    Master validation function. Runs all checks on a file in sequence:
      1. Check if file is empty
      2. Check if file is corrupted (unreadable)
      3. Check if PDF is password-protected
      4. Check if file type is supported

    If any check fails, sets doc_record.status = INVALID and
    doc_record.error_message to a user-friendly explanation.

    If all checks pass, sets doc_record.status = VALID.

    Args:
        doc_record — The DocumentRecord for this file
        file_path  — Path to the temporarily stored file

    Returns the updated DocumentRecord.

    TODO:
      - Call each check function below in order
      - Short-circuit on first failure (don't continue if already invalid)
      - Return record with VALID status if all checks pass
    """
    file_type = doc_record.file_type

    if is_empty_file(file_path):
        doc_record.status = FileStatus.INVALID
        doc_record.error_message = build_validation_error("empty")
        return doc_record

    if is_corrupted(file_path, file_type):
        doc_record.status = FileStatus.INVALID
        doc_record.error_message = build_validation_error("corrupted")
        return doc_record

    if file_type == "pdf" and is_password_protected(file_path):
        doc_record.status = FileStatus.INVALID
        doc_record.error_message = build_validation_error("password_protected")
        return doc_record

    if not is_supported_file_type(file_type):
        doc_record.status = FileStatus.INVALID
        doc_record.error_message = build_validation_error("unsupported_type")
        return doc_record

    doc_record.status = FileStatus.VALID
    return doc_record


def is_empty_file(file_path: str) -> bool:
    """
    Checks whether the file has zero or near-zero bytes.

    Args:
        file_path — Path to the file

    Returns True if the file is empty, False otherwise.

    TODO:
      - Use os.path.getsize(file_path) == 0
      - Consider a minimum viable size (e.g. < 100 bytes = effectively empty)
    """
    smallest_size = 100
    file_size = os.path.getsize(file_path)
    return file_size < smallest_size

from bs4 import BeautifulSoup
import pdfplumber

def is_corrupted(file_path: str, file_type: str) -> bool:
    """
    Attempts to open the file using the appropriate library to detect corruption.
    For PDFs: try opening with pdfplumber. For HTML: try parsing with BeautifulSoup.
    If an exception is raised, the file is considered corrupted.

    Args:
        file_path — Path to the file
        file_type — 'pdf' or 'html'

    Returns True if the file cannot be opened/parsed, False if it opens cleanly.

    TODO:
      - Wrap open attempt in try/except
      - For PDF: use pdfplumber.open() inside a with block
      - For HTML: attempt BeautifulSoup parse
      - Return True if exception is raised, False otherwise
    """
    try:
        if file_type == "pdf":
            with pdfplumber.open(file_path) as pdf:
                _ = pdf.pages
        elif file_type == "html":
            with open(file_path, "r", encoding = "utf-8") as input:
                content = input.read()
            BeautifulSoup(content, "1xm1")
        else:            
          raise ValueError(f"Unsupported file_type: '{file_type}'. Expected 'pdf' or 'html'.")
        return False
    except ValueError:
        raise
    except Exception:
        return True

    pass

from pypdf import PdfReader

def is_password_protected(file_path: str) -> bool:
    """
    Checks whether a PDF file is encrypted/password-protected.
    Only relevant for PDF files.

    Args:
        file_path — Path to the PDF file

    Returns True if the PDF is encrypted, False otherwise.

    TODO:
      - Use pypdf: reader = PdfReader(file_path)
      - Check reader.is_encrypted
      - Return True if encrypted
    """
    reader = PdfReader(file_path) 
    return reader.is_encrypted
    pass


def is_supported_file_type(file_type: str) -> bool:
    """
    Checks whether the detected file type is supported by the pipeline.
    Currently supported: 'pdf', 'html'.

    Args:
        file_type — Detected file type string from uploader.detect_file_type()

    Returns True if supported, False otherwise.

    TODO:
      - Simple check: return file_type in ['pdf', 'html']
    """
    return file_type in ['pdf', 'html']


def build_validation_error(reason: str) -> str:
    """
    Builds a standardized, user-friendly error message string for a
    given validation failure reason.

    Args:
        reason — One of: 'empty', 'corrupted', 'password_protected', 'unsupported_type'

    Returns a human-readable string to be stored in doc_record.error_message.

    TODO:
      - Map reason keys to friendly messages, e.g.:
        'empty' → 'This file appears to be empty. Please upload a valid document.'
        'password_protected' → 'This PDF is password-protected. Please upload an unlocked version.'
      - Return a generic fallback for unrecognized reasons
    """
    messages = {
        "empty": "This file appears to be empty. Please upload a valid document.",
        "corrupted": "This file appears to be corrupted and could not be read. Please re-export or re-download the file and try again.",
        "password_protected": "This PDF is password-protected. Please upload an unlocked version.",
        "unsupported_type": "This file type is not supported. Please upload a PDF or HTML document.",
    }
    return messages.get(reason, f"This file could not be processed (reason: {reason}). Please try again or contact support.")