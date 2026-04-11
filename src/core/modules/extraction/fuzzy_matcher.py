"""
fuzzy_matcher.py — Fuzzy String Matching Utilities

Provides fuzzy matching capabilities for detecting typos and near-matches
in names, addresses, and other text fields.
"""

from typing import Tuple


def calculate_similarity(str1: str, str2: str) -> float:
    """
    Calculate similarity score between two strings using Levenshtein distance.

    Args:
        str1: First string
        str2: Second string

    Returns:
        Similarity score 0.0-1.0 (1.0 = exact match)

    TODO:
        - Normalize strings (lowercase, remove extra whitespace)
        - Calculate Levenshtein distance
        - Convert distance to similarity score: 1 - (distance / max_len)
        - Return score between 0.0 and 1.0
    """
    #lowercase
    s1 = " ".join(str1.lower().split())
    s2 = " ".join(str2.lower().split())

    # If both empty, then they match
    if not s1 and not s2:
        return 1.0

    distance = levenshtein_distance(s1, s2)
    max_len = max(len(s1), len(s2))

    score = 1 - (distance / max_len)

    return max(0.0, min(1.0, score))


def levenshtein_distance(str1: str, str2: str) -> int:
    """
    Calculate Levenshtein distance (edit distance) between two strings.

    Args:
        str1: First string
        str2: Second string

    Returns:
        Minimum number of edits needed to transform str1 into str2

    TODO:
        - Implement dynamic programming algorithm for edit distance
        - Handle insertions, deletions, substitutions
        - Return integer distance

    Reference: https://en.wikipedia.org/wiki/Levenshtein_distance
    """
    m, n = len(str1), len(str2)

    # DP 
    dp = [[0] * (n + 1) for _ in range(m + 1)]

    # Set up base cases
    for i in range(m + 1):
        dp[i][0] = i 
    for j in range(n + 1):
        dp[0][j] = j  


    for i in range(1, m + 1):
        for j in range(1, n + 1):
            if str1[i - 1] == str2[j - 1]:
                cost = 0
            else:
                cost = 1

            dp[i][j] = min(
                dp[i - 1][j] + 1,        # deletion
                dp[i][j - 1] + 1,        # insertion
                dp[i - 1][j - 1] + cost  # substitution
            )

    return dp[m][n]

import re
import string

def normalize_text(text: str) -> str:
    """
    Normalize text for comparison.

    Args:
        text: Text to normalize

    Returns:
        Normalized text

    TODO:
        - Convert to lowercase
        - Remove extra whitespace
        - Remove punctuation (optional, depending on use case)
        - Trim leading/trailing whitespace
    """
    text = text.lower()
    text = text.translate(str.maketrans("", "", string.punctuation))
    text = " ".join(text.split())
    return text.strip()


def normalize_name(name: str) -> str:
    """
    Normalize a person's name for comparison.

    Args:
        name: Name to normalize

    Returns:
        Normalized name

    TODO:
        - Convert to lowercase
        - Remove titles (Mr., Mrs., Dr., etc.)
        - Remove suffixes (Jr., Sr., III, etc.)
        - Standardize middle initials
        - Remove extra whitespace
    """
    name = name.lower()

    # remove titles
    titles = r"\b(mr|mrs|ms|dr|prof|miss)\.?\s+"
    name = re.sub(titles, "", name)

    # remove suffixes
    suffixes = r"\b(jr|sr|ii|iii|iv)\b\.?"
    name = re.sub(suffixes, "", name)

    # remove punctuation
    name = re.sub(r"[^\w\s]", "", name)

    name = " ".join(name.split())

    return name.strip()



def normalize_address(address: str) -> str:
    """
    Normalize an address for comparison.

    Args:
        address: Address to normalize

    Returns:
        Normalized address

    TODO:
        - Convert to lowercase
        - Standardize abbreviations (St -> Street, Ave -> Avenue)
        - Remove unit/apt numbers (optional)
        - Remove extra whitespace
        - Handle common variations (North vs N, etc.)
    """
import re

def normalize_address(address: str) -> str:
    address = address.lower()

    # common abbreviation mapping
    replacements = {
        r"\bstreet\b": "st",
        r"\bavenue\b": "ave",
        r"\broad\b": "rd",
        r"\bdrive\b": "dr",
        r"\blane\b": "ln",
        r"\bnorth\b": "n",
        r"\bsouth\b": "s",
        r"\beast\b": "e",
        r"\bwest\b": "w",
    }

    for pattern, repl in replacements.items():
        address = re.sub(pattern, repl, address)

    # remove apartment/unit numbers
    address = re.sub(r"\b(apt|unit|suite|ste)\s*\w+\b", "", address)

    # remove punctuation
    address = re.sub(r"[^\w\s]", "", address)

    # normalize whitespace
    address = " ".join(address.split())

    return address.strip()


def detect_common_ocr_errors(text: str) -> str:
    """
    Correct common OCR errors in text.

    Args:
        text: Text potentially containing OCR errors

    Returns:
        Text with common errors corrected

    TODO:
        - Replace O with 0 in numeric contexts
        - Replace l with 1 in numeric contexts
        - Replace S with 5 in numeric contexts
        - Handle context-specific corrections
        - Be conservative - only fix obvious errors
    """
    raise NotImplementedError("TODO: Implement detect_common_ocr_errors")
