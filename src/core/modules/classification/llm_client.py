"""
llm_client.py — Module 7: LLM API Integration

Handles all interactions with Claude API:
  - Text embedding generation
  - Classification fallback for ambiguous cases
  - Structured output parsing

Uses Anthropic's Python SDK for Claude API access.
"""

import os
from typing import List, Optional, Dict
import json
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


class ClaudeClient:
    """
    Client for interacting with Claude API.

    Handles:
      - API key management
      - Embedding generation (via prompt-based approach)
      - Structured classification requests
      - Error handling and retries
    """

    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize Claude client.

        Args:
            api_key: Anthropic API key (reads from ANTHROPIC_API_KEY env var if not provided)
        """
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY")

        if not self.api_key:
            self.enabled = False
        else:
            self.enabled = True
            self._init_client()


    def _init_client(self):
        """
        Initialize the Anthropic client SDK.
        """
        try:
            import anthropic
            self.client = anthropic.Anthropic(api_key=self.api_key)
        except ImportError:
            self.enabled = False
        except Exception as e:
            self.enabled = False


    def generate_embedding(self, text: str, model: str = "claude-3-5-sonnet-20241022") -> List[float]:
        """
        Generate embedding for text using Claude.

        Note: Claude doesn't have a native embeddings endpoint like OpenAI.
        We use a prompt-based approach to generate a semantic representation,
        or fall back to OpenAI's embedding API if available.

        Args:
            text: Text to embed
            model: Claude model to use

        Returns:
            Embedding vector (list of floats)
        """
        if not self.enabled:
            return self._fallback_embedding(text)

        # For now, use OpenAI embeddings as Claude doesn't have native embeddings API
        # In production, you'd either:
        #   1. Use OpenAI embeddings API (recommended for now)
        #   2. Use a different embedding model (sentence-transformers, Cohere, etc.)
        #   3. Wait for Claude native embeddings support

        return self._use_openai_embeddings(text)


    def _use_openai_embeddings(self, text: str) -> List[float]:
        """
        Use OpenAI's embeddings API as Claude doesn't have native embeddings.

        Args:
            text: Text to embed

        Returns:
            Embedding vector
        """
        try:
            import openai

            openai_key = os.getenv("OPENAI_API_KEY")
            if not openai_key:
                print("⚠️  No OpenAI API key found. Using fallback embeddings.")
                return self._fallback_embedding(text)

            client = openai.OpenAI(api_key=openai_key)

            response = client.embeddings.create(
                model="text-embedding-3-small",
                input=text[:8000]  # Truncate to fit token limits
            )

            return response.data[0].embedding

        except ImportError:
            print("⚠️  openai package not installed. Install with: pip install openai")
            return self._fallback_embedding(text)
        except Exception as e:
            print(f"❌ OpenAI embedding error: {e}")
            return self._fallback_embedding(text)


    def _fallback_embedding(self, text: str) -> List[float]:
        """
        Fallback to local embedding generation using sentence-transformers.

        Args:
            text: Text to embed

        Returns:
            Embedding vector
        """
        try:
            from sentence_transformers import SentenceTransformer

            # Load a lightweight model (downloads on first use)
            model = SentenceTransformer('all-MiniLM-L6-v2')
            embedding = model.encode(text[:512], convert_to_numpy=True)

            return embedding.tolist()

        except ImportError:
            print("⚠️  sentence-transformers not installed. Install with: pip install sentence-transformers")
            # Final fallback: hash-based dummy embeddings
            return self._dummy_embedding(text)
        except Exception as e:
            print(f"❌ Sentence transformer error: {e}")
            return self._dummy_embedding(text)


    def _dummy_embedding(self, text: str) -> List[float]:
        """
        Generate deterministic dummy embeddings based on text hash.
        Only used when no API keys are available and sentence-transformers fails.

        Args:
            text: Text to embed

        Returns:
            Dummy embedding vector
        """
        import hashlib
        import random

        seed = int(hashlib.md5(text.encode()).hexdigest(), 16) % (2**32)
        random.seed(seed)

        return [random.random() for _ in range(384)]  # MiniLM size


    def classify_with_context(
        self,
        text: str,
        candidates: List[str],
        scores: Dict[str, float],
        model: str = "claude-3-5-sonnet-20241022"
    ) -> tuple[str, float]:
        """
        Use Claude to classify a document when keyword/embedding scores are ambiguous.

        Args:
            text: Document text (will be truncated to first ~2000 chars)
            candidates: List of candidate document types
            scores: Current confidence scores for each candidate
            model: Claude model to use

        Returns:
            Tuple of (predicted_type, confidence_score)
        """
        if not self.enabled:
            # Fallback: just pick highest scoring candidate
            best = max(candidates, key=lambda c: scores.get(c, 0))
            return (best, scores.get(best, 0.5))

        try:
            # Construct focused prompt
            prompt = self._build_classification_prompt(text[:2000], candidates, scores)

            message = self.client.messages.create(
                model=model,
                max_tokens=1024,
                messages=[
                    {
                        "role": "user",
                        "content": prompt
                    }
                ]
            )

            # Parse response
            response_text = message.content[0].text
            result = json.loads(response_text)

            return (result["doc_type"], result["confidence"])

        except Exception as e:
            print(f"❌ Claude classification error: {e}")
            # Fallback to highest scoring candidate
            best = max(candidates, key=lambda c: scores.get(c, 0))
            return (best, scores.get(best, 0.5))


    def classify_with_llm(
        self,
        text: str,
        expected_types: List[str],
        model: str = "claude-3-5-sonnet-latest"
    ) -> Dict:
        """
        Use Claude to intelligently classify a document, with ability to:
        - Generalize beyond keyword matching
        - Identify unexpected document types
        - Provide explanations and matching keywords

        Args:
            text: Document text (first ~3000 chars)
            expected_types: List of expected document types
            model: Claude model to use

        Returns:
            Dict with: doc_type, confidence, is_expected, explanation, keywords
        """
        if not self.enabled:
            return {
                "doc_type": "unknown",
                "confidence": 0.0,
                "is_expected": False,
                "explanation": "LLM classification not available (no API key)",
                "keywords": []
            }

        try:
            prompt = self._build_smart_classification_prompt(text[:3000], expected_types)

            message = self.client.messages.create(
                model=model,
                max_tokens=1024,
                messages=[{"role": "user", "content": prompt}]
            )

            response_text = message.content[0].text
            result = json.loads(response_text)

            return result

        except Exception as e:
            return {
                "doc_type": "unknown",
                "confidence": 0.0,
                "is_expected": False,
                "explanation": f"LLM classification error: {e}",
                "keywords": []
            }


    def _build_smart_classification_prompt(
        self,
        text: str,
        expected_types: List[str]
    ) -> str:
        """
        Build an intelligent classification prompt that can handle unexpected documents.
        """
        types_str = ", ".join(expected_types)

        return f"""You are an intelligent document classifier for financial underwriting documents.

