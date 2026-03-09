# quickify-agent
Cornell Fintech Spring 26 Project

Project Structure: 
```
src/
├── core/
│   └── pipeline.py          # Orchestrates the full module pipeline
├── modules/
│   ├── ingestion/
│   │   ├── __init__.py
│   │   ├── uploader.py      # Handles file upload and storage
│   │   ├── parser.py        # PDF and HTML text extraction
│   │   └── validator.py     # File validation logic
│   └── classification/
│       ├── __init__.py
│       ├── classifier.py    # Main classification logic
│       └── keywords.py      # Keyword definitions per report type
└── utils/
    ├── __init__.py
    └── models.py            # Shared data models / types (DocumentRecord, etc.)
```

- **Module 1** — File Ingestion & Parsing (`modules/ingestion/`)
- **Module 2** — Report Classification (`modules/classification/`)