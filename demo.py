#!/usr/bin/env python3
"""
Demo script to test the QuickFi Agent pipeline.

Tests file ingestion, validation, parsing, and classification.
"""

import os
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from src.core.pipeline import run_pipeline, summarize_pipeline_results
from src.core.modules.classification.keywords import (
    DNB_KEYWORDS, PAYNET_KEYWORDS, MIDDESK_KEYWORDS,
    EQUIFAX_KEYWORDS, RISK_INFORM_PERSONAL_KEYWORDS,
    RISK_INFORM_BUSINESS_KEYWORDS, CREDIT_APPLICATION_KEYWORDS
)


def load_test_files(test_dir: str = "test_files") -> list:
    """
    Load all PDF and HTML files from a test directory.

    Args:
        test_dir: Directory containing test files

    Returns:
        List of file objects in the format expected by the pipeline
    """
    files = []
    test_path = Path(test_dir)

    if not test_path.exists():
        print(f"⚠️  Test directory '{test_dir}' not found. Creating it...")
        test_path.mkdir(parents=True, exist_ok=True)
        print(f"✅ Created '{test_dir}'. Please add some PDF or HTML files to test.")
        return files

    # Find all PDFs and HTMLs
    for file_path in test_path.iterdir():
        if file_path.suffix.lower() in ['.pdf', '.html', '.htm']:
            with open(file_path, 'rb') as f:
                content = f.read()

            # Determine MIME type
            mime_type = 'application/pdf' if file_path.suffix.lower() == '.pdf' else 'text/html'

            files.append({
                'filename': file_path.name,
                'content': content,
                'mime_type': mime_type
            })

            print(f"📄 Loaded: {file_path.name} ({len(content)} bytes)")

    return files


def get_keywords_for_type(doc_type: str) -> dict:
    """Get keyword dictionary for a document type."""
    keyword_map = {
        'dnb': DNB_KEYWORDS,
        'paynet': PAYNET_KEYWORDS,
        'middesk': MIDDESK_KEYWORDS,
        'equifax': EQUIFAX_KEYWORDS,
        'risk_inform_personal': RISK_INFORM_PERSONAL_KEYWORDS,
        'risk_inform_business': RISK_INFORM_BUSINESS_KEYWORDS,
        'credit_application': CREDIT_APPLICATION_KEYWORDS,
    }
    return keyword_map.get(doc_type, {})


def find_matching_keywords(text: str, doc_type: str) -> list:
    """Find keywords from the document type that appear in the text."""
    if not text or not doc_type:
        return []

    keywords_dict = get_keywords_for_type(doc_type)
    text_lower = text.lower()
    matches = []

    # Check high weight keywords first
    for keyword in keywords_dict.get('high_weight', []):
        if keyword.lower() in text_lower:
            matches.append(keyword)

    # Then medium weight
    for keyword in keywords_dict.get('medium_weight', []):
        if keyword.lower() in text_lower and keyword not in matches:
            matches.append(keyword)

    # Limit to top 5-8 matches
    return matches[:8]


def print_results(doc_records, summary):
    """
    Pretty-print the pipeline results.
    """
    print("\n" + "="*80)
    print("📊 PIPELINE RESULTS")
    print("="*80)

    print(f"\n📈 Summary:")
    print(f"   Total files: {summary['total_files']}")
    print(f"   Status counts: {summary['status_counts']}")
    print(f"   Document types: {summary['doc_type_counts']}")

    if summary['errors']:
        print(f"\n❌ Errors ({len(summary['errors'])}):")
        for error in summary['errors']:
            print(f"   - {error['filename']}: {error['message']}")

    if summary['warnings']:
        print(f"\n⚠️  Warnings ({len(summary['warnings'])}):")
        for warning in summary['warnings']:
            print(f"   - {warning['filename']}: {warning['message']}")

    print(f"\n📋 Detailed Results:")
    print("-"*80)

    for record in doc_records:
        print(f"\n📄 {record.filename}")
        print(f"   ID: {record.doc_id}")
        print(f"   Type: {record.file_type}")
        print(f"   Status: {record.status.value}")

        if record.doc_type:
            print(f"   Document Type: {record.doc_type.value}")
            print(f"   Confidence: {record.classification_confidence:.2%}" if record.classification_confidence else "   Confidence: N/A")

        if record.classification_scores:
            print(f"   Top 3 scores:")
            sorted_scores = sorted(record.classification_scores.items(), key=lambda x: x[1], reverse=True)[:3]
            for doc_type, score in sorted_scores:
                print(f"      - {doc_type}: {score:.2%}")

        # Show LLM insights if available (for smart classification)
        if record.metadata.get("llm_keywords"):
            llm_keywords = record.metadata["llm_keywords"]
            print(f"   Key terms (LLM): {', '.join(llm_keywords[:8])}")

            if record.metadata.get("llm_explanation"):
                print(f"   Explanation: {record.metadata['llm_explanation']}")

            if not record.metadata.get("is_expected_type", True):
                print(f"   ⚠️  UNEXPECTED DOCUMENT TYPE - Please review!")

        # Otherwise show keyword matches
        elif record.raw_text and record.doc_type:
            matches = find_matching_keywords(record.raw_text, record.doc_type.value)
            if matches:
                print(f"   Matching keywords: {', '.join(matches)}")

        if record.application_profile is not None:
            print_extraction_results(record.application_profile)

        if record.error_message:
            print(f"   ⚠️  Message: {record.error_message}")

    print("\n" + "="*80)


