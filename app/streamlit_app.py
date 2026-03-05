import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

import streamlit as st
from storage import load_all_articles, save_article, clear_all_articles, get_article_count, get_seen_urls
from fetcher import fetch_metadata_only, fetch_full_content
from summarizer import process_article

st.set_page_config(
    page_title="CMS Regulatory AI Action Cards",
    layout="wide"
)

st.markdown("""
<style>
    .stApp { background-color: #F0F4F8; }
    .action-card {
        background: #FFFFFF; border-radius: 12px; padding: 24px;
        margin-bottom: 20px; border: 1px solid #E2E8F0;
        box-shadow: 0 2px 8px rgba(0,0,0,0.06);
    }
    .section-label {
        font-size: 11px; font-weight: 700; letter-spacing: 0.08em;
        color: #64748B; text-transform: uppercase;
        margin-bottom: 4px; font-family: monospace;
    }
    .card-divider { border: none; border-top: 1px solid #F1F5F9; margin: 14px 0; }
    h1, h2, h3 { font-family: Georgia, serif; }
</style>
""", unsafe_allow_html=True)

STATUS_MESSAGES = {
    "idle":        "Idle",
    "checking":    "Checking for new articles...",
    "fetching":    "Fetching article content...",
    "summarizing": "Summarizing with BART...",
    "saving":      "Updating storage...",
    "completed":   "Completed",
    "error":       "Error occurred",
}

if "status" not in st.session_state:
    st.session_state.status = "idle"
if "new_urls_found" not in st.session_state:
    st.session_state.new_urls_found = 0


def set_status(key):
    st.session_state.status = key


def run_check_for_new():
    try:
        set_status("checking")
        metadata = fetch_metadata_only()
        if not metadata:
            set_status("error")
            return 0

        seen_urls = get_seen_urls()
        new_items = [m for m in metadata if m["url"] not in seen_urls]

        if not new_items:
            set_status("completed")
            return 0

        st.session_state.new_urls_found = len(new_items)
        count = 0

        for item in new_items:
            try:
                set_status("fetching")
                full_data = fetch_full_content(item["url"])
                if not full_data:
                    continue

                set_status("summarizing")
                card = process_article(full_data)
                if not card:
                    continue

                set_status("saving")
                save_article(card)
                count += 1

            except Exception as e:
                print(f"[App] Error processing {item.get('url')}: {e}")
                continue

        set_status("completed")
        return count

    except Exception as e:
        print(f"[App] run_check_for_new error: {e}")
        set_status("error")
        return 0


def run_force_full_refresh():
    try:
        set_status("checking")
        clear_all_articles()

        metadata = fetch_metadata_only()
        if not metadata:
            set_status("error")
            return 0

        count = 0
        for item in metadata:
            try:
                set_status("fetching")
                full_data = fetch_full_content(item["url"])
                if not full_data:
                    continue

                set_status("summarizing")
                card = process_article(full_data)
                if not card:
                    continue

                set_status("saving")
                save_article(card)
                count += 1

            except Exception as e:
                print(f"[App] Error in force refresh for {item.get('url')}: {e}")
                continue

        set_status("completed")
        return count

    except Exception as e:
        print(f"[App] run_force_full_refresh error: {e}")
        set_status("error")
        return 0


# Header
st.markdown("# CMS Regulatory AI Action Cards")
st.markdown("*Automated regulatory intelligence for healthcare revenue cycle management*")
st.markdown("---")

