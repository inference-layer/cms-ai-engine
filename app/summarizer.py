"""
summarizer.py - BART summarization + structured extraction
Pure Python - no Streamlit imports.
"""

import re
from transformers import pipeline

_summarizer = None


def get_summarizer():
    global _summarizer
    if _summarizer is None:
        try:
            _summarizer = pipeline("summarization", model="facebook/bart-large-cnn")
        except Exception as e:
            print(f"[Summarizer] Failed to load BART model: {e}")
            raise
    return _summarizer


PROVIDER_KEYWORDS = {
    "Physicians / Clinicians": [
        "physician", "clinician", "provider", "doctor", "fee schedule",
        "pfs", "part b", "mips", "merit-based", "specialist", "surgeon"
    ],
    "DME / DMEPOS Suppliers": [
        "dme", "dmepos", "durable medical equipment", "supplier",
        "competitive bidding", "prosthetic", "orthotic", "oxygen", "wheelchair"
    ],
    "Home Health / Hospice": [
        "home health", "hospice", "home care", "hha", "pdgm", "palliative"
    ],
    "Hospitals / Health Systems": [
        "hospital", "health system", "inpatient", "outpatient",
        "ipps", "opps", "drg", "critical access", "asc", "snf"
    ],
    "Medicare Advantage Plans": [
        "medicare advantage", "ma plan", "part c", "prior authorization",
        "network adequacy", "star rating", "broker"
    ],
    "Medicaid / Managed Care": [
        "medicaid", "managed care", "mco", "state plan", "chip", "mlr", "waiver"
    ],
    "Pharmacies / PBMs": [
        "pharmacy", "pbm", "part d", "prescription drug", "formulary",
        "drug pricing", "controlled substance"
    ],
    "Billing Companies / RCM": [
        "billing", "revenue cycle", "rcm", "claims", "coding",
        "reimbursement", "denial", "prior auth", "credentialing", "enrollment"
    ],
}

CATEGORY_KEYWORDS = {
    "Fraud & Enforcement": [
        "fraud", "false claims", "kickback", "doj", "oig", "takedown",
        "indictment", "charges", "arrest", "revocation", "exclusion",
        "strike force", "investigation", "scheme", "illegal"
    ],
    "Payment Rules": [
        "fee schedule", "payment rate", "conversion factor", "reimbursement",
        "final rule", "proposed rule", "pfs", "ipps", "opps"
    ],
    "Medicare Advantage": [
        "medicare advantage", "ma plan", "part c", "star rating",
        "prior authorization", "network adequacy", "broker compensation"
    ],
    "Medicaid": [
        "medicaid", "chip", "state plan", "managed care", "mlr", "waiver"
    ],
    "DMEPOS": [
        "dme", "dmepos", "durable medical equipment", "competitive bidding",
        "prosthetic", "orthotic", "lymphedema"
    ],
    "Compliance & Quality": [
        "compliance", "quality", "mips", "value-based", "audit",
        "documentation", "oig workplan"
    ],
    "Telehealth": [
        "telehealth", "telemedicine", "virtual care", "remote patient",
        "audio-only", "originating site"
    ],
}

CHECKLIST_RULES = {
    "fraud": [
        "Conduct immediate internal billing audit for flagged procedure types",
        "Review all telemedicine-ordered DME claims for compliance",
        "Verify provider credentials and enrollment status in Medicare",
        "Document medical necessity for all high-risk claim categories",
        "Brief compliance team and legal counsel on enforcement action",
    ],
    "fee schedule": [
        "Download and review updated CMS fee schedule for your specialties",
        "Update practice management / billing system with new payment rates",
        "Recalculate expected reimbursement for top 20 billed CPT codes",
        "Notify providers of changes affecting their service lines",
    ],
    "prior authorization": [
        "Review updated prior authorization requirements by payer",
        "Update PA tracking workflows in your RCM system",
        "Retrain staff on new documentation requirements",
        "Audit recent denials for PA-related root causes",
    ],
    "medicare advantage": [
        "Review plan contracts for updated PA and claims requirements",
        "Audit MA denial rates and appeal timelines",
        "Update credentialing records for MA network participation",
    ],
    "medicaid": [
        "Review updated Medicaid managed care plan requirements",
        "Check state-specific implementation timelines",
        "Update billing workflows for any changed claim submission rules",
    ],
    "dmepos": [
        "Verify competitive bidding contract status for all billing locations",
        "Update fee schedules with new Single Payment Amounts (SPAs)",
        "Confirm product eligibility under updated covered categories",
        "Notify patients in CBAs of any supplier contract changes",
    ],
    "home health": [
        "Review PDGM grouping changes affecting your patient mix",
        "Update OASIS documentation workflows",
        "Audit RAP and final claim submission timelines",
    ],
    "hospice": [
        "Review updated hospice wage index and payment rates",
        "Audit election statement and plan of care documentation",
    ],
    "telehealth": [
        "Review updated list of covered telehealth services",
        "Confirm originating site and distant site requirements",
        "Update billing codes for audio-only vs. video visits",
    ],
    "compliance": [
        "Review OIG Work Plan updates relevant to your specialty",
        "Schedule internal compliance training for billing staff",
        "Update policies and procedures to reflect new requirements",
    ],
    "default": [
        "Review full CMS release for billing and coding impacts",
        "Assess financial impact on your top payer contracts",
        "Distribute summary to billing, coding, and compliance teams",
        "Set calendar reminder for effective date",
    ],
}


