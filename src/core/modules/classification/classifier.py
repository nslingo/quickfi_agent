"""
classifier.py — Module 2: Report Classification

Responsible for:
  - Taking a DocumentRecord with raw_text populated (from Module 1)
  - Determining which report type it is (D&B, Paynet, Middesk, etc.)
  - Computing a confidence score using weighted keyword matching
  - Using an LLM call as a fallback for ambiguous or low-confidence cases
  - Returning the updated DocumentRecord with doc_type and confidence set

Classification flow:
  1. Run keyword scoring (fast, rule-based)
  2. If top score >= CONFIDENCE_THRESHOLD → assign type, done
  3. If top score < CONFIDENCE_THRESHOLD or top two scores are close → call LLM fallback
  4. If LLM also uncertain → mark as UNKNOWN, flag for manual review
"""

from typing import List
from src.core.utils.models import DocumentRecord, DocumentType, FileStatus

# Minimum confidence score (0.0–1.0) required to assign a type without review
CONFIDENCE_THRESHOLD = 0.85

# If top two candidates are within this margin, treat as ambiguous
AMBIGUITY_MARGIN = 0.10


def classify_document(doc_record: DocumentRecord) -> DocumentRecord:
    """
    Main entry point for classification. Takes a DocumentRecord with
    raw_text populated and returns it with doc_type and
    classification_confidence filled in.

    Flow:
      1. Call compute_keyword_scores() to get per-type scores
      2. Normalize scores to 0.0–1.0 range
      3. Call pick_best_type() to determine winner and check ambiguity
      4. If confident → set doc_type and confidence, return
      5. If ambiguous → call llm_classify_fallback()
      6. If still unknown → set doc_type = UNKNOWN, flag for review

    Args:
        doc_record — DocumentRecord with raw_text populated

    Returns updated DocumentRecord with doc_type, classification_confidence,
    and classification_scores set.
    """
    # Check if raw_text is present
    if not doc_record.raw_text:
        doc_record.mark_invalid("No text content found for classification.")
        return doc_record

    # Step 1: Compute keyword scores
    raw_scores = compute_keyword_scores(doc_record.raw_text)

    # Step 2: Normalize scores
    normalized_scores = normalize_scores(raw_scores)
    doc_record.classification_scores = normalized_scores

    # Step 3: Pick best type
    best_type, best_score, is_ambiguous, candidates = pick_best_type(normalized_scores)

    # Step 4: If confident, assign and return
    if not is_ambiguous and best_score >= CONFIDENCE_THRESHOLD:
        doc_record.doc_type = DocumentType(best_type)
        doc_record.classification_confidence = best_score
        return doc_record

    # Step 5: If ambiguous, call LLM fallback
    doc_record = llm_classify_fallback(doc_record, normalized_scores, candidates)

    # Step 6: If still uncertain, mark as unknown
    if not doc_record.doc_type or doc_record.classification_confidence < CONFIDENCE_THRESHOLD:
        doc_record = flag_as_unknown(doc_record, normalized_scores)

    return doc_record


def compute_keyword_scores(text: str) -> dict:
    """
    Scores the document text against keyword lists for all report types.
    Uses weighted matching: each keyword match contributes its weight to
    that type's total score.

    Scoring logic per type:
      - For each keyword in high_weight list: if found in text, add HIGH weight
      - For each keyword in medium_weight list: if found in text, add MEDIUM weight
      - For each keyword in low_weight list: if found in text, add LOW weight

    Args:
        text — Normalized plain text of the document

    Returns a dict of { doc_type_string: raw_score_float } for all types.
    E.g. { "dnb": 12.5, "paynet": 3.0, "middesk": 1.5, ... }
    """
    from src.core.modules.classification.keywords import KEYWORD_REGISTRY, HIGH, MEDIUM, LOW

    text_lower = text.lower()
    scores = {}

    for doc_type, keyword_dict in KEYWORD_REGISTRY.items():
        score = 0.0

        # High weight keywords
        for keyword in keyword_dict.get("high_weight", []):
            if keyword.lower() in text_lower:
                score += HIGH

        # Medium weight keywords
        for keyword in keyword_dict.get("medium_weight", []):
            if keyword.lower() in text_lower:
                score += MEDIUM

        # Low weight keywords
        for keyword in keyword_dict.get("low_weight", []):
            if keyword.lower() in text_lower:
                score += LOW

        scores[doc_type] = score

    # Handle risk_inform overlap: if "business" is in the document, penalize personal
    if "risk inform business report" in text_lower:
        scores["risk_inform_personal"] = max(0, scores.get("risk_inform_personal", 0) - 10.0)
    elif "risk inform report" in text_lower and "business" not in text_lower:
        scores["risk_inform_business"] = max(0, scores.get("risk_inform_business", 0) - 5.0)

    return scores


def normalize_scores(raw_scores: dict) -> dict:
    """
    Converts raw keyword scores to a 0.0–1.0 confidence range
    by dividing each score by the maximum possible score for that type.

    The maximum possible score for a type = sum of all its keyword weights.

    Args:
        raw_scores — Dict of { doc_type_string: raw_score_float }

    Returns dict of { doc_type_string: normalized_score_float (0.0–1.0) }
    """
    from src.core.modules.classification.keywords import KEYWORD_REGISTRY, HIGH, MEDIUM, LOW

    normalized = {}

    for doc_type, raw_score in raw_scores.items():
        keyword_dict = KEYWORD_REGISTRY.get(doc_type, {})

        # Calculate max possible score for this type
        max_score = 0.0
        max_score += len(keyword_dict.get("high_weight", [])) * HIGH
        max_score += len(keyword_dict.get("medium_weight", [])) * MEDIUM
        max_score += len(keyword_dict.get("low_weight", [])) * LOW

        # Normalize
        if max_score > 0:
            normalized[doc_type] = min(1.0, raw_score / max_score)
        else:
            normalized[doc_type] = 0.0

    return normalized


