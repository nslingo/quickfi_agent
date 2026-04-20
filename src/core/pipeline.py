"""
pipeline.py — Core Pipeline Orchestrator

Responsible for:
  - Wiring all modules together in the correct order
  - Passing DocumentRecords between modules
  - Providing a single run_pipeline() entry point called by the API/backend

Current pipeline order:
  Upload → Validate → Parse → Classify → Extract → Verify → Check Duplicates

Each step receives the list of DocumentRecords and returns an updated list.
The pipeline short-circuits individual records on failure (INVALID status)
but continues processing other records in the batch.
"""

from typing import List, Optional
from src.core.utils.models import DocumentRecord, DocumentType, FileStatus


def run_pipeline(files: list) -> List[DocumentRecord]:
    """
    Main entry point. Accepts raw uploaded files, runs them through
    all active pipeline modules, and returns the final list of
    DocumentRecords with all fields populated.

    Current steps:
      1. handle_upload()              — assign IDs, detect types, store temporarily
      2. validate_file()              — check each file for corruption/empty/password
      3. route_to_parser()            — extract text from each valid file
      4. classify_batch()             — classify each file's report type
      5. extract_credit_application() — extract structured fields from credit apps
      6. verify_reports()             — cross-check reports against application
      7. check_for_duplicates()       — flag duplicate report types

    Args:
        files — List of raw uploaded file objects from the web framework

    Returns:
        Tuple of (doc_records, verification_result)
        - doc_records: List of DocumentRecords
        - verification_result: VerificationResult or None if no credit app found
    """
    from src.core.modules.ingestion.uploader import handle_upload
    from src.core.modules.ingestion.validator import validate_file
    from src.core.modules.ingestion.uploader import route_to_parser
    from src.core.modules.classification.classifier import classify_batch
    from src.core.modules.extraction.extractor import extract_credit_application
    from src.core.modules.verification.verifier import verify_reports
    from src.core.modules.ingestion.uploader import check_for_duplicates

    # Step 1: Handle upload (creates DocumentRecords)
    doc_records = handle_upload(files)

    # Step 2 & 3: Validate and parse each file
    for record in doc_records:
        if record.status == FileStatus.PENDING:
            # Validation needs file_path - we'll need to store this in the record
            # For now, assume file_path is stored in metadata
            file_path = record.metadata.get('file_path', '')
            record = validate_file(record, file_path)

            # Only parse if validation passed
            if record.status == FileStatus.VALID:
                record = route_to_parser(record, file_path)

    # Step 4: Classify valid records
    valid_records = filter_valid_records(doc_records)
    if valid_records:
        classify_batch(valid_records)

    # Step 5: Extract structured data from Credit Applications
    application_profile = None
    for record in valid_records:
        if record.doc_type == DocumentType.CREDIT_APPLICATION:
            file_path = record.metadata.get('file_path', '') or None
            try:
                profile = extract_credit_application(
                    doc_id=record.doc_id,
                    filename=record.filename,
                    raw_text=record.raw_text,
                    pdf_path=file_path,
                )
                record.application_profile = profile
                application_profile = profile  # Save for verification step

                if profile.has_critical_errors:
                    record.mark_invalid(
                        "Credit application is missing critical fields: "
                        + "; ".join(profile.critical_errors)
                    )
            except NotImplementedError:
                pass  # Module 3 not yet implemented

    # Step 6: Verify reports against credit application
    verification_result = None
    if application_profile:
        verification_result = verify_reports(application_profile, doc_records)

        # Store verification result in metadata for downstream use
        for record in doc_records:
            if record.doc_type == DocumentType.CREDIT_APPLICATION:
                record.metadata['verification_result'] = verification_result

    # Step 7: Check for duplicates across all classified records
    doc_records = check_for_duplicates(doc_records, [])

    return doc_records, verification_result


def filter_valid_records(doc_records: List[DocumentRecord]) -> List[DocumentRecord]:
    """
    Helper that returns only records with status=VALID from a list.
    Used between pipeline steps to skip invalid/duplicate records.

    Args:
        doc_records — Full list of DocumentRecords

    Returns filtered list containing only VALID records.
    """
    return [record for record in doc_records if record.status == FileStatus.VALID]


def summarize_pipeline_results(doc_records: List[DocumentRecord]) -> dict:
    """
    Generates a summary dict of the pipeline run for logging and
    for passing to the output formatting module (Module 9).

    Summary includes:
      - Total files uploaded
      - Count by status (valid, invalid, duplicate, unknown)
      - Count by doc_type
      - List of any errors or warnings

    Args:
        doc_records — Final list of DocumentRecords after full pipeline run

    Returns a dict summary.
    """
    from collections import Counter

    summary = {
        "total_files": len(doc_records),
        "status_counts": {},
        "doc_type_counts": {},
        "errors": [],
        "warnings": []
    }

    # Count by status
    status_counts = Counter(record.status.value for record in doc_records)
    summary["status_counts"] = dict(status_counts)

    # Count by doc_type
    doc_type_counts = Counter(
        record.doc_type.value for record in doc_records if record.doc_type
    )
    summary["doc_type_counts"] = dict(doc_type_counts)

    # Collect errors and warnings
    for record in doc_records:
        if record.status == FileStatus.INVALID:
            summary["errors"].append({
                "filename": record.filename,
                "message": record.error_message
            })
        elif record.error_message:  # Has warning but not invalid
            summary["warnings"].append({
                "filename": record.filename,
                "message": record.error_message
            })

    return summary