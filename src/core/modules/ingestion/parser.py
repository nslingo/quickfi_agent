"""
parser.py — Module 1: Text Extraction

Responsible for:
  - Extracting raw plain text from PDF files
  - Extracting visible text from HTML files
  - Normalizing extracted text for downstream processing

All functions take a file path (from temporary storage) and return
a plain text string. They do NOT modify the DocumentRecord directly —
that is handled by uploader.route_to_parser().
"""


def extract_text_from_pdf(file_path: str) -> str:
    """
    Extracts raw text from a PDF file.

    Uses pdfplumber as the primary library. Falls back to PyMuPDF (fitz)
    if pdfplumber returns empty or unusably short results. If both fail,
    uses OCR (pytesseract) for image-based PDFs.

    Args:
        file_path — Path to the stored PDF file

    Returns plain text string of the full document.
    """
    import pdfplumber
    import fitz  # PyMuPDF
    import warnings
    import logging

    # Suppress PDF parsing warnings
    warnings.filterwarnings('ignore')
    logging.getLogger('pdfplumber').setLevel(logging.ERROR)
    logging.getLogger('pdfminer').setLevel(logging.ERROR)

    # Try pdfplumber first
    try:
        text_parts = []
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text_parts.append(page_text)
        text = "\n".join(text_parts)

        if is_text_extraction_successful(text):
            return normalize_text(text)
    except Exception:
        pass  # Silently fall back to PyMuPDF

    # Fallback to PyMuPDF
    try:
        text_parts = []
        doc = fitz.open(file_path)
        for page in doc:
            text_parts.append(page.get_text())
        doc.close()
        text = "\n".join(text_parts)

        if is_text_extraction_successful(text):
            return normalize_text(text)
    except Exception:
        pass  # Fall back to OCR

    # Final fallback: OCR for image-based PDFs
    try:
        text = extract_text_with_ocr(file_path)
        if is_text_extraction_successful(text):
            return normalize_text(text)
    except Exception:
        pass  # All methods failed

    return ""


def extract_text_from_html(file_path: str) -> str:
    """
    Extracts visible text content from an HTML file.

    Uses BeautifulSoup to parse the HTML and extract human-readable text,
    stripping out all scripts, styles, and metadata tags.

    Args:
        file_path — Path to the stored HTML file

    Returns plain text string of visible page content.
    """
    from bs4 import BeautifulSoup

    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()

    soup = BeautifulSoup(content, "lxml")

    # Remove unwanted tags
    for tag in soup(["script", "style", "meta", "head"]):
        tag.decompose()

    text = soup.get_text(separator=" ", strip=True)
    return normalize_text(text)


def normalize_text(raw_text: str) -> str:
    """
    Cleans and normalizes extracted text before passing to classification.

    Operations:
      - Strip leading/trailing whitespace
      - Collapse multiple consecutive whitespace/newlines into single spaces
      - Remove null bytes or non-printable characters
      - Keep casing intact (classification keywords may be case-sensitive)

    Args:
        raw_text — Raw text string from any extraction method

    Returns a cleaned, normalized plain text string.
    """
    import re

    # Remove null bytes and non-printable characters
    text = "".join(char for char in raw_text if char.isprintable() or char in "\n\t ")

    # Collapse multiple whitespace/newlines into single spaces
    text = re.sub(r'\s+', ' ', text)

    # Strip leading/trailing whitespace
    return text.strip()


def extract_text_with_ocr(file_path: str) -> str:
    """
    Extracts text from image-based PDFs using OCR (Optical Character Recognition).

    Uses pdf2image to convert PDF pages to images, then pytesseract for OCR.

    Args:
        file_path — Path to the stored PDF file

    Returns plain text string extracted via OCR.
    """
    from pdf2image import convert_from_path
    import pytesseract

    # Convert PDF to images
    images = convert_from_path(file_path)

    # Extract text from each page
    text_parts = []
    for image in images:
        page_text = pytesseract.image_to_string(image)
        if page_text:
            text_parts.append(page_text)

    return "\n".join(text_parts)


def is_text_extraction_successful(text: str, min_length: int = 50) -> bool:
    """
    Quick sanity check to determine whether extracted text is usable.
    Used to decide whether to fall back from pdfplumber to PyMuPDF.

    Args:
        text       — Extracted text string
        min_length — Minimum character count to be considered valid (default 50)

    Returns True if text meets the minimum threshold, False otherwise.
    """
    return len(text.strip()) >= min_length