def print_extraction_results(profile) -> None:
    """
    Prints extracted fields from an ApplicationProfile.
    Called for CREDIT_APPLICATION records once Module 3 is implemented.
    """
    print(f"   Extracted Credit Application Data:")

    # Business
    b = profile.business
    print(f"      Business:")
    print(f"         Legal name:    {b.legal_name.value or 'N/A'}  [{b.legal_name.validation_status}]")
    print(f"         EIN:           {b.ein.value or 'N/A'}  [{b.ein.validation_status}]")
    print(f"         Business type: {b.business_type.value or 'N/A'}")
    print(f"         Years in biz:  {b.years_in_business.value or 'N/A'}")

    # Applicant
    a = profile.applicant
    print(f"      Applicant:")
    print(f"         Name:  {a.full_name.value or 'N/A'}  [{a.full_name.validation_status}]")
    print(f"         SSN:   {'***-**-****' if a.ssn.value else 'N/A'}  [{a.ssn.validation_status}]")
    print(f"         DOB:   {a.dob.value or 'N/A'}")

    # Transaction
    t = profile.transaction
    print(f"      Transaction:")
    print(f"         Equipment:  {t.equipment_type.value or 'N/A'}")
    print(f"         Cost:       {t.equipment_cost.value or 'N/A'}")
    print(f"         Financing:  {t.financing_amount.value or 'N/A'}")

    # Guarantors
    if profile.guarantor_present:
        print(f"      Guarantors ({len(profile.guarantors)}):")
        for g in profile.guarantors:
            marker = " (also applicant)" if profile.applicant_is_guarantor else ""
            print(f"         - {g.full_name.value or 'N/A'}{marker}")
    else:
        print(f"      Guarantors: none")

    # Critical errors and warnings
    if profile.has_critical_errors:
        print(f"      Critical errors:")
        for err in profile.critical_errors:
            print(f"         - {err}")
    if profile.warnings:
        print(f"      Warnings:")
        for w in profile.warnings:
            print(f"         - {w}")


def main():
    """
    Main demo function.
    """
    print("🚀 QuickFi Agent Pipeline Demo")
    print("="*80)
    print("\n💡 Classification System:")
    print("   - Keyword matching for known document types (fast, explainable)")
    print("   - LLM fallback for ambiguous/unexpected documents (smart, generalizable)")
    print("   - Can detect receipts, invoices, or other unexpected uploads")
    print("   - Set ANTHROPIC_API_KEY for intelligent classification\n")

    # Load test files
    test_files = load_test_files("test_files")

    if not test_files:
        print("\n⚠️  No test files found. Add some PDFs or HTML files to 'test_files/' directory.")
        print("\nExpected file types:")
        print("  - D&B reports")
        print("  - PayNet reports")
        print("  - Middesk reports")
        print("  - Equifax reports")
        print("  - Risk Inform reports (Business or Personal)")
        print("  - Credit applications")
        return

    print(f"\n✅ Found {len(test_files)} test file(s)\n")

    # Run the pipeline
    print("🔄 Running pipeline...")
    try:
        doc_records = run_pipeline(test_files)
        summary = summarize_pipeline_results(doc_records)

        # Print results
        print_results(doc_records, summary)

        print("\n✅ Demo complete!")

    except Exception as e:
        print(f"\n❌ Pipeline error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
