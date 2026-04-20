# Module 5 — Legal Name & Address Determination

## Purpose
Combine information across all reports and the application to get the borrower's definitive legal name and headquarters address.

## Overview
This module analyzes data from multiple sources (credit application, Middesk, D&B, PayNet, Risk Inform Business) and determines the most authoritative legal name and address using a hierarchical ranking system.

## Source Authority Ranking

### Hierarchy (Highest to Lowest Trust)
1. **Middesk** (Secretary of State filing) - `HIGHEST` trust
2. **D&B / Risk Inform Business** - `HIGH` trust
3. **PayNet** - `MEDIUM` trust
4. **Credit Application** - `LOW` trust (user-entered, risk of typos)

### Decision Logic
- Final determination follows this hierarchy
- Lower sources are only used if higher ones are missing or conflicting
- Middesk is used as the tiebreaker when conflicts exist

## Key Features

### 1. Legal Name Determination
- Extracts legal names from all available sources
- Ranks by source trust level
- Uses Middesk as primary authority
- Falls back to D&B/Risk Inform if Middesk unavailable
- Flags conflicts when sources disagree

### 2. Address Determination
- Extracts addresses from all available sources
- Classifies address types (HQ, registered, mailing, physical)
- Uses same source hierarchy as legal names
- Handles multiple address types from same source
- Marks primary/headquarters address

### 3. DBA Handling
- Treats DBA (Doing Business As) as distinct from legal name
- Legal name used for contract/invoice documentation
- DBA noted as an alias
- Flags when application lists DBA where legal name expected
- Attempts to resolve true legal name using Middesk

### 4. Conflict Detection
- Detects conflicting legal names across reports
- Detects conflicting addresses across reports
- Classifies conflict severity (CRITICAL, WARNING, INFO)
- Lists all differences with their sources
- Provides conflict resolution recommendations

## Output Format

### Structured JSON
```json
{
  "legal_name": {
    "value": "DEW Landscaping & Excavating, LLC",
    "source": "middesk",
    "source_trust": "highest",
    "confidence_score": 1.0,
    "raw_value": "DEW LANDSCAPING & EXCAVATING L"
  },
  "headquarters_address": {
    "address": "37 Jacksonburg Rd, Blairstown, NJ 07825",
    "address_type": "headquarters",
    "source": "middesk",
    "source_trust": "highest",
    "confidence_score": 1.0,
    "is_primary": true,
    "raw_value": "37 Jacksonburg Road, Blairstown, NJ 07825"
  },
  "dba": null,
  "all_addresses": [
    {
      "address": "37 Jacksonburg Rd, Blairstown, NJ 07825",
      "address_type": "headquarters",
      "source": "middesk",
      "source_trust": "highest",
      "confidence_score": 1.0,
      "is_primary": true
    },
    {
      "address": "37 Jacksonburg Rd, Blairstown, NJ 07825",
      "address_type": "physical",
      "source": "dnb",
      "source_trust": "high",
      "confidence_score": 0.95,
      "is_primary": false
    }
  ],
  "conflicts_detected": [],
  "requires_manual_review": false,
  "determination_notes": [
    "Legal name determined from Middesk (highest trust)",
    "Headquarters address determined from Middesk (highest trust)",
    "High confidence - all sources agree"
  ],
  "has_conflicts": false,
  "has_critical_conflicts": false
}
```

## Implementation Status

**Status**: ⚠️ **Not Yet Implemented** - Structure and TODOs defined

### Files
- ✅ `models.py` - Data models defined
- ⚠️ `determiner.py` - Main logic (TODOs only)
- ✅ `README.md` - Documentation

### TODO List

#### Core Functions
- [ ] `_extract_all_legal_names()` - Extract legal names from all sources
- [ ] `_extract_all_addresses()` - Extract addresses from all sources
- [ ] `_determine_legal_name()` - Apply hierarchy to select definitive name
- [ ] `_determine_headquarters_address()` - Apply hierarchy to select definitive address
- [ ] `_extract_dba()` - Extract DBA if applicable
- [ ] `_detect_conflicts()` - Detect conflicts between sources
- [ ] `_requires_manual_review()` - Determine if manual review needed
- [ ] `_generate_determination_notes()` - Generate human-readable notes

#### Helper Functions
- [ ] `_normalize_legal_name()` - Normalize legal names for comparison
- [ ] `_normalize_address()` - Normalize addresses for comparison
- [ ] `_classify_address_type()` - Classify address types
- [ ] `_calculate_name_confidence()` - Calculate confidence scores for names
- [ ] `_calculate_address_confidence()` - Calculate confidence scores for addresses

#### Integration
- [ ] Integrate with pipeline.py (after Module 4)
- [ ] Add extraction logic for report parsers (Middesk, D&B, etc.)
- [ ] Create demo script (demo5.py) to test determination
- [ ] Write unit tests

## Usage Example (When Implemented)

```python
from src.core.modules.determination.determiner import determine_legal_name_and_address
from src.core.pipeline import run_pipeline

# Run full pipeline
doc_records, verification_result = run_pipeline(files)

# Get application profile from credit app record
application_profile = next(
    r.application_profile for r in doc_records
    if r.doc_type == DocumentType.CREDIT_APPLICATION
)

# Determine legal name and address
determination = determine_legal_name_and_address(
    application_profile,
    doc_records
)

# Access results
print(f"Legal Name: {determination.legal_name.value}")
print(f"Source: {determination.legal_name.source}")
print(f"Address: {determination.headquarters_address.address}")
print(f"Conflicts: {len(determination.conflicts_detected)}")

# Export to JSON
result_json = determination.to_dict()
```

## Conflict Handling Examples

### Example 1: Conflicting Legal Names
```python
# Middesk: "ABC Company, LLC"
# D&B: "ABC Company LLC"  (missing comma)
# Application: "ABC Co LLC"  (abbreviated)

# Result: Use Middesk as authority
# Conflict: WARNING severity (minor formatting difference)
```

### Example 2: Conflicting Addresses
```python
# Middesk Registered: "123 Main St, City, ST 12345"
# Middesk Mailing: "PO Box 456, City, ST 12345"
# D&B: "123 Main St, City, ST 12345"

# Result: Use Middesk Registered as HQ (highest trust + address type)
# Conflict: INFO severity (mailing vs physical expected)
# All addresses stored in all_addresses list
```

### Example 3: Critical Conflict
```python
# Middesk: "ABC Company, LLC"
# D&B: "XYZ Corporation"  (completely different entity)

# Result: Use Middesk (highest trust)
# Conflict: CRITICAL severity (major discrepancy)
# requires_manual_review: true
```

## Integration with Module 4

Module 5 builds on Module 4 (Report Verification):
- Module 4 verifies reports match the credit application
- Module 5 determines the definitive legal name/address across ALL sources
- Module 4 outputs match scores; Module 5 outputs final determination
- Both modules work together to ensure data accuracy

## Notes

### Design Decisions
- **Normalization**: Uses same normalization functions as Module 4 for consistency
- **Confidence Scores**: Based on source trust + agreement across sources
- **Conflict Resolution**: Automatic when hierarchy is clear, manual review when ambiguous
- **Address Types**: Distinguishes between HQ, registered, mailing, and physical addresses
- **DBA Handling**: Separate field to avoid confusion with legal name

### Future Enhancements
- Machine learning to improve conflict resolution
- Integration with external data sources for validation
- Historical tracking of name/address changes
- Support for international addresses
