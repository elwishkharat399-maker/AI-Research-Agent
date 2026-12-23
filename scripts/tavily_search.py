"""Tavily Search & Content Extraction Script.

Directly tests Tavily API search, domain filtering, and content extraction
for the AI Research Agent.
"""
from pathlib import Path
import argparse
import json
import os
import sys
import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv(ROOT / '.env')


def get_tavily_key():
    """Retrieve Tavily API key from .env or environment."""
    key = os.getenv("TAVILY_API_KEY", "").strip()
    if not key or key.startswith("your_") or key == "your_tavily_key":
        print("\n[ERROR] TAVILY_API_KEY is missing or invalid in .env.", file=sys.stderr)
        print("Get your free API key at: https://tavily.com\n", file=sys.stderr)
        sys.exit(1)
    return key


def search_tavily(
    query: str,
    search_depth: str = "basic",
    max_results: int = 5,
    include_domains: list[str] | None = None,
    include_raw_content: bool = False,
    include_answer: bool = True
):
    """Execute a search query through Tavily API."""
    key = get_tavily_key()
    url = "https://api.tavily.com/search"

    payload = {
        "query": query,
        "search_depth": search_depth,
        "max_results": max_results,
        "include_answer": include_answer,
        "include_raw_content": include_raw_content,
    }
    if include_domains:
        payload["include_domains"] = include_domains

    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json"
    }

    print(f"Connecting to Tavily Search API (depth='{search_depth}', max_results={max_results})...")
    if include_domains:
        print(f"Restricted to domains: {', '.join(include_domains)}")

    try:
        response = requests.post(url, headers=headers, json=payload, timeout=30)
        response.raise_for_status()
        data = response.json()
        return data
    except requests.exceptions.HTTPError as exc:
        status = exc.response.status_code if exc.response is not None else "Unknown"
        text = exc.response.text if exc.response is not None else str(exc)
        print(f"\n[HTTP {status} Error from Tavily]: {text}", file=sys.stderr)
        sys.exit(1)
    except requests.exceptions.RequestException as exc:
        print(f"\n[Connection Error]: {exc}", file=sys.stderr)
        sys.exit(1)


def extract_url_content(urls: list[str]):
    """Extract raw article text from given URLs using Tavily extract endpoint."""
    key = get_tavily_key()
    url = "https://api.tavily.com/extract"

    payload = {"urls": urls}
    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json"
    }

    print(f"Extracting article text for {len(urls)} URL(s)...")
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=40)
        response.raise_for_status()
        return response.json().get("results", [])
    except requests.exceptions.RequestException as exc:
        print(f"\n[Extraction Error]: {exc}", file=sys.stderr)
        sys.exit(1)


def display_results(data: dict, show_raw: bool = False):
    """Format and print Tavily search results."""
    # 1. Direct answer if available
    answer = data.get("answer")
    if answer:
        print("\n" + "=" * 65)
        print("Tavily AI Direct Answer:")
        print("=" * 65)
        print(answer)

    # 2. Search results
    results = data.get("results", [])
    print("\n" + "=" * 65)
    print(f"Found {len(results)} Search Results:")
    print("=" * 65)

    for i, item in enumerate(results, 1):
        title = item.get("title", "No Title")
        url = item.get("url", "")
        score = item.get("score", 0.0)
        snippet = item.get("content", "")

        print(f"\n[{i}] {title}")
        print(f"    URL:   {url}")
        print(f"    Score: {score:.4f}")
        print(f"    Snippet: {snippet}")

        if show_raw and item.get("raw_content"):
            raw = item["raw_content"][:400].replace("\n", " ")
            print(f"    Raw Excerpt: {raw}...")


def main():
    parser = argparse.ArgumentParser(description="Tavily API Search and Extraction Script")
    parser.add_argument("--query", "-q", type=str, help="Search query to run on Tavily")
    parser.add_argument("--depth", "-d", choices=["basic", "advanced"], default="basic", help="Search depth (basic or advanced)")
    parser.add_argument("--max-results", "-n", type=int, default=5, help="Maximum number of results (default: 5)")
    parser.add_argument("--domains", type=str, help="Comma-separated domains to restrict search (e.g. 'arxiv.org,nature.com')")
    parser.add_argument("--raw", action="store_true", help="Display raw scraped page excerpts")
    parser.add_argument("--extract-url", "-e", type=str, help="Directly extract text content from a given URL")
    args = parser.parse_args()

    if args.extract_url:
        results = extract_url_content([args.extract_url])
        for res in results:
            print(f"\nURL: {res.get('url')}")
            raw = res.get("raw_content", "")
            print("Extracted Content:")
            print(raw[:1500] + ("..." if len(raw) > 1500 else ""))
        return

    query = args.query
    if not query:
        query = "Latest developments in agentic AI and LLM multi-agent systems"
        print(f"No query provided. Running default sample search: '{query}'\n")

    domains = [d.strip() for d in args.domains.split(",")] if args.domains else None

    data = search_tavily(
        query=query,
        search_depth=args.depth,
        max_results=args.max_results,
        include_domains=domains,
        include_raw_content=args.raw
    )

    display_results(data, show_raw=args.raw)


if __name__ == "__main__":
    main()
