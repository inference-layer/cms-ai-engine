"""
fetcher.py - Two-stage fetcher
Stage 1: fetch_metadata_only() - fast, titles + URLs only
Stage 2: fetch_full_content(url) - full content for new URLs only
"""

import hashlib
import requests
from bs4 import BeautifulSoup

BASE_URL = "https://www.cms.gov"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}
TIMEOUT = 15


def fetch_metadata_only():
    """
    Fetches article list from CMS newsroom.
    Returns list of {url, title} - no full content fetched.
    """
    metadata = []
    try:
        response = requests.get(
            "https://www.cms.gov/about-cms/contact/newsroom",
            headers=HEADERS,
            timeout=TIMEOUT
        )
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")

        seen = set()
        for link in soup.find_all("a", href=True):
            try:
                href = link["href"]
                if any(x in href for x in [
                    "/newsroom/press-releases/",
                    "/newsroom/fact-sheets/"
                ]):
                    full_url = BASE_URL + href if href.startswith("/") else href
                    if full_url not in seen:
                        seen.add(full_url)
                        metadata.append({
                            "url": full_url,
                            "title": link.get_text(strip=True) or "No Title",
                        })
            except Exception as e:
                print(f"[Fetcher] Error parsing link: {e}")
                continue

    except requests.exceptions.Timeout:
        print("[Fetcher] Timeout fetching CMS newsroom")
    except requests.exceptions.ConnectionError:
        print("[Fetcher] Connection error - check internet connection")
    except requests.exceptions.HTTPError as e:
        print(f"[Fetcher] HTTP error fetching newsroom: {e}")
    except Exception as e:
        print(f"[Fetcher] Unexpected error fetching metadata: {e}")

    return metadata


def fetch_full_content(url):
    """
    Fetches full article body and correct date for a single URL.
    Only called for new articles not already in storage.
    Returns dict or None on failure.
    """
    try:
        response = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")

        # Title
        try:
            title_tag = soup.find("h1")
            title = title_tag.get_text(strip=True) if title_tag else "No Title"
        except Exception:
            title = "No Title"

        # Date
        date = "No Date"
        try:
            create_date = soup.find("span", class_="create-date")
            if create_date:
                date = create_date.get_text(strip=True)
            if date == "No Date":
                date_div = soup.find("div", class_="field--name-field-release-date")
                if date_div:
                    date = date_div.get_text(strip=True)
        except Exception as e:
            print(f"[Fetcher] Date extraction error for {url}: {e}")

        # Body content
        content = ""
        try:
            body_div = soup.find("div", class_="field--name-body")
            if body_div:
                content = " ".join([p.get_text(strip=True) for p in body_div.find_all("p")])
            if not content.strip():
                article_tag = soup.find("article")
                if article_tag:
                    content = " ".join([p.get_text(strip=True) for p in article_tag.find_all("p")])
            if not content.strip():
                main_div = soup.find("div", class_="content") or soup.find("main")
                if main_div:
                    content = " ".join([p.get_text(strip=True) for p in main_div.find_all("p")])
        except Exception as e:
            print(f"[Fetcher] Content extraction error for {url}: {e}")

        if not content.strip():
            print(f"[Fetcher] Empty content for {url}")
            return None

        content_hash = hashlib.md5(content.encode()).hexdigest()

        return {
            "url": url,
            "title": title,
            "published_date": date,
            "content": content,
            "content_hash": content_hash
        }

    except requests.exceptions.Timeout:
        print(f"[Fetcher] Timeout fetching {url}")
    except requests.exceptions.ConnectionError:
        print(f"[Fetcher] Connection error fetching {url}")
    except requests.exceptions.HTTPError as e:
        print(f"[Fetcher] HTTP error for {url}: {e}")
    except Exception as e:
        print(f"[Fetcher] Unexpected error fetching {url}: {e}")

    return None