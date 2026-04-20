#!/usr/bin/env python3
"""
Demo script to test the full pipeline with Module 4 verification.

Loads actual PDFs from test_files and runs complete verification.
"""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from src.core.pipeline import run_pipeline, summarize_pipeline_results
import json


def load_test_files(test_dir: str = "test_files") -> list:
    """
    Load all PDF files from test directory.

    Args:
        test_dir: Directory containing test files

    Returns:
        List of file objects in the format expected by the pipeline
    """
    files = []
    test_path = Path(test_dir)

    if not test_path.exists():
        print(f"⚠️  Test directory '{test_dir}' not found.")
        return files

    # Find all PDFs
    for file_path in sorted(test_path.glob("*.pdf")):
        # Skip random.pdf
        if file_path.name == "random.pdf":
            continue

        with open(file_path, 'rb') as f:
            content = f.read()

        files.append({
            'filename': file_path.name,
            'content': content,
            'mime_type': 'application/pdf'
        })

        print(f"📄 Loaded: {file_path.name} ({len(content)} bytes)")

    return files


def print_section_header(title: str):
    """Print a formatted section header."""
    print("\n" + "="*80)
    print(f"  {title}")
    print("="*80)


def print_verification_summary(verification_result):
    """Print verification results summary."""
    if not verification_result:
        print("\n⚠️  No verification result (credit application may be missing or invalid)")
        return

    print_section_header("🔍 MODULE 4: REPORT VERIFICATION RESULTS")

    result = verification_result

    # Overall Status
    if result.verification_passed:
        print(f"\n   ✅ VERIFICATION PASSED")
    else:
        print(f"\n   ❌ VERIFICATION FAILED")

    print(f"\n   Business: {result.business_name}")
    print(f"   EIN: {result.business_ein}")
    print(f"   Guarantor Present: {'Yes' if result.guarantor_present else 'No'}")
    print(f"   All Required Reports: {'✅ Yes' if result.has_all_required else '❌ No'}")

    # Summary message
    print(f"\n   📋 {result.summary}")

    # Verified Reports
    if result.verified_reports:
        print(f"\n   ✅ Verified Reports ({len(result.verified_reports)}):")
        for report in result.verified_reports:
            status_icon = "✅" if report.status.value == "matched" else "⚠️"
            confidence = ""
            if report.entity_match:
                confidence = f" [{report.entity_match.overall_confidence.value.upper()}]"
            print(f"      {status_icon} {report.doc_type.upper()}{confidence}")

    # Missing Reports
    if result.missing_reports:
        print(f"\n   ❌ Missing Required Reports ({len(result.missing_reports)}):")
        for report_type in result.missing_reports:
            print(f"      • {report_type.upper()}")

    # Unrequested Reports
    if result.unrequested_reports:
        print(f"\n   ⚠️  Unrequested Reports ({len(result.unrequested_reports)}):")
        for report in result.unrequested_reports:
            print(f"      • {report.doc_type.upper()}")

    # Mismatched Reports
    if result.mismatched_reports:
        print(f"\n   ❌ Mismatched Reports ({len(result.mismatched_reports)}):")
        for report in result.mismatched_reports:
            print(f"      • {report.doc_type.upper()}")
            for issue in report.issues:
                print(f"        → {issue}")


def print_detailed_verification(verification_result):
    """Print detailed verification results."""
    if not verification_result:
        return

    print_section_header("📊 DETAILED VERIFICATION RESULTS")

    for report in verification_result.verified_reports:
        print(f"\n   📄 {report.doc_type.upper()}")
        print(f"      Doc ID: {report.doc_id}")
        print(f"      Status: {report.status.value}")
        print(f"      Required: {'Yes' if report.is_required else 'No'}")

        if report.entity_match:
            em = report.entity_match
            print(f"      Match Details:")
            print(f"         Entity Type: {em.entity_type}")
            print(f"         Expected Name: {em.entity_name or 'N/A'}")
            print(f"         Report Name: {em.report_name or 'N/A'}")
            print(f"         Name Match: {em.name_match_score:.0%}")
            if em.ein_match is not None:
                print(f"         EIN Match: {'✅ Yes' if em.ein_match else '❌ No'}")
            print(f"         Expected Address: {em.entity_address or 'N/A'}")
            print(f"         Report Address: {em.report_address or 'N/A'}")
            print(f"         Address Match: {em.address_match_score:.0%}")
            print(f"         Confidence: {em.overall_confidence.value.upper()}")

            if em.match_notes:
                print(f"         Notes:")
                for note in em.match_notes:
                    print(f"            • {note}")


def main():
    """Main demo function."""
    print("\n🚀 Full Pipeline Demo with Report Verification")
    print("="*80)
    print("\nThis demo runs the complete pipeline including Module 4 verification:")
    print("   1. Upload & Validation")
    print("   2. Text Extraction")
    print("   3. Document Classification")
    print("   4. Credit Application Extraction")
    print("   5. ⭐ Report Verification (Module 4)")
    print("   6. Duplicate Detection")

    # Load test files
    print_section_header("📂 LOADING TEST FILES")
    test_files = load_test_files("test_files")

    if not test_files:
        print("\n⚠️  No test files found.")
        return

    print(f"\n✅ Loaded {len(test_files)} file(s)")

    # Run the pipeline
    print_section_header("🔄 RUNNING PIPELINE")
    try:
        doc_records, verification_result = run_pipeline(test_files)
        summary = summarize_pipeline_results(doc_records)

        # Print basic summary
        print(f"\n   Total files processed: {summary['total_files']}")
        print(f"   Status counts: {summary['status_counts']}")
        print(f"   Document types: {summary['doc_type_counts']}")

        # Print verification summary
        print_verification_summary(verification_result)

        # Print detailed verification
        print_detailed_verification(verification_result)

        # Export verification to JSON file
        if verification_result:
            output_file = "verification_result.json"
            verification_json = verification_result.to_dict()
            with open(output_file, 'w') as f:
                json.dump(verification_json, f, indent=2)
            print(f"\n📄 Verification results exported to: {output_file}")

        print("\n" + "="*80)
        print("\n✅ Demo complete!")

        # Key insights
        print("\n🔑 Key Insights:")
        if verification_result:
            if verification_result.verification_passed:
                print("   ✅ All required reports verified successfully")
            else:
                print("   ⚠️  Verification identified issues that need attention:")
                if verification_result.missing_reports:
                    print(f"      • {len(verification_result.missing_reports)} required report(s) missing")
                if verification_result.mismatched_reports:
                    print(f"      • {len(verification_result.mismatched_reports)} report(s) failed to match")
                if verification_result.unrequested_reports:
                    print(f"      • {len(verification_result.unrequested_reports)} unrequested report(s)")
        else:
            print("   ⚠️  No credit application found - cannot verify reports")

    except Exception as e:
        print(f"\n❌ Pipeline error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
