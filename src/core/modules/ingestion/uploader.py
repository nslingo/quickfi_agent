"""
uploader.py — Module 1: File Upload Handling

Responsible for:
  - Accepting multiple files from a multipart/form-data request
  - Assigning each file a unique document ID
  - Detecting file type (MIME type + extension)
  - Storing files temporarily before processing
  - Routing each file to the correct parser based on type
  - Returning a list of DocumentRecord objects ready for parsing
"""

import uuid
from typing import List
from src.core.utils.models import DocumentRecord, FileStatus


def handle_upload(files: list) -> List[DocumentRecord]:
    """
    Entry point for file upload. Accepts a list of raw uploaded file objects
    (e.g. from FastAPI's UploadFile or Flask's request.files).

    For each file:
      1. Assign a unique doc_id (UUID)
      2. Detect its file type
      3. Store it temporarily
      4. Create and return a DocumentRecord with status PENDING

    Returns a list of DocumentRecord objects to be passed to the parser.
    """
    import time

    doc_records = []

    for file_obj in files:
        # Extract file info (assumes dict-like object with 'filename', 'content', 'mime_type')
        filename = file_obj.get('filename', 'unknown.pdf')
        file_bytes = file_obj.get('content', b'')
        mime_type = file_obj.get('mime_type', 'application/octet-stream')

        # Generate unique ID
        doc_id = assign_doc_id()

        # Detect file type
        file_type = detect_file_type(filename, mime_type)

        # Store temporarily
        file_path = store_file_temporarily(file_bytes, doc_id, file_type)

        # Create DocumentRecord
        record = DocumentRecord(
            doc_id=doc_id,
            filename=filename,
            file_type=file_type,
            status=FileStatus.PENDING,
            metadata={
                'file_path': file_path,
                'upload_timestamp': time.time(),
                'file_size_bytes': len(file_bytes),
            }
        )

        doc_records.append(record)

    return doc_records


def assign_doc_id() -> str:
    """
    Generates a unique document ID for tracking a file through the pipeline.
    Uses UUID4 for randomness.

    Returns a string UUID.
    """
    return str(uuid.uuid4())


def detect_file_type(filename: str, mime_type: str) -> str:
    """
    Determines the file type of an uploaded file using both its MIME type
    and file extension. Extension takes precedence if MIME type is ambiguous.

    Supported types: .pdf, .html, .htm

    Returns a normalized string: 'pdf', 'html', or 'unknown'.

    Args:
        filename  — Original filename from the upload (e.g. 'DnBReport.pdf')
        mime_type — MIME type reported by the browser (e.g. 'application/pdf')
    """
    # Check extension first
    filename_lower = filename.lower()
    if filename_lower.endswith('.pdf'):
        return 'pdf'
    elif filename_lower.endswith('.html') or filename_lower.endswith('.htm'):
        return 'html'

    # Fall back to MIME type
    mime_lower = mime_type.lower()
    if 'pdf' in mime_lower:
        return 'pdf'
    elif 'html' in mime_lower:
        return 'html'

    return 'unknown'


def store_file_temporarily(file_bytes: bytes, doc_id: str, file_type: str) -> str:
    """
    Saves the raw file bytes to temporary storage and returns the storage path.
    Initially can write to /tmp/quickfi/{doc_id}.{ext}.
    In production, should upload to S3 or equivalent object storage.

    Args:
        file_bytes — Raw bytes of the uploaded file
        doc_id     — Unique document ID (used as filename)
        file_type  — 'pdf' or 'html' (used for file extension)

    Returns the local or remote path where the file is stored.
    """
    import os

    # Create temp directory if it doesn't exist
    temp_dir = "/tmp/quickfi"
    os.makedirs(temp_dir, exist_ok=True)

    # Construct file path
    file_path = os.path.join(temp_dir, f"{doc_id}.{file_type}")

    # Write bytes to file
    with open(file_path, "wb") as f:
        f.write(file_bytes)

    return file_path


def route_to_parser(doc_record: DocumentRecord, file_path: str) -> DocumentRecord:
    """
    Looks at a DocumentRecord's file_type and calls the appropriate
    parsing function from parser.py:
      - 'pdf'  → call extract_text_from_pdf()
      - 'html' → call extract_text_from_html()
      - other  → mark status as INVALID with a clear error message

    Updates and returns the DocumentRecord with raw_text populated
    (or status set to INVALID if routing fails).
    """
    from src.core.modules.ingestion.parser import extract_text_from_pdf, extract_text_from_html

    try:
        if doc_record.file_type == 'pdf':
            doc_record.raw_text = extract_text_from_pdf(file_path)
        elif doc_record.file_type == 'html':
            doc_record.raw_text = extract_text_from_html(file_path)
        else:
            doc_record.mark_invalid(f"Unsupported file type: {doc_record.file_type}")
            return doc_record

        # Check if text extraction was successful
        if not doc_record.raw_text or len(doc_record.raw_text.strip()) < 50:
            doc_record.mark_invalid("Could not extract sufficient text from this file.")
        else:
            doc_record.status = FileStatus.VALID

    except Exception as e:
        doc_record.mark_invalid(f"Error parsing file: {str(e)}")

    return doc_record


def check_for_duplicates(
    new_records: List[DocumentRecord],
    existing_records: List[DocumentRecord]
) -> List[DocumentRecord]:
    """
    After classification (Module 2), checks whether any two records share
    the same doc_type. Called again after classification is complete.

    If exact duplicates (same type, same content): keep one, mark the other DUPLICATE.
    If same type but different content: flag both for review but keep both.

    Args:
        new_records      — Records from the current upload batch
        existing_records — Records already processed in this session

    Returns updated list with DUPLICATE statuses set where appropriate.
    """
    import hashlib

    all_records = existing_records + new_records
    seen_types = {}

    for record in all_records:
        if not record.doc_type or record.doc_type.value == "unknown":
            continue

        doc_type_str = record.doc_type.value

        # Create content hash for duplicate detection
        content_hash = None
        if record.raw_text:
            content_hash = hashlib.md5(record.raw_text.encode()).hexdigest()

        if doc_type_str not in seen_types:
            seen_types[doc_type_str] = [(record, content_hash)]
        else:
            # Found duplicate type
            first_record, first_hash = seen_types[doc_type_str][0]

            if content_hash and first_hash and content_hash == first_hash:
                # Exact duplicate - mark current as duplicate
                record.status = FileStatus.DUPLICATE
                record.error_message = f"Duplicate {doc_type_str} report detected (identical content)."
            else:
                # Same type, different content - flag for review
                record.error_message = f"Multiple {doc_type_str} reports uploaded with different content. Please review."
                first_record.error_message = f"Multiple {doc_type_str} reports uploaded with different content. Please review."

            seen_types[doc_type_str].append((record, content_hash))

    return new_records