"""
hybrid_classifier.py — Hybrid Keyword + Embedding Classifier

Combines the best of both approaches:
  1. Keyword matching: Fast, explainable, works without training data
  2. Embedding similarity: Adaptive, generalizable, learns from corrections

Strategy:
  - If sufficient training data exists → use embedding classifier
  - If confidence is low or no training data → fall back to keyword matching
  - If both are uncertain → use Claude LLM for final decision
  - Always record results for continuous learning

This gives you the robustness of keyword matching while building toward
fully adaptive AI classification.
"""

from typing import Tuple, Optional
from src.core.utils.models import DocumentRecord, DocumentType
from src.core.modules.classification.embedding_classifier import EmbeddingClassifier
from src.core.modules.classification import classifier as keyword_classifier
from src.core.modules.classification.llm_client import get_client


# Confidence thresholds
EMBEDDING_CONFIDENCE_THRESHOLD = 0.75
KEYWORD_CONFIDENCE_THRESHOLD = 0.85
MIN_CONFIDENCE_FOR_AUTO = 0.70  # Below this, suggest manual review


class HybridClassifier:
    """
    Combines keyword and embedding-based classification for best results.

    Classification flow:
      1. Try embedding classifier (if training data exists)
      2. If low confidence, try keyword matching
      3. If still uncertain, use Claude LLM
      4. Flag for review if confidence remains low
    """

    def __init__(self, embedding_classifier: Optional[EmbeddingClassifier] = None):
        """
        Initialize hybrid classifier.

        Args:
            embedding_classifier: Optional EmbeddingClassifier instance
                                  (creates new one if not provided)
        """
        self.embedding_classifier = embedding_classifier or EmbeddingClassifier()
        self.llm_client = get_client()


    def classify(self, doc_record: DocumentRecord) -> DocumentRecord:
        """
        Classify a document using hybrid approach.

        Args:
            doc_record: Document with raw_text populated

        Returns:
            Updated DocumentRecord with classification results
        """
        if not doc_record.raw_text:
            doc_record.mark_invalid("No text content found for classification.")
            return doc_record

        # Step 1: Try embedding classifier
        embedding_type, embedding_conf, embedding_scores = self.embedding_classifier.classify(doc_record)

        # Step 2: Always get keyword scores for comparison
        keyword_scores = keyword_classifier.compute_keyword_scores(doc_record.raw_text)
        normalized_keyword_scores = keyword_classifier.normalize_scores(keyword_scores)
        keyword_type, keyword_conf, is_ambiguous, candidates = keyword_classifier.pick_best_type(
            normalized_keyword_scores
        )

        # Decision logic: which classifier to trust?
        final_type, final_conf, method = self._decide_classification(
            embedding_type, embedding_conf, embedding_scores,
            keyword_type, keyword_conf, normalized_keyword_scores,
            is_ambiguous, candidates, doc_record
        )

        # Update document record
        if final_type:
            doc_record.doc_type = DocumentType(final_type)
            doc_record.classification_confidence = final_conf
            doc_record.classification_scores = embedding_scores or normalized_keyword_scores
            doc_record.metadata["classification_method"] = method

            # Flag for review if confidence is low
            if final_conf < MIN_CONFIDENCE_FOR_AUTO:
                doc_record.error_message = (
                    f"Low confidence classification ({final_conf:.2%}). "
                    "Please review and confirm or correct."
                )
        else:
            # Unable to classify
            doc_record.mark_unknown_type(normalized_keyword_scores)
            doc_record.metadata["classification_method"] = "unknown"

        return doc_record


    def _decide_classification(
        self,
        embedding_type: Optional[str],
        embedding_conf: float,
        embedding_scores: dict,
        keyword_type: Optional[str],
        keyword_conf: float,
        keyword_scores: dict,
        is_ambiguous: bool,
        candidates: list,
        doc_record: DocumentRecord
    ) -> Tuple[Optional[str], float, str]:
        """
        Decide which classification result to use.

        Returns:
            Tuple of (final_type, final_confidence, method_used)
        """
        # Case 1: Embedding classifier has high confidence
        if embedding_type and embedding_conf >= EMBEDDING_CONFIDENCE_THRESHOLD:
            return (embedding_type, embedding_conf, "embedding")

        # Case 2: Keyword classifier has high confidence
        if keyword_type and keyword_conf >= KEYWORD_CONFIDENCE_THRESHOLD and not is_ambiguous:
            return (keyword_type, keyword_conf, "keyword")

        # Case 3: Use smart LLM for low confidence or ambiguous cases
        # This allows generalization beyond keywords and detection of unexpected docs
        if keyword_conf < 0.7 or is_ambiguous:
            expected_types = list(DocumentType.__members__.keys())
            llm_result = self.llm_client.classify_with_llm(
                doc_record.raw_text,
                expected_types
            )

            # Store LLM insights in metadata
            doc_record.metadata["llm_explanation"] = llm_result.get("explanation", "")
            doc_record.metadata["llm_keywords"] = llm_result.get("keywords", [])
            doc_record.metadata["is_expected_type"] = llm_result.get("is_expected", True)

            return (llm_result["doc_type"], llm_result["confidence"], "llm_smart")

        # Case 4: Both have medium confidence - pick highest
        if embedding_type and keyword_type:
            if embedding_conf >= keyword_conf:
                return (embedding_type, embedding_conf, "embedding_medium")
            else:
                return (keyword_type, keyword_conf, "keyword_medium")

        # Case 5: Only one has a prediction
        if embedding_type:
            return (embedding_type, embedding_conf, "embedding_only")
        if keyword_type:
            return (keyword_type, keyword_conf, "keyword_only")

        # Case 6: Unable to classify
        return (None, 0.0, "failed")


def classify_document_hybrid(doc_record: DocumentRecord) -> DocumentRecord:
    """
    Standalone function for hybrid classification.
    Uses global HybridClassifier instance.

    Args:
        doc_record: Document with raw_text populated

    Returns:
        Updated DocumentRecord
    """
    classifier = HybridClassifier()
    return classifier.classify(doc_record)