def detect_category(text):
    try:
        text_lower = text.lower()
        scores = {
            cat: sum(1 for kw in kws if kw in text_lower)
            for cat, kws in CATEGORY_KEYWORDS.items()
        }
        scores = {k: v for k, v in scores.items() if v > 0}
        return max(scores, key=scores.get) if scores else "General Update"
    except Exception as e:
        print(f"[Summarizer] Category detection error: {e}")
        return "General Update"


def detect_impacted_entities(text):
    try:
        text_lower = text.lower()
        impacted = [
            entity for entity, kws in PROVIDER_KEYWORDS.items()
            if any(kw in text_lower for kw in kws)
        ]
        return impacted if impacted else ["All Medicare/Medicaid Stakeholders"]
    except Exception as e:
        print(f"[Summarizer] Entity detection error: {e}")
        return ["All Medicare/Medicaid Stakeholders"]


def extract_effective_dates(text):
    try:
        patterns = [
            r"effective\s+(?:date\s+(?:is|of)\s+)?([A-Z][a-z]+\s+\d{1,2},?\s+\d{4})",
            r"(?:beginning|starting|commencing)\s+([A-Z][a-z]+\s+\d{1,2},?\s+\d{4})",
            r"(?:CY|FY|calendar year|fiscal year)\s+(\d{4})",
            r"January\s+1,?\s+(\d{4})",
            r"(\d{1,2}/\d{1,2}/\d{4})",
            r"by\s+([A-Z][a-z]+\s+\d{1,2},?\s+\d{4})",
            r"deadline[:\s]+([A-Z][a-z]+\s+\d{1,2},?\s+\d{4})",
            r"(Q[1-4]\s+\d{4})",
        ]
        found = []
        seen = set()
        for pattern in patterns:
            for match in re.findall(pattern, text, re.IGNORECASE):
                clean = match.strip()
                if clean.lower() not in seen:
                    seen.add(clean.lower())
                    found.append(clean)
        return found[:3] if found else ["See full article for effective date"]
    except Exception as e:
        print(f"[Summarizer] Date extraction error: {e}")
        return ["See full article for effective date"]


def extract_financial_figures(text):
    try:
        patterns = [
            r"\$[\d,]+(?:\.\d+)?(?:\s*(?:billion|million|thousand))?",
            r"[\d,]+(?:\.\d+)?%\s*(?:increase|decrease|reduction|cut|change)",
            r"(?:increase|decrease|reduction|cut)\s+of\s+[\d,]+(?:\.\d+)?%",
            r"\$[\d.]+\s+(?:per|conversion factor)",
        ]
        found = []
        for pattern in patterns:
            found.extend(re.findall(pattern, text, re.IGNORECASE))
        return list(set(found))[:4]
    except Exception as e:
        print(f"[Summarizer] Financial figure extraction error: {e}")
        return []


def build_checklist(text, bart_summary):
    try:
        text_lower = text.lower()
        checklist = []
        triggered = [k for k in CHECKLIST_RULES if k != "default" and k in text_lower]
        for key in triggered[:2]:
            checklist.extend(CHECKLIST_RULES[key])

        action_verbs = ["review", "update", "verify", "ensure", "submit",
                        "notify", "assess", "check", "audit", "implement", "confirm"]
        for sentence in re.split(r'[.!?]', bart_summary):
            sentence = sentence.strip()
            if any(v in sentence.lower() for v in action_verbs) and len(sentence) > 20:
                checklist.append(sentence)

        if not checklist:
            checklist = CHECKLIST_RULES["default"]

        seen = set()
        unique = []
        for item in checklist:
            key = item.strip().lower()[:40]
            if key not in seen and len(item.strip()) > 10:
                seen.add(key)
                unique.append(item.strip())
        return unique[:6]
    except Exception as e:
        print(f"[Summarizer] Checklist build error: {e}")
        return CHECKLIST_RULES["default"]


def chunk_text(text, chunk_size=1800):
    return [text[i:i + chunk_size] for i in range(0, len(text), chunk_size)]


def generate_bart_bullets(text):
    if not text or len(text) < 200:
        return ["Content too short to summarize."]

    try:
        summarizer = get_summarizer()
    except Exception:
        return ["AI model unavailable. Please check BART installation."]

    raw_summaries = []
    for chunk in chunk_text(text):
        try:
            input_length = len(chunk.split())
            max_len = min(180, max(40, input_length - 5))
            min_len = min(60, max(10, input_length // 3))
            result = summarizer(
                chunk,
                max_length=max_len,
                min_length=min_len,
                do_sample=False
            )
            raw_summaries.append(result[0]["summary_text"])
        except Exception as e:
            print(f"[Summarizer] BART chunk error: {e}")
            continue

    if not raw_summaries:
        return ["Summarization failed for this article."]

    combined = " ".join(raw_summaries)
    sentences = re.split(r'(?<=[.!?])\s+', combined.strip())
    bullets = [s.strip() for s in sentences if len(s.strip()) > 30]
    return bullets[:5] if bullets else [combined]


def process_article(article_data):
    """
    Takes raw fetched article, returns fully structured card.
    Only call this for new articles.
    """
    try:
        text = article_data.get("content", "")
        if not text:
            raise ValueError("Empty content")

        bullets = generate_bart_bullets(text)
        return {
            "url": article_data["url"],
            "title": article_data["title"],
            "published_date": article_data["published_date"],
            "content_hash": article_data.get("content_hash", ""),
            "category": detect_category(text),
            "impacted_entities": detect_impacted_entities(text),
            "effective_dates": extract_effective_dates(text),
            "financial_figures": extract_financial_figures(text),
            "summary_bullets": bullets,
            "checklist": build_checklist(text, " ".join(bullets)),
        }
    except Exception as e:
        print(f"[Summarizer] process_article error for {article_data.get('url')}: {e}")
        return None