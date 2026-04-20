#!/usr/bin/env python3
"""
Demo script to test Module 3 credit application extraction.

Extracts structured data from a credit application PDF and displays results.
"""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from src.core.modules.extraction.extractor import extract_credit_application
from src.core.modules.ingestion.parser import extract_text_from_pdf


def print_section_header(title: str):
    """Print a formatted section header."""
    print("\n" + "="*80)
    print(f"  {title}")
    print("="*80)


def print_field(label: str, field_extraction, indent: int = 3):
    """Print a field with its value and validation status."""
    spaces = " " * indent
    value = field_extraction.value or "N/A"
    status = field_extraction.validation_status

    # Add validation indicator
    if status == "valid":
        indicator = "✓"
    elif status == "suspicious":
        indicator = "⚠️"
    elif status == "invalid":
        indicator = "❌"
    else:
        indicator = "○"

    print(f"{spaces}{indicator} {label:20s} {value}")

    # Show validation message if present
    if field_extraction.validation_message:
        print(f"{spaces}  → {field_extraction.validation_message}")

    # Show suggested correction if present
    if field_extraction.suggested_correction:
        print(f"{spaces}  → Suggested: {field_extraction.suggested_correction}")


def print_extraction_results(profile):
    """Print detailed extraction results from an ApplicationProfile."""

    print_section_header("📄 CREDIT APPLICATION EXTRACTION RESULTS")

    # Document metadata
    print(f"\n📋 Document Info:")
    print(f"   Doc ID:       {profile.doc_id}")
    print(f"   Filename:     {profile.filename}")
    print(f"   Extracted:    {profile.extraction_timestamp}")
    print(f"   Status:       {'❌ HAS CRITICAL ERRORS' if profile.has_critical_errors else '✅ Valid'}")

    # Business Information
    print_section_header("🏢 BUSINESS INFORMATION")
    b = profile.business
    print_field("Legal Name:", b.legal_name)
    print_field("DBA:", b.dba)
    print_field("EIN:", b.ein)
    print_field("Business Type:", b.business_type)
    print_field("Years in Business:", b.years_in_business)
    print_field("Employee Count:", b.employee_count)
    print_field("State of Incorporation:", b.state_of_incorporation)
    print_field("Address:", b.address)
    print_field("Phone:", b.phone)
    print_field("Email:", b.email)

    # Applicant Information
    print_section_header("👤 APPLICANT INFORMATION")
    a = profile.applicant
    print_field("Full Name:", a.full_name)

    # Redact SSN for display
    if a.ssn.value:
        redacted_ssn = type(a.ssn)(value="***-**-****", validation_status=a.ssn.validation_status)
        print_field("SSN:", redacted_ssn)
    else:
        print_field("SSN:", a.ssn)

    print_field("Date of Birth:", a.dob)
    print_field("Title/Position:", a.title)
    print_field("Address:", a.address)
    print_field("Phone:", a.phone)
    print_field("Email:", a.email)

    # Transaction Information
    print_section_header("💰 TRANSACTION INFORMATION")
    t = profile.transaction
    print_field("Equipment Type:", t.equipment_type)
    print_field("Equipment Cost:", t.equipment_cost)
    print_field("Down Payment:", t.down_payment)
    print_field("Financing Amount:", t.financing_amount)
    print_field("Vendor Name:", t.vendor_name)

    # Guarantors
    print_section_header("👥 GUARANTOR INFORMATION")
    print(f"   Guarantor Present: {'Yes' if profile.guarantor_present else 'No'}")
    print(f"   Applicant is Guarantor: {'Yes' if profile.applicant_is_guarantor else 'No'}")

    if profile.guarantors:
        for i, g in enumerate(profile.guarantors, 1):
            print(f"\n   Guarantor #{i}:")
            print_field("Name:", g.full_name, indent=6)
            if g.ssn.value:
                redacted_ssn = type(g.ssn)(value="***-**-****", validation_status=g.ssn.validation_status)
                print_field("SSN:", redacted_ssn, indent=6)
            else:
                print_field("SSN:", g.ssn, indent=6)
            print_field("DOB:", g.dob, indent=6)
            print_field("Ownership %:", g.ownership_percent, indent=6)
            print_field("Address:", g.address, indent=6)
            print_field("Phone:", g.phone, indent=6)
            print_field("Email:", g.email, indent=6)
    else:
        print("   (No guarantors listed)")

    # Dealer Information
    print_section_header("🏪 DEALER INFORMATION")
    d = profile.dealer
    print_field("Name:", d.name)
    print_field("Contact Name:", d.contact_name)
    print_field("Phone:", d.phone)
    print_field("Email:", d.email)
    print_field("Address:", d.address)

    # Signature
    print_section_header("✍️  SIGNATURE INFORMATION")
    s = profile.signature
    print_field("Signer Name:", s.signer_name)
    print_field("Signature Date:", s.signature_date)
    print_field("IP Address:", s.ip_address)
    print_field("Verification Status:", s.verification_status)

    # Critical Errors
    if profile.has_critical_errors:
        print_section_header("❌ CRITICAL ERRORS")
        for i, error in enumerate(profile.critical_errors, 1):
            print(f"   {i}. {error}")

    # Warnings
    if profile.warnings:
        print_section_header("⚠️  WARNINGS")
        for i, warning in enumerate(profile.warnings, 1):
            print(f"   {i}. {warning}")

    # Summary
    print_section_header("📊 EXTRACTION SUMMARY")
    print(f"   Status:           {'❌ Invalid' if profile.has_critical_errors else '✅ Valid'}")
    print(f"   Critical Errors:  {len(profile.critical_errors)}")
    print(f"   Warnings:         {len(profile.warnings)}")
    print(f"   Guarantors:       {len(profile.guarantors)}")

    # Export to JSON file
    import json
    output_file = "application_profile.json"
    profile_dict = profile.to_dict()
    with open(output_file, 'w') as f:
        json.dump(profile_dict, f, indent=2)
    print(f"\n📄 Application profile exported to: {output_file}")

    print("\n" + "="*80 + "\n")


def main():
    """Main demo function."""
    print("\n🚀 Credit Application Extraction Demo")
    print("="*80)

    # Path to credit application
    pdf_path = "test_files/LeadCreditApplicationPdf_Redacted.pdf"

    if not Path(pdf_path).exists():
        print(f"\n❌ Error: Credit application not found at: {pdf_path}")
        print("\nPlease ensure the credit application PDF is in the test_files directory.")
        return

    print(f"\n📄 Processing: {pdf_path}")

    try:
        # Parse the PDF to extract text
        print("   → Extracting text from PDF...")
        raw_text = extract_text_from_pdf(pdf_path)
        print(f"   → Extracted {len(raw_text)} characters of text")

        # Extract structured data
        print("   → Running extraction pipeline...")
        profile = extract_credit_application(
            doc_id="demo-001",
            filename=Path(pdf_path).name,
            raw_text=raw_text,
            pdf_path=pdf_path
        )

        # Display results
        print_extraction_results(profile)

        print("✅ Demo complete!")

    except Exception as e:
        print(f"\n❌ Error during extraction: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