def pick_best_type(normalized_scores: dict) -> tuple:
    """
    Determines the best matching document type from normalized scores.
    Also checks whether the result is ambiguous (two types scoring close together).

    Args:
        normalized_scores — Dict of { doc_type_string: float }

    Returns a tuple of:
      (best_type: str, best_score: float, is_ambiguous: bool, candidates: list)

    Where candidates = list of types within AMBIGUITY_MARGIN of the best score.
    """
    # Sort by score descending
    sorted_types = sorted(normalized_scores.items(), key=lambda x: x[1], reverse=True)

    if not sorted_types:
        return (None, 0.0, False, [])

    best_type, best_score = sorted_types[0]

    # Find all candidates within AMBIGUITY_MARGIN
    candidates = [best_type]
    for doc_type, score in sorted_types[1:]:
        if best_score - score <= AMBIGUITY_MARGIN:
            candidates.append(doc_type)

    is_ambiguous = len(candidates) > 1 or best_score < CONFIDENCE_THRESHOLD

    return (best_type, best_score, is_ambiguous, candidates)


def llm_classify_fallback(doc_record: DocumentRecord, scores: dict, candidates: list) -> DocumentRecord:
    """
    Called when keyword scoring is ambiguous or below confidence threshold.
    Sends the first page of text + top candidate types to the LLM for classification.

    Constructs a focused prompt telling the model:
      - Its role (document classifier)
      - The candidate types and their scores
      - The document text excerpt (first ~1000 chars)
      - What to return (structured JSON with type and confidence)

    Args:
        doc_record — DocumentRecord with raw_text
        scores     — Current normalized scores dict (for context)
        candidates — List of candidate types within ambiguity margin

    Returns updated DocumentRecord with doc_type and confidence set.
    """
    # For now, this is a placeholder - LLM integration will come in Module 7
    # Just pick the highest scoring candidate as a simple fallback
    if candidates:
        best_candidate = candidates[0]
        doc_record.doc_type = DocumentType(best_candidate)
        doc_record.classification_confidence = scores.get(best_candidate, 0.0)

    return doc_record


def flag_as_unknown(doc_record: DocumentRecord, scores: dict) -> DocumentRecord:
    """
    Called when both keyword scoring and LLM fallback fail to confidently
    classify the document.

    Sets:
      - doc_record.doc_type = DocumentType.UNKNOWN
      - doc_record.status = FileStatus.UNKNOWN_TYPE
      - doc_record.classification_scores = scores (for user-facing output)
      - doc_record.error_message = explanation for the user

    Args:
        doc_record — DocumentRecord to update
        scores     — All per-type confidence scores for transparency

    Returns updated DocumentRecord.
    """
    doc_record.mark_unknown_type(scores)
    return doc_record


def classify_batch(doc_records: List[DocumentRecord], use_hybrid: bool = True) -> List[DocumentRecord]:
    """
    Runs classification on a list of DocumentRecords (the full upload batch).

    Can use either:
      - Hybrid classifier (embedding + keyword + LLM) - recommended
      - Legacy keyword-only classifier

    After all records are classified, calls check_for_type_conflicts() to
    handle cases where the same report type appears more than once.

    Args:
        doc_records — List of DocumentRecords from Module 1 with raw_text set
        use_hybrid — If True, use hybrid classifier; if False, use keyword-only

    Returns updated list of DocumentRecords with doc_type set on all.
    """
    if use_hybrid:
        # Use new hybrid classifier
        from src.core.modules.classification.hybrid_classifier import classify_document_hybrid

        for record in doc_records:
            if record.is_processable():
                classify_document_hybrid(record)
    else:
        # Use legacy keyword classifier
        for record in doc_records:
            if record.is_processable():
                classify_document(record)

    # Check for conflicts
    doc_records = check_for_type_conflicts(doc_records)

    return doc_records


def check_for_type_conflicts(doc_records: List[DocumentRecord]) -> List[DocumentRecord]:
    """
    After classification, checks whether any two records share the same doc_type.
    This is a post-classification version of the duplicate check.

    Outcomes:
      - Identical doc_type, very similar text → keep one, mark other as DUPLICATE
      - Identical doc_type, different text → flag both with a warning note but keep both

    Args:
        doc_records — Fully classified list of DocumentRecords

    Returns updated list with DUPLICATE flags set where appropriate.
    """
    import hashlib

    seen_types = {}

    for record in doc_records:
        if not record.doc_type or record.doc_type == DocumentType.UNKNOWN:
            continue

        doc_type_str = record.doc_type.value

        # Create content hash
        content_hash = None
        if record.raw_text:
            content_hash = hashlib.md5(record.raw_text.encode()).hexdigest()

        if doc_type_str not in seen_types:
            seen_types[doc_type_str] = [(record, content_hash)]
        else:
            # Found duplicate type
            first_record, first_hash = seen_types[doc_type_str][0]

            if content_hash and first_hash and content_hash == first_hash:
                # Exact duplicate
                from src.core.utils.models import FileStatus
                record.status = FileStatus.DUPLICATE
                record.error_message = f"Duplicate {doc_type_str} report detected (identical content)."
            else:
                # Same type, different content
                record.error_message = f"Multiple {doc_type_str} reports uploaded with different content. Please review."
                first_record.error_message = f"Multiple {doc_type_str} reports uploaded with different content. Please review."

            seen_types[doc_type_str].append((record, content_hash))

    return doc_records