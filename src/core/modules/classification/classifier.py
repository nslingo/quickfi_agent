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
from src.utils.models import DocumentRecord, DocumentType, FileStatus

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

    TODO:
      - Wire together the functions below in order
      - Store all per-type scores in doc_record.classification_scores for debugging
      - Set doc_record.status = INVALID if raw_text is missing
    """
    pass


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

    TODO:
      - Import KEYWORD_REGISTRY from keywords.py
      - Lowercase both text and keywords before matching
      - Use simple `keyword in text` check (can upgrade to regex later)
      - Be careful with risk_inform_business vs risk_inform_personal overlap:
        if "risk inform business report" is found, heavily penalize personal score
    """
    pass


def normalize_scores(raw_scores: dict) -> dict:
    """
    Converts raw keyword scores to a 0.0–1.0 confidence range
    by dividing each score by the maximum possible score for that type.

    The maximum possible score for a type = sum of all its keyword weights.

    Args:
        raw_scores — Dict of { doc_type_string: raw_score_float }

    Returns dict of { doc_type_string: normalized_score_float (0.0–1.0) }

    TODO:
      - For each type, compute max_possible_score from its keyword weights
      - Divide raw_score / max_possible_score, cap at 1.0
      - Handle division-by-zero edge case
    """
    pass


def pick_best_type(normalized_scores: dict) -> tuple:
    """
    Determines the best matching document type from normalized scores.
    Also checks whether the result is ambiguous (two types scoring close together).

    Args:
        normalized_scores — Dict of { doc_type_string: float }

    Returns a tuple of:
      (best_type: str, best_score: float, is_ambiguous: bool, candidates: list)

    Where candidates = list of types within AMBIGUITY_MARGIN of the best score.

    TODO:
      - Sort scores descending
      - Check if top score >= CONFIDENCE_THRESHOLD
      - Check if second score is within AMBIGUITY_MARGIN of top score
      - Return accordingly
    """
    pass


def llm_classify_fallback(doc_record: DocumentRecord, scores: dict) -> DocumentRecord:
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

    Returns updated DocumentRecord with doc_type and confidence set.

    TODO:
      - Only send first page / first ~1000 characters of text
      - Include candidate types and their scores in the prompt
      - Use Module 7 API integration (llm_client.py) for the actual call
      - Parse structured JSON response for type + confidence
      - If LLM returns confidence < CONFIDENCE_THRESHOLD → mark UNKNOWN
    """
    pass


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

    TODO:
      - Set all fields as described above
      - The scores dict will be surfaced to the user in Module 9 output
        so they can manually identify the document
    """
    pass


def classify_batch(doc_records: List[DocumentRecord]) -> List[DocumentRecord]:
    """
    Runs classification on a list of DocumentRecords (the full upload batch).
    Calls classify_document() on each record.

    After all records are classified, calls check_for_type_conflicts() to
    handle cases where the same report type appears more than once.

    Args:
        doc_records — List of DocumentRecords from Module 1 with raw_text set

    Returns updated list of DocumentRecords with doc_type set on all.

    TODO:
      - Iterate and call classify_document() on each
      - Call check_for_type_conflicts() on the full list after
    """
    pass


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

    TODO:
      - Group records by doc_type
      - For groups with more than one record, compare text similarity
        (simple hash or length comparison is fine for MVP)
      - Update status and error_message accordingly
    """
    pass