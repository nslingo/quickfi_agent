# quickify-agent
Cornell Fintech Spring 26 Project

An intelligent document classification pipeline for financial underwriting documents with OCR support and AI-powered fallback classification.

## Features

- 🔍 **Smart Document Classification**: Keyword-based + AI-powered hybrid approach
- 📄 **OCR Support**: Extracts text from image-based PDFs (scanned documents)
- 🤖 **LLM Fallback**: Intelligently handles ambiguous cases and detects unexpected document types
- 🎯 **Multi-tier Classification**:
  1. Fast keyword matching for known document types
  2. OCR for image-based PDFs
  3. Claude AI for generalization and edge cases
- ⚠️ **Unexpected Document Detection**: Identifies receipts, invoices, or other non-standard uploads

## Quick Start

### 1. Install Dependencies

**System requirements (for OCR):**
```bash
brew install tesseract poppler
```

**Python packages:**
```bash
pip install -r requirements.txt
```

### 2. Configure API Key (Optional but Recommended)

Create a `.env` file in the project root:
```bash
cp .env.example .env  # or create manually
```

Edit `.env` and add your Anthropic API key:
```env
ANTHROPIC_API_KEY=sk-ant-your-key-here
```

Get your API key at: https://console.anthropic.com (new users get $5 free credits)

### 3. Run the Demo

```bash
python3 demo.py
```

Place your test PDFs in the `test_files/` directory and run the demo to see classification results.

## Project Structure

```
src/
├── core/
│   └── pipeline.py          # Orchestrates the full module pipeline
├── modules/
│   ├── ingestion/
│   │   ├── uploader.py      # File upload and storage
│   │   ├── parser.py        # PDF/HTML text extraction + OCR
│   │   └── validator.py     # File validation
│   └── classification/
│       ├── classifier.py         # Keyword-based classification
│       ├── keywords.py           # Keyword definitions per type
│       ├── embedding_classifier.py  # Embedding-based learning
│       ├── hybrid_classifier.py     # Hybrid approach
│       ├── llm_client.py         # Claude AI integration
│       └── feedback_loop.py      # Active learning
└── utils/
    └── models.py            # Shared data models
```

## Modules

- **Module 1** — File Ingestion & Parsing (`modules/ingestion/`)
- **Module 2** — Report Classification (`modules/classification/`)

## Classification System

The system uses a 3-tier approach:

1. **Keyword Matching** (Fast, Explainable)
   - Works offline without API keys
   - Pattern matching against known document types
   - Shows matching keywords found in document

2. **OCR Processing** (For Image PDFs)
   - Handles scanned/image-based documents
   - Uses Tesseract for text extraction
   - Automatic fallback when regular extraction fails

3. **LLM Classification** (Smart, Generalizable)
   - Triggers when confidence is low (<70%)
   - Generalizes beyond exact keyword matches
   - Detects unexpected document types (receipts, invoices, etc.)
   - Provides explanations and key terms

## Supported Document Types

- D&B Reports
- PayNet Reports
- Middesk Reports
- Equifax Reports
- Risk Inform Reports (Personal & Business)
- Credit Applications

## Environment Variables

- `ANTHROPIC_API_KEY` - Claude API key for intelligent classification (optional)
- `OPENAI_API_KEY` - OpenAI API key for embeddings (optional)

## Security

- `.env` file is gitignored to protect API keys
- Never commit secrets to version control