Your task:
1. Analyze the document excerpt below
2. Determine if it matches one of the EXPECTED document types
3. If it doesn't match any expected type, identify what type of document it actually is
4. Extract key terms/phrases that led to your classification

EXPECTED document types: {types_str}

Document excerpt:
---
{text}
---

Respond with JSON:
{{
  "doc_type": "one of the expected types OR describe what it actually is (e.g., 'receipt', 'invoice', 'bank_statement')",
  "confidence": 0.0-1.0,
  "is_expected": true if it matches an expected type, false otherwise,
  "explanation": "brief explanation of why you classified it this way",
  "keywords": ["key", "terms", "found", "in", "document"]
}}

Be intelligent:
- Generalize beyond exact keyword matches
- Consider document structure, format, and context
- If someone uploaded a receipt, invoice, or other unexpected document, identify it
- Only use expected types if you're reasonably confident (>0.6)"""


    def _build_classification_prompt(
        self,
        text: str,
        candidates: List[str],
        scores: Dict[str, float]
    ) -> str:
        """
        Build a structured prompt for document classification.

        Args:
            text: Document text excerpt
            candidates: List of possible document types
            scores: Current confidence scores

        Returns:
            Formatted prompt string
        """
        candidates_str = "\n".join([
            f"  - {candidate}: {scores.get(candidate, 0):.2%}"
            for candidate in candidates
        ])

        return f"""You are a document classifier for financial reports.

Given a document excerpt and candidate document types with their keyword-matching scores, classify the document.

Candidate types and current scores:
{candidates_str}

Document excerpt:
---
{text}
---

Analyze the document structure, terminology, and content to determine its type.

Respond with JSON only:
{{
  "doc_type": "<type_from_candidates>",
  "confidence": <float between 0 and 1>,
  "reasoning": "<brief explanation>"
}}"""


# Global client instance
_client: Optional[ClaudeClient] = None


def get_client() -> ClaudeClient:
    """
    Get or create the global Claude client instance.

    Returns:
        ClaudeClient instance
    """
    global _client
    if _client is None:
        _client = ClaudeClient()
    return _client
