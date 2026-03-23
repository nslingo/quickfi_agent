"""
keywords.py — Module 2: Keyword Definitions for Report Classification

Defines the keyword sets and weights used to classify each report type.
Separated from classifier.py so keyword lists can be updated independently
without touching classification logic.

Structure per report type:
  - high_weight   : Very specific terms almost guaranteed to appear only in this doc type
  - medium_weight : Terms that appear in this doc but may overlap with others
  - low_weight    : Generic terms that weakly suggest this doc type

Weights are used by the classifier to compute a confidence score per type.
Higher-weight matches contribute more to the final score.
"""

# ---------------------------------------------------------------------------
# Weight constants — adjust these to tune classification sensitivity
# ---------------------------------------------------------------------------
HIGH = 3.0
MEDIUM = 1.5
LOW = 0.5

# ---------------------------------------------------------------------------
# Keyword definitions per report type
# ---------------------------------------------------------------------------

DNB_KEYWORDS = {
    "high_weight": [
        "paydex",
        "d&b report",
        "financial stress score",
        "viability rating",
        "d-u-n-s",
        "duns",
        "commercial credit score",
        "public Filings"
        "NAICS Code"
        "PAYDEX"
        "cash flow"
    ],
    "medium_weight": [
        "dun & bradstreet",
        "public filings",
        "company overview",
        "sic code",
    ],
    "low_weight": [
        "annual sales",
        "net worth",
        "employees",
        "year founded",
    ],
}

PAYNET_KEYWORDS = {
    "high_weight": [
        "paynet masterscore",
        "paynet id",
        "paynet member agreement",
        "credit history report",
        "for use of paynet member",
        "obligor entity name"
    ],
    "medium_weight": [
        "payment summary",
        "payment detail",
        "specific entities",
        "paynet credit inquiries",
        "masterscore",
    ],
    "low_weight": [
        "outstanding receivable",
        "annualized scheduled payments",
        "gross original receivable",
    ],
}

MIDDESK_KEYWORDS = {
    "high_weight": [
        "business record",
        "tin match",
        "sos filings",
        "secretary of state filings",
        "watchlists",
        "bankruptcies"
    ],
    "medium_weight": [
        "submitted information",
        "business status",
        "formation state",
        "entity type",
        "watchlist",
        "insights",
        "screened names"
        "jurisdiction"
    ],
    "low_weight": [
        "office address",
        "business name",
        "formation date",
        "filing id",
    ],
}

EQUIFAX_KEYWORDS = {
    "high_weight": [
        "fico score 5 based on equifax data",
        "response from equifax",
        "trades summary & account status",
        "equifax information services",
        
    ],
    "medium_weight": [
        "equifax",
        "fraudiq identity scan",
        "alerts and triggers",
        "3rd party collections",
        "potential negative info",
        "death date"
        "death state"
        
    
    ],
    "low_weight": [
        "date pulled",
        "consumer information",
        "credit inquiries",
        "account overview",
        "customer name"
        "customer reference number"
        "issue date"
        "issue state"
    ],
}

RISK_INFORM_BUSINESS_KEYWORDS = {
    "high_weight": [
        "risk inform business report",
        "associate analytics chart",
        "principals and executives tied to business",
        "risk inform score",
    ],
    "medium_weight": [
        "company details and structure",
        "risk inform details",
        "single risk indicators",
        "business overview",
        "worldbase",
        "industry classificationc codes", 
        "source documents"
        "ucc filings"
        
    ],
    "low_weight": [
        "table of contents",
        "report section summary",
        "sic code",
        "duns",
    ],
}

# NOTE: Risk Inform Personal does NOT contain the word "Business" in its title.
# "risk inform report" alone (without "business") is the key differentiator
# from the Business version. Be careful — both share many keywords.
RISK_INFORM_PERSONAL_KEYWORDS = {
    "high_weight": [
        "risk inform report",        # present in personal; business has "risk inform business report"
        "deed transfer",
        "real property",
        "real-time incarceration and arrest records",
        "synthetic identity"
    ],
    "medium_weight": [
        "single risk indicators",
        "risk inform score",
        "multiple aliases",
        "subject",
        "associate analytics",
    ],
    "low_weight": [
        "report section summary",
        "table of contents",
        "address history",
    ],
}

CREDIT_APPLICATION_KEYWORDS = {
    "high_weight": [
        "commercial credit application",
        "electronic signature verification",
        "quickfi",
    ],
    "medium_weight": [
        "dealer",
        "applicant",
        "guarantor",
        "transaction information",
        "personal information",
    ],
    "low_weight": [
        "equipment description",
        "financed amount",
        "ownership percentage",
        "year founded",
    ],
}

# ---------------------------------------------------------------------------
# Master registry — maps DocumentType enum values to their keyword dicts
# Used by classifier.py to iterate over all types
# ---------------------------------------------------------------------------

KEYWORD_REGISTRY = {
    "dnb": DNB_KEYWORDS,
    "paynet": PAYNET_KEYWORDS,
    "middesk": MIDDESK_KEYWORDS,
    "equifax": EQUIFAX_KEYWORDS,
    "risk_inform_business": RISK_INFORM_BUSINESS_KEYWORDS,
    "risk_inform_personal": RISK_INFORM_PERSONAL_KEYWORDS,
    "credit_application": CREDIT_APPLICATION_KEYWORDS,
}