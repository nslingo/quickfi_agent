"""
embedding_classifier.py — AI-Powered Adaptive Classification

Replaces hardcoded keyword matching with embedding-based similarity search.
This allows the system to:
  - Generalize to new report formats without code changes
  - Learn from user corrections via active learning
  - Handle variations in document structure automatically

Architecture:
  1. Generate embeddings for document text using Claude/OpenAI
  2. Compare against stored reference embeddings for each report type
  3. Use cosine similarity to find best match
  4. Fall back to keyword matching if confidence is low
  5. Store user corrections as new training examples

Training data is stored in a simple JSON file for MVP, can be upgraded to
a vector database (Pinecone, Weaviate, etc.) for production.
"""

from typing import List, Tuple, Optional
import json
import os
from pathlib import Path
from dataclasses import dataclass, asdict
from datetime import datetime

from src.core.utils.models import DocumentRecord, DocumentType


# Configuration
TRAINING_DATA_PATH = "data/training_embeddings.json"
CONFIDENCE_THRESHOLD = 0.75  # Lower than keyword matching since embeddings are more robust
MIN_EXAMPLES_PER_TYPE = 3    # Minimum examples before trusting embedding classification


@dataclass
class TrainingExample:
    """
    A single labeled training example for embedding-based classification.

    Fields:
        doc_type: The correct document type label
        text_excerpt: First ~2000 chars of document (for embedding)
        embedding: Vector representation of the text
        source: How this example was created (e.g., "user_correction", "seed_data")
        timestamp: When this example was added
        metadata: Additional info (filename, confidence at time of correction, etc.)
    """
    doc_type: str
    text_excerpt: str
    embedding: List[float]
    source: str
    timestamp: str
    metadata: dict


