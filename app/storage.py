"""
storage.py - Persistent Storage Layer
SQLite-based. Prevents duplicates. Never re-summarizes existing articles.
"""

import sqlite3
import json
import os
from datetime import datetime

DB_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cms_articles.db")


def get_connection():
    try:
        return sqlite3.connect(DB_FILE)
    except sqlite3.Error as e:
        print(f"[Storage] DB connection error: {e}")
        raise


def init_db():
    try:
        with get_connection() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS articles (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    url TEXT UNIQUE NOT NULL,
                    title TEXT,
                    published_date TEXT,
                    fetched_at TEXT,
                    content_hash TEXT,
                    category TEXT,
                    impacted_entities TEXT,
                    effective_dates TEXT,
                    financial_figures TEXT,
                    summary_bullets TEXT,
                    checklist TEXT
                )
            """)
            conn.commit()
    except sqlite3.Error as e:
        print(f"[Storage] DB init error: {e}")
        raise


def get_seen_urls():
    try:
        with get_connection() as conn:
            rows = conn.execute("SELECT url FROM articles").fetchall()
        return {row[0] for row in rows}
    except sqlite3.Error as e:
        print(f"[Storage] Error fetching seen URLs: {e}")
        return set()


def article_exists(url):
    try:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT id FROM articles WHERE url = ?", (url,)
            ).fetchone()
        return row is not None
    except sqlite3.Error as e:
        print(f"[Storage] Error checking article existence: {e}")
        return False


def save_article(article):
    try:
        with get_connection() as conn:
            conn.execute("""
                INSERT OR IGNORE INTO articles (
                    url, title, published_date, fetched_at, content_hash,
                    category, impacted_entities, effective_dates,
                    financial_figures, summary_bullets, checklist
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                article["url"],
                article["title"],
                article["published_date"],
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                article.get("content_hash", ""),
                article.get("category", ""),
                json.dumps(article.get("impacted_entities", [])),
                json.dumps(article.get("effective_dates", [])),
                json.dumps(article.get("financial_figures", [])),
                json.dumps(article.get("summary_bullets", [])),
                json.dumps(article.get("checklist", [])),
            ))
            conn.commit()
        return True
    except sqlite3.Error as e:
        print(f"[Storage] Error saving article '{article.get('url')}': {e}")
        return False
    except (KeyError, TypeError) as e:
        print(f"[Storage] Invalid article data: {e}")
        return False


def load_all_articles():
    try:
        with get_connection() as conn:
            rows = conn.execute("""
                SELECT url, title, published_date, fetched_at,
                       category, impacted_entities, effective_dates,
                       financial_figures, summary_bullets, checklist
                FROM articles
                ORDER BY id DESC
            """).fetchall()

        articles = []
        for row in rows:
            try:
                articles.append({
                    "url": row[0],
                    "title": row[1],
                    "published_date": row[2],
                    "fetched_at": row[3],
                    "category": row[4],
                    "impacted_entities": json.loads(row[5] or "[]"),
                    "effective_dates": json.loads(row[6] or "[]"),
                    "financial_figures": json.loads(row[7] or "[]"),
                    "summary_bullets": json.loads(row[8] or "[]"),
                    "checklist": json.loads(row[9] or "[]"),
                })
            except json.JSONDecodeError as e:
                print(f"[Storage] JSON parse error for row {row[0]}: {e}")
                continue
        return articles
    except sqlite3.Error as e:
        print(f"[Storage] Error loading articles: {e}")
        return []


def get_article_count():
    try:
        with get_connection() as conn:
            row = conn.execute("SELECT COUNT(*) FROM articles").fetchone()
        return row[0]
    except sqlite3.Error as e:
        print(f"[Storage] Error counting articles: {e}")
        return 0


def clear_all_articles():
    try:
        with get_connection() as conn:
            conn.execute("DELETE FROM articles")
            conn.commit()
    except sqlite3.Error as e:
        print(f"[Storage] Error clearing articles: {e}")
        raise


try:
    init_db()
except Exception as e:
    print(f"[Storage] Critical: Could not initialize database: {e}")