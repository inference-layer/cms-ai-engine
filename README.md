# CMS Regulatory AI Engine

An automated Python-based system that monitors the CMS (Centers for Medicare & Medicaid Services) newsroom, analyzes regulatory updates using AI, and generates structured action cards for healthcare billing and revenue cycle management (RCM) teams.

## What It Does

- Automatically fetches the latest press releases and fact sheets from the CMS newsroom
- Summarizes each article using the BART AI model (facebook/bart-large-cnn)
- Extracts key information: effective dates, financial figures, impacted provider types
- Generates a compliance checklist for each article
- Saves all data to a local SQLite database to avoid re-processing
- Exports a clean `cms_output.json` file for consumption by external systems (e.g. Laravel website)

## Project Structure

```
cms_ai_engine/
├── app/
│   ├── __init__.py
│   ├── storage.py          # SQLite persistence layer
│   ├── fetcher.py          # Two-stage article fetcher
│   ├── summarizer.py       # BART summarization + structured extraction
│   └── streamlit_app.py    # Web dashboard (optional UI)
├── cms_engine.py           # Standalone script for production use
├── requirements.txt
├── .env
└── README.md
```

## Requirements

- Python 3.9+
- pip

## Installation

```bash
pip install -r requirements.txt
```

**Dependencies:**
```
requests
beautifulsoup4
transformers
torch
streamlit
```

## Usage

### Standalone Script (Production)

Check for new articles only:
```bash
python cms_engine.py
```

Clear storage and reprocess everything from scratch:
```bash
python cms_engine.py --full-refresh
```

### Streamlit Dashboard (Optional UI)

```bash
streamlit run app/streamlit_app.py
```

## Output

The script generates two files:

**`cms_articles.db`** — SQLite database for internal storage and deduplication.

**`cms_output.json`** — Structured JSON consumed by the Laravel website:

```json
{
  "generated_at": "2026-03-03 12:00:00",
  "total_articles": 6,
  "articles": [
    {
      "url": "https://www.cms.gov/newsroom/press-releases/...",
      "title": "Article Title",
      "published_date": "Feb 25, 2026",
      "category": "Fraud & Enforcement",
      "impacted_entities": ["Physicians / Clinicians", "Billing Companies / RCM"],
      "effective_dates": ["March 30, 2026"],
      "financial_figures": ["$1.1 billion"],
      "summary_bullets": ["Summary point 1.", "Summary point 2."],
      "checklist": [
        "Conduct internal billing audit for flagged procedure types",
        "Verify provider credentials and enrollment status in Medicare"
      ]
    }
  ]
}
```

## Laravel Integration

Read the output JSON in PHP:

```php
$data = json_decode(file_get_contents('path/to/cms_output.json'), true);
$articles = $data['articles'];

foreach ($articles as $article) {
    echo $article['title'];
    echo $article['published_date'];
    // render your UI here
}
```

## Scheduling

**Linux (cron) — every 6 hours:**
```
0 */6 * * * /usr/bin/python3 /path/to/cms_engine.py
```

**Windows Task Scheduler:**
- Program: `python`
- Arguments: `C:\path\to\cms_engine.py`
- Trigger: Every 6 hours

## How It Works

1. **Startup** — loads existing articles from SQLite, no re-fetching
2. **Check for new** — fetches only metadata (titles + URLs) from CMS newsroom
3. **Diff** — compares against stored URLs to find new articles only
4. **Fetch** — downloads full content only for new articles
5. **Summarize** — runs BART model on new articles only
6. **Save** — stores results in SQLite and exports updated JSON

## Categories Detected

- Fraud & Enforcement
- Payment Rules
- Medicare Advantage
- Medicaid
- DMEPOS
- Compliance & Quality
- Telehealth
- General Update

## Provider Types Detected

- Physicians / Clinicians
- DME / DMEPOS Suppliers
- Home Health / Hospice
- Hospitals / Health Systems
- Medicare Advantage Plans
- Medicaid / Managed Care
- Pharmacies / PBMs
- Billing Companies / RCM

## Notes

- First run takes 10-15 minutes as BART processes all articles
- Subsequent runs complete in under 5 seconds if no new articles exist
- The BART model is downloaded automatically on first run (~1.6 GB)
- `cms_articles.db` and `cms_output.json` are excluded from Git tracking
