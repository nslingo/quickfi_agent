"""
feedback_loop.py — Active Learning & User Feedback System

Handles user corrections and feedback to continuously improve classification accuracy.

Flow:
  1. User reviews classification results
  2. User corrects misclassifications or confirms uncertain ones
  3. System stores correction as new training example
  4. Future classifications improve automatically

This creates a self-improving system where accuracy increases over time.
"""

from typing import Optional
from datetime import datetime
import json
from pathlib import Path

from src.core.utils.models import DocumentRecord, DocumentType
from src.core.modules.classification.embedding_classifier import EmbeddingClassifier


class FeedbackManager:
    """
    Manages user feedback and correction storage.

    Tracks:
      - Correction history (what was wrong, what was correct)
      - User confirmation of uncertain classifications
      - Classification accuracy metrics over time
    """

    def __init__(self, feedback_log_path: str = "data/feedback_log.json"):
        """
        Initialize feedback manager.

        Args:
            feedback_log_path: Path to store feedback history
        """
        self.feedback_log_path = feedback_log_path
        self.feedback_history = []
        self.load_feedback_log()


    def load_feedback_log(self) -> None:
        """
        Load feedback history from disk.
        """
        path = Path(self.feedback_log_path)

        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            self.feedback_history = []
            self.save_feedback_log()
            return

        try:
            with open(path, 'r') as f:
                self.feedback_history = json.load(f)
        except Exception as e:
            print(f"Error loading feedback log: {e}")
            self.feedback_history = []


    def save_feedback_log(self) -> None:
        """
        Save feedback history to disk.
        """
        path = Path(self.feedback_log_path)
        path.parent.mkdir(parents=True, exist_ok=True)

        with open(path, 'w') as f:
            json.dump(self.feedback_history, f, indent=2)


    def record_correction(
        self,
        doc_record: DocumentRecord,
        correct_type: str,
        original_prediction: Optional[str] = None,
        original_confidence: Optional[float] = None
    ) -> None:
        """
        Record a user correction.

        Args:
            doc_record: The document that was corrected
            correct_type: The correct document type (user-provided)
            original_prediction: What the system originally predicted
            original_confidence: Original confidence score
        """
        feedback_entry = {
            "timestamp": datetime.now().isoformat(),
            "doc_id": doc_record.doc_id,
            "filename": doc_record.filename,
            "original_prediction": original_prediction,
            "original_confidence": original_confidence,
            "correct_type": correct_type,
            "correction_source": "user_manual",
        }

        self.feedback_history.append(feedback_entry)
        self.save_feedback_log()

        print(f"✅ Recorded correction: {original_prediction} → {correct_type}")


    def record_confirmation(
        self,
        doc_record: DocumentRecord,
        confirmed_type: str,
        confidence: float
    ) -> None:
        """
        Record a user confirmation of an uncertain classification.

        This is valuable training data - helps the system learn edge cases.

        Args:
            doc_record: The document that was confirmed
            confirmed_type: The confirmed document type
            confidence: Confidence score at time of confirmation
        """
        feedback_entry = {
            "timestamp": datetime.now().isoformat(),
            "doc_id": doc_record.doc_id,
            "filename": doc_record.filename,
            "original_prediction": confirmed_type,
            "original_confidence": confidence,
            "correct_type": confirmed_type,
            "correction_source": "user_confirmation",
        }

        self.feedback_history.append(feedback_entry)
        self.save_feedback_log()

        print(f"✅ Recorded confirmation: {confirmed_type} (confidence: {confidence:.2%})")


    def apply_correction(
        self,
        doc_record: DocumentRecord,
        correct_type: str,
        classifier: EmbeddingClassifier
    ) -> None:
        """
        Apply a user correction by:
          1. Recording it in the feedback log
          2. Adding it to the classifier's training data
          3. Updating the doc_record with correct classification

        Args:
            doc_record: Document to correct
            correct_type: Correct document type
            classifier: EmbeddingClassifier instance to update
        """
        # Record original prediction
        original_prediction = doc_record.doc_type.value if doc_record.doc_type else None
        original_confidence = doc_record.classification_confidence

        # Record correction
        self.record_correction(
            doc_record,
            correct_type,
            original_prediction,
            original_confidence
        )

        # Add to training data
        if doc_record.raw_text:
            classifier.add_training_example(
                doc_type=correct_type,
                text=doc_record.raw_text,
                source="user_correction",
                metadata={
                    "filename": doc_record.filename,
                    "original_prediction": original_prediction,
                    "original_confidence": original_confidence,
                }
            )

        # Update doc_record
        doc_record.doc_type = DocumentType(correct_type)
        doc_record.classification_confidence = 1.0  # User confirmed
        doc_record.error_message = None


    def get_accuracy_metrics(self) -> dict:
        """
        Calculate classification accuracy metrics from feedback history.

        Returns:
            Dict with accuracy stats
        """
        if not self.feedback_history:
            return {
                "total_feedback": 0,
                "corrections": 0,
                "confirmations": 0,
                "accuracy": None
            }

        total = len(self.feedback_history)
        corrections = sum(
            1 for entry in self.feedback_history
            if entry["correction_source"] == "user_manual"
        )
        confirmations = sum(
            1 for entry in self.feedback_history
            if entry["correction_source"] == "user_confirmation"
        )

        # Accuracy = confirmations / total
        # (assuming corrections mean the system was wrong)
        accuracy = confirmations / total if total > 0 else None

        return {
            "total_feedback": total,
            "corrections": corrections,
            "confirmations": confirmations,
            "accuracy": accuracy,
        }


    def suggest_documents_for_review(
        self,
        doc_records: list[DocumentRecord],
        max_suggestions: int = 5
    ) -> list[DocumentRecord]:
        """
        Identify documents that would most benefit from user review.

        Prioritizes:
          - Low confidence classifications
          - Document types with few training examples
          - Edge cases near decision boundaries

        Args:
            doc_records: List of classified documents
            max_suggestions: Maximum number of suggestions to return

        Returns:
            List of documents sorted by review priority
        """
        # Filter to documents that need review
        needs_review = [
            doc for doc in doc_records
            if doc.classification_confidence
            and doc.classification_confidence < 0.85
        ]

        # Sort by confidence (lowest first)
        needs_review.sort(key=lambda d: d.classification_confidence or 0)

        return needs_review[:max_suggestions]


# Global feedback manager instance
_feedback_manager: Optional[FeedbackManager] = None


def get_feedback_manager() -> FeedbackManager:
    """
    Get or create the global feedback manager instance.

    Returns:
        FeedbackManager instance
    """
    global _feedback_manager
    if _feedback_manager is None:
        _feedback_manager = FeedbackManager()
    return _feedback_manager