# Sidebar
with st.sidebar:
    st.markdown("### Filters")
    category_filter = st.multiselect(
        "Category",
        options=[
            "Fraud & Enforcement", "Payment Rules", "Medicare Advantage",
            "Medicaid", "DMEPOS", "Compliance & Quality", "Telehealth", "General Update"
        ],
        default=[
            "Fraud & Enforcement", "Payment Rules", "Medicare Advantage",
            "Medicaid", "DMEPOS", "Compliance & Quality", "Telehealth", "General Update"
        ]
    )

    st.markdown("---")
    st.markdown("### System Status")
    label = STATUS_MESSAGES.get(st.session_state.status, "Idle")
    if st.session_state.status == "completed":
        st.success(label)
    elif st.session_state.status == "error":
        st.error(label)
    elif st.session_state.status == "idle":
        st.info(label)
    else:
        st.warning(label)

    st.markdown(f"**Articles in storage:** {get_article_count()}")
    st.markdown("---")

    if st.button("Check for New Articles Now", use_container_width=True):
        with st.spinner("Checking for new articles..."):
            count = run_check_for_new()
        if count > 0:
            st.success(f"{count} new article(s) added.")
            st.rerun()
        else:
            st.info("No new articles found.")

    if st.button("Force Full Refresh", use_container_width=True):
        with st.spinner("Running full refresh... this may take several minutes."):
            count = run_force_full_refresh()
        if st.session_state.status == "error":
            st.error("Refresh failed. Check terminal for details.")
        else:
            st.success(f"Rebuilt storage with {count} articles.")
            st.rerun()


# Main content
try:
    articles = load_all_articles()
except Exception as e:
    st.error(f"Failed to load articles from storage: {e}")
    articles = []

if not articles:
    with st.spinner("First run - fetching and analyzing CMS articles..."):
        try:
            count = run_check_for_new()
        except Exception as e:
            st.error(f"Initial fetch failed: {e}")
            count = 0
    if count > 0:
        st.rerun()
    else:
        st.warning("No articles could be loaded. Check your internet connection.")
else:
    m1, m2 = st.columns(2)
    m1.metric("Total Articles", len(articles))
    m2.metric("New This Session", st.session_state.new_urls_found)

    st.markdown("---")

    filtered = [a for a in articles if a["category"] in category_filter]

    if not filtered:
        st.info("No articles match your current filters.")
    else:
        st.markdown(f"### Showing {len(filtered)} Action Cards")

        for card in filtered:
            try:
                with st.container():
                    st.markdown('<div class="action-card">', unsafe_allow_html=True)
                    st.markdown(f"### {card['title']}")
                    st.caption(f"Published: {card['published_date']}")
                    st.markdown('<hr class="card-divider">', unsafe_allow_html=True)

                    col_who, col_date = st.columns(2)
                    with col_who:
                        st.markdown('<p class="section-label">Who Is Impacted</p>', unsafe_allow_html=True)
                        for entity in card["impacted_entities"]:
                            st.markdown(f"- {entity}")
                    with col_date:
                        st.markdown('<p class="section-label">Effective Date / Deadline</p>', unsafe_allow_html=True)
                        for d in card["effective_dates"]:
                            st.markdown(f"- {d}")
                        if card["financial_figures"]:
                            st.markdown('<p class="section-label" style="margin-top:10px">Financial Figures</p>', unsafe_allow_html=True)
                            for fig in card["financial_figures"]:
                                st.markdown(f"- {fig}")

                    st.markdown('<hr class="card-divider">', unsafe_allow_html=True)

                    col_summary, col_checklist = st.columns(2)
                    with col_summary:
                        st.markdown('<p class="section-label">Summary</p>', unsafe_allow_html=True)
                        for bullet in card["summary_bullets"]:
                            st.markdown(f"- {bullet}")
                    with col_checklist:
                        st.markdown('<p class="section-label">What To Do Now</p>', unsafe_allow_html=True)
                        for item in card["checklist"]:
                            st.markdown(f"- {item}")

                    st.markdown('<hr class="card-divider">', unsafe_allow_html=True)
                    st.markdown(f"[View Full CMS Release]({card['url']})")
                    st.markdown('</div>', unsafe_allow_html=True)

            except Exception as e:
                st.warning(f"Could not render card: {card.get('title', 'Unknown')} - {e}")
                continue