class EmbeddingClassifier:
    """
    Adaptive classifier using embedding similarity.

    Maintains a library of labeled examples and classifies new documents
    by finding the closest match in embedding space.
    """

    def __init__(self, training_data_path: str = TRAINING_DATA_PATH):
        """
        Initialize the classifier and load existing training data.

        Args:
            training_data_path: Path to JSON file storing training examples
        """
        self.training_data_path = training_data_path
        self.examples: List[TrainingExample] = []
        self.load_training_data()


    def load_training_data(self) -> None:
        """
        Load training examples from disk.
        Creates empty training file if it doesn't exist.
        """
        path = Path(self.training_data_path)

        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            self.examples = []
            self.save_training_data()
            return

        try:
            with open(path, 'r') as f:
                data = json.load(f)

            self.examples = [
                TrainingExample(**example) for example in data
            ]

        except Exception as e:
            print(f"Error loading training data: {e}")
            self.examples = []


    def save_training_data(self) -> None:
        """
        Save current training examples to disk.
        """
        path = Path(self.training_data_path)
        path.parent.mkdir(parents=True, exist_ok=True)

        with open(path, 'w') as f:
            json.dump(
                [asdict(example) for example in self.examples],
                f,
                indent=2
            )


    def generate_embedding(self, text: str) -> List[float]:
        """
        Generate embedding vector for a text string.

        Uses Claude/OpenAI API via llm_client module.

        Args:
            text: Document text to embed

        Returns:
            Embedding vector (list of floats)
        """
        from src.core.modules.classification.llm_client import get_client

        client = get_client()
        return client.generate_embedding(text)


    def cosine_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        """
        Calculate cosine similarity between two vectors.

        Args:
            vec1: First vector
            vec2: Second vector

        Returns:
            Similarity score between -1 and 1 (1 = identical direction)
        """
        import math

        if len(vec1) != len(vec2):
            raise ValueError("Vectors must have same dimension")

        dot_product = sum(a * b for a, b in zip(vec1, vec2))
        magnitude1 = math.sqrt(sum(a * a for a in vec1))
        magnitude2 = math.sqrt(sum(b * b for b in vec2))

        if magnitude1 == 0 or magnitude2 == 0:
            return 0.0

        return dot_product / (magnitude1 * magnitude2)


    def classify(self, doc_record: DocumentRecord) -> Tuple[Optional[str], float, dict]:
        """
        Classify a document using embedding similarity.

        Args:
            doc_record: Document to classify (must have raw_text populated)

        Returns:
            Tuple of (predicted_doc_type, confidence_score, all_scores_dict)
            Returns (None, 0.0, {}) if not enough training data
        """
        if not doc_record.raw_text:
            return (None, 0.0, {})

        # Check if we have enough training data
        examples_by_type = {}
        for example in self.examples:
            if example.doc_type not in examples_by_type:
                examples_by_type[example.doc_type] = []
            examples_by_type[example.doc_type].append(example)

        # Need at least MIN_EXAMPLES_PER_TYPE for each type
        if not examples_by_type or any(
            len(examples) < MIN_EXAMPLES_PER_TYPE
            for examples in examples_by_type.values()
        ):
            return (None, 0.0, {})

        # Generate embedding for input document
        text_excerpt = doc_record.raw_text[:2000]  # First 2000 chars
        doc_embedding = self.generate_embedding(text_excerpt)

        # Calculate similarity to all training examples
        similarities = []
        for example in self.examples:
            similarity = self.cosine_similarity(doc_embedding, example.embedding)
            similarities.append((example.doc_type, similarity))

        # Aggregate scores by document type (average of top-k matches)
        k = 5  # Use top 5 matches per type
        scores_by_type = {}

        for doc_type in examples_by_type.keys():
            type_similarities = [sim for dt, sim in similarities if dt == doc_type]
            type_similarities.sort(reverse=True)

            # Average of top-k
            top_k = type_similarities[:k]
            scores_by_type[doc_type] = sum(top_k) / len(top_k) if top_k else 0.0

        # Find best match
        if not scores_by_type:
            return (None, 0.0, {})

        best_type = max(scores_by_type.keys(), key=lambda k: scores_by_type[k])
        best_score = scores_by_type[best_type]

        # Normalize scores to 0-1 range (cosine similarity is already -1 to 1, shift to 0-1)
        normalized_scores = {
            doc_type: (score + 1) / 2  # Map [-1, 1] to [0, 1]
            for doc_type, score in scores_by_type.items()
        }

        best_confidence = normalized_scores[best_type]

        return (best_type, best_confidence, normalized_scores)


    def add_training_example(
        self,
        doc_type: str,
        text: str,
        source: str = "user_correction",
        metadata: dict = None
    ) -> None:
        """
        Add a new training example to improve future classifications.

        This is called when:
          - User corrects a misclassification
          - User confirms an uncertain classification
          - Seed data is loaded initially

        Args:
            doc_type: Correct document type label
            text: Document text
            source: How this example was created
            metadata: Additional context
        """
        text_excerpt = text[:2000]
        embedding = self.generate_embedding(text_excerpt)

        example = TrainingExample(
            doc_type=doc_type,
            text_excerpt=text_excerpt,
            embedding=embedding,
            source=source,
            timestamp=datetime.now().isoformat(),
            metadata=metadata or {}
        )

        self.examples.append(example)
        self.save_training_data()

        print(f"Added training example for {doc_type} (source: {source})")


    def get_stats(self) -> dict:
        """
        Return statistics about the training data.

        Returns:
            Dict with counts per document type and total examples
        """
        stats = {"total": len(self.examples), "by_type": {}}

        for example in self.examples:
            if example.doc_type not in stats["by_type"]:
                stats["by_type"][example.doc_type] = 0
            stats["by_type"][example.doc_type] += 1

        return stats


def seed_training_data(classifier: EmbeddingClassifier, seed_files: dict) -> None:
    """
    Initialize training data with seed examples.

    Args:
        classifier: EmbeddingClassifier instance
        seed_files: Dict of {doc_type: [file_paths]} with labeled examples

    Example:
        seed_files = {
            "dnb": ["examples/dnb_report_1.pdf", "examples/dnb_report_2.pdf"],
            "paynet": ["examples/paynet_1.pdf"],
            ...
        }
    """
    from src.core.modules.ingestion.parser import extract_text_from_pdf

    for doc_type, file_paths in seed_files.items():
        for file_path in file_paths:
            try:
                text = extract_text_from_pdf(file_path)
                classifier.add_training_example(
                    doc_type=doc_type,
                    text=text,
                    source="seed_data",
                    metadata={"filename": os.path.basename(file_path)}
                )
            except Exception as e:
                print(f"Failed to seed {file_path}: {e}")
