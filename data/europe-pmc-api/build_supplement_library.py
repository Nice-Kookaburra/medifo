import argparse
import json
import re
import time
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

API_URL = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"

SUPPLEMENTS = {
    "vitamins": [
        "vitamin A", "vitamin B12", "vitamin C",
        "vitamin D", "vitamin E", "vitamin K",
        "folic acid", "biotin", "niacin"
    ],
    "minerals": [
        "magnesium", "zinc", "iron", "calcium",
        "selenium", "potassium", "iodine"
    ],
    "sports": [
        "creatine", "whey protein", "beta-alanine",
        "citrulline", "BCAA", "caffeine"
    ],
    "herbal": [
        "ashwagandha", "ginseng", "turmeric",
        "echinacea", "ginkgo biloba", "berberine"
    ],
    "fatty_acids": [
        "omega-3", "fish oil", "EPA", "DHA"
    ],
    "probiotics": [
        "probiotics", "prebiotics", "Lactobacillus",
        "Bifidobacterium"
    ],
    "other": [
        "collagen", "glucosamine", "coenzyme Q10",
        "melatonin", "N-acetylcysteine",
        "L-theanine"
    ]
}

OUTPUT = Path(__file__).resolve().parent / "supplement_documents_v2.json"


def clean_text(text):
    text = re.sub(r"<[^>]+>", " ", text or "")
    return re.sub(r"\s+", " ", text).strip()


def get_resilient_session():
    """Creates a requests session that automatically retries on network drops."""
    session = requests.Session()
    
    # Crucial Fix: Set fake browser headers to prevent EBI's firewall from sending HTML error loops
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*"
    })
    
    retries = Retry(
        total=5,
        backoff_factor=3,  # Wait times: 3s, 6s, 12s, 24s...
        status_forcelist=[429, 500, 502, 503, 504],
        raise_on_status=False
    )
    
    adapter = HTTPAdapter(max_retries=retries)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


session = get_resilient_session()


def fetch_articles(supplement, limit=30):
    # Strip manual quotes/operators from the parameter to prevent server choking
    # Europe PMC implicitly treats multiple spaced terms as an accurate phrase search
    query = (
        f'(TITLE_ABS:"{supplement}") '
        'AND (TITLE_ABS:supplementation OR TITLE_ABS:"dietary supplement") '
        'AND HAS_ABSTRACT:Y '
        'AND LANG:eng'
    )

    params = {
        "query": query,
        "format": "json",
        "resultType": "core",
        "pageSize": limit,
        "synonym": "true",          # Leverages Europe PMC's internal mapping dictionary
        "synonym_abstract": "true"  # Automatically enforces articles containing abstracts
    }

    response = session.get(
        API_URL,
        params=params,
        timeout=60
    )
    response.raise_for_status()

    if not response.text or not response.text.strip():
        return []

    try:
        data = response.json()
    except (json.JSONDecodeError, ValueError):
        return []

    results_container = data.get("resultList") or {}
    return results_container.get("result") or []

def main():
    parser = argparse.ArgumentParser(description="Build the Europe PMC supplement corpus.")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()

    documents_by_id = {}

    for category, supplements_list in SUPPLEMENTS.items():
        for supplement in supplements_list:
            print(f"Fetching: {supplement}")

            try:
                articles = fetch_articles(supplement)

                for article in articles:
                    title = clean_text(article.get("title"))
                    abstract = clean_text(article.get("abstractText"))

                    if len(abstract) < 100:
                        continue

                    # Check article relevance
                    combined_text = f"{title} {abstract}".lower()
                    pattern = (
                        r"(?<!\w)"
                        + re.escape(supplement.lower())
                        + r"(?!\w)"
                    )

                    if not re.search(pattern, combined_text):
                        continue

                    # Identify the article
                    source_id = article.get("id")
                    source_db = article.get("source")

                    if not source_id or not source_db:
                        continue

                    identifier = article.get("doi") or f"{source_db}:{source_id}"

                    # Existing article: add the supplement topic
                    if identifier in documents_by_id:
                        topics = documents_by_id[identifier]["topic"]

                        if supplement not in topics:
                            topics.append(supplement)

                        continue

                    # New article: store it once
                    documents_by_id[identifier] = {
                        "id": identifier,
                        "title": title,
                        "source": "Europe PMC",
                        "url": f"https://europepmc.org/article/{source_db}/{source_id}",
                        "topic": [supplement],
                        "text": abstract
                    }

                time.sleep(1.0)

            except requests.RequestException as error:
                print(f"Failed: {supplement}: {error}")

    # Convert dictionary to list
    documents = list(documents_by_id.values())

    # Save dataset
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(documents, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    print(f"Saved {len(documents)} unique articles to {args.output}")


if __name__ == "__main__":
    main()
