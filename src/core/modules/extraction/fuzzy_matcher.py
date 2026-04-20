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
    """
    address = address.lower()

    # common abbreviation mapping
    replacements = {
        r"\bstreet\b": "st",
        r"\bavenue\b": "ave",
        r"\broad\b": "rd",
        r"\bdrive\b": "dr",
        r"\blane\b": "ln",
        r"\bboulevard\b": "blvd",
        r"\bcourt\b": "ct",
        r"\bplace\b": "pl",
        r"\bcircle\b": "cir",
        r"\bnorth\b": "n",
        r"\bsouth\b": "s",
        r"\beast\b": "e",
        r"\bwest\b": "w",
        r"\bnortheast\b": "ne",
        r"\bnorthwest\b": "nw",
        r"\bsoutheast\b": "se",
        r"\bsouthwest\b": "sw",
    }

    for pattern, repl in replacements.items():
        address = re.sub(pattern, repl, address)

    # remove apartment/unit numbers
    address = re.sub(r"\b(apt|apartment|unit|suite|ste)\s*\w+\b", "", address, flags=re.IGNORECASE)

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
    """
    if not text:
        return text

    # Apply OCR corrections conservatively
    # We use regex to target likely numeric contexts

    # Replace O with 0 in contexts that look numeric
    # Match patterns like: "1O5" -> "105", "O123" -> "0123"
    text = re.sub(r'(?<=\d)O(?=\d)', '0', text)  # O between digits
    text = re.sub(r'(?<=\d)O\b', '0', text)       # O after digit at word boundary
    text = re.sub(r'\bO(?=\d)', '0', text)        # O before digit at word boundary

    # Replace l (lowercase L) with 1 in numeric contexts
    text = re.sub(r'(?<=\d)l(?=\d)', '1', text)  # l between digits
    text = re.sub(r'(?<=\d)l\b', '1', text)       # l after digit at word boundary
    text = re.sub(r'\bl(?=\d)', '1', text)        # l before digit at word boundary

    # Replace | (pipe) with 1 in numeric contexts
    text = re.sub(r'(?<=\d)\|(?=\d)', '1', text)  # | between digits
    text = re.sub(r'(?<=\d)\|\b', '1', text)      # | after digit at word boundary
    text = re.sub(r'\b\|(?=\d)', '1', text)       # | before digit at word boundary

    # Replace S with 5 in numeric contexts (more conservative)
    text = re.sub(r'(?<=\d)S(?=\d)', '5', text)  # S between digits

    # Replace I (capital i) with 1 in numeric contexts
    text = re.sub(r'(?<=\d)I(?=\d)', '1', text)  # I between digits
    text = re.sub(r'(?<=\d)I\b', '1', text)       # I after digit at word boundary
    text = re.sub(r'\bI(?=\d)', '1', text)        # I before digit at word boundary

    return text


def fuzzy_match_name(name1: str, name2: str) -> Tuple[bool, float]:
    """
    Fuzzy match two names to detect near-matches.

    Args:
        name1: First name
        name2: Second name

    Returns:
        Tuple of (is_match, similarity_score)
        - is_match: True if similarity >= 80%
        - similarity_score: Float between 0.0 and 1.0
    """
    if not name1 or not name2:
        return (False, 0.0)

    # Normalize both names
    norm1 = normalize_name(name1)
    norm2 = normalize_name(name2)

    # Calculate similarity
    similarity = calculate_similarity(norm1, norm2)

    # Match if similarity >= 80%
    is_match = similarity >= 0.80

    return (is_match, similarity)


def fuzzy_match_address(addr1: str, addr2: str) -> Tuple[bool, float]:
    """
    Fuzzy match two addresses to detect near-matches.

    Args:
        addr1: First address
        addr2: Second address

    Returns:
        Tuple of (is_match, similarity_score)
        - is_match: True if similarity >= 75%
        - similarity_score: Float between 0.0 and 1.0
    """
    if not addr1 or not addr2:
        return (False, 0.0)

    # Apply OCR error correction first
    addr1_corrected = detect_common_ocr_errors(addr1)
    addr2_corrected = detect_common_ocr_errors(addr2)

    # Normalize both addresses
    norm1 = normalize_address(addr1_corrected)
    norm2 = normalize_address(addr2_corrected)

    # Calculate similarity
    similarity = calculate_similarity(norm1, norm2)

    # Match if similarity >= 75%
    is_match = similarity >= 0.75

    return (is_match, similarity)
