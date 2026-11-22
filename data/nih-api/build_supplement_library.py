
"""
Build a source-linked supplement RAG library using the official NIH ODS API.

Usage:
    pip install playwright beautifulsoup4
    playwright install chromium
    python build_supplement_library.py --target 300
"""
import argparse
import json
import random
import re
import time
from pathlib import Path
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

API_URL = "https://ods.od.nih.gov/api/"
OUTPUT = Path(__file__).resolve().parent / "supplement_documents.json"


# NEW: Use the same supplement names as your Europe PMC dataset.
# Add any remaining supplements from your Europe PMC script.

SUPPORTED_SUPPLEMENTS = {
    # Vitamins
    "vitamin a",
    "vitamin b1",
    "vitamin b2",
    "vitamin b3",
    "vitamin b5",
    "vitamin b6",
    "vitamin b7",
    "vitamin b9",
    "vitamin b12",
    "vitamin c",
    "vitamin d",
    "vitamin e",
    "vitamin k",
    "thiamin",
    "riboflavin",
    "niacin",
    "pantothenic acid",
    "biotin",
    "folate",
    "folic acid",
    "beta-carotene",

    # Minerals
    "boron",
    "calcium",
    "chromium",
    "copper",
    "fluoride",
    "iodine",
    "iron",
    "magnesium",
    "manganese",
    "molybdenum",
    "phosphorus",
    "potassium",
    "selenium",
    "zinc",

    # Amino acids and performance ingredients
    "arginine",
    "l-arginine",
    "beta-alanine",
    "betaine",
    "branched-chain amino acids",
    "carnitine",
    "citrulline",
    "creatine",
    "glutamine",
    "isoleucine",
    "leucine",
    "l-tryptophan",
    "protein",
    "ribose",
    "sodium bicarbonate",
    "valine",
    "whey protein",
    "hmb",
    "ketones",

    # Fatty acids and oils
    "cod liver oil",
    "conjugated linoleic acid",
    "evening primrose oil",
    "fish oil",
    "flaxseed",
    "omega-3",
    "omega-6",
    "omega-7",

    # Herbs and botanicals
    "acai",
    "alfalfa",
    "aloe vera",
    "andrographis",
    "ashwagandha",
    "astragalus",
    "bacopa monnieri",
    "berberine",
    "bilberry",
    "bitter melon",
    "bitter orange",
    "black cohosh",
    "blessed thistle",
    "blueberry",
    "bromelain",
    "butterbur",
    "calendula",
    "cascara sagrada",
    "cat's claw",
    "chamomile",
    "chasteberry",
    "cinnamon",
    "clove",
    "cranberry",
    "dandelion",
    "dong quai",
    "echinacea",
    "elderberry",
    "eleuthero",
    "ephedra",
    "eucalyptus",
    "fenugreek",
    "feverfew",
    "garcinia cambogia",
    "garlic",
    "ginger",
    "ginkgo",
    "ginseng",
    "goji",
    "goldenseal",
    "grape seed extract",
    "green tea",
    "hoodia",
    "hops",
    "horny goat weed",
    "horse chestnut",
    "horsetail",
    "kava",
    "lavender",
    "licorice root",
    "maca",
    "mangosteen",
    "maritime pine",
    "milk thistle",
    "mistletoe",
    "noni",
    "olive",
    "oregano",
    "papaya",
    "passionflower",
    "pau d'arco",
    "peppermint oil",
    "pomegranate",
    "red clover",
    "rhodiola",
    "rose hip",
    "sage",
    "saw palmetto",
    "sea moss",
    "senna",
    "slippery elm",
    "soy",
    "spearmint",
    "st. john's wort",
    "thunder god vine",
    "tribulus",
    "turmeric",
    "valerian",
    "white mulberry leaf",
    "wild yam",

    # Other supplements and compounds
    "5-htp",
    "activated charcoal",
    "apple cider vinegar",
    "bee pollen",
    "blue-green algae",
    "caffeine",
    "capsaicin",
    "capsaicinoids",
    "chitosan",
    "choline",
    "chondroitin",
    "coenzyme q10",
    "collagen",
    "deer velvet",
    "dhea",
    "diatomaceous earth",
    "gelatin",
    "glucomannan",
    "glucosamine",
    "grape",
    "grapefruit",
    "green coffee beans",
    "huperzine a",
    "lutein",
    "lycopene",
    "melatonin",
    "methylsulfonylmethane",
    "mushrooms",
    "n-acetylcysteine",
    "nitric oxide",
    "probiotics",
    "propolis",
    "psyllium",
    "quercetin",
    "raspberry ketones",
    "resveratrol",
    "s-adenosyl-l-methionine",
    "saccharomyces boulardii",
}



def clean(s):
    return re.sub(r"\s+", " ", s).strip()


# NEW: Extract supplement topics from the title and document text.
def extract_topics(title, text):
    topics = []

    for supplement in SUPPORTED_SUPPLEMENTS:
        pattern = (
            r"(?<!\w)"
            + re.escape(supplement)
            + r"(?!\w)"
        )

        title_matches = len(
            re.findall(pattern, title, re.IGNORECASE)
        )

        text_matches = len(
            re.findall(pattern, text, re.IGNORECASE)
        )

        if title_matches > 0 or text_matches >= 4:
            topics.append(supplement)

    return sorted(topics)


def get_html_with_page(page, url, retries=3, backoff=10):
    """Reuses a single browser context to fetch content safely past WAF layers."""
    for attempt in range(retries):
        try:
            page.set_extra_http_headers({
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9",
            })
            response = page.goto(url, wait_until="domcontentloaded", timeout=45000)

            if response and (response.status == 429 or response.status == 403):
                print(f"Firewall flag ({response.status}). Cooling down for {backoff}s...")
                time.sleep(backoff)
                continue

            if not response or response.status != 200:
                raise RuntimeError(
                    f"HTTP Status: {response.status if response else 'No Response'}"
                )

            return BeautifulSoup(page.content(), "html.parser")

        except Exception as e:
            if attempt == retries - 1:
                raise e
            time.sleep(3)

    raise RuntimeError(f"Failed to fetch {url} after retries.")


def discover_english_fact_sheets(page):
    """Parses the API landing index page for XML source payloads."""
    print(f"Connecting to API index: {API_URL}")
    soup = get_html_with_page(page, API_URL)
    sources = []

    for item in soup.select("li"):
        xml_link = item.find("a", string="XML")
        if xml_link is None:
            continue

        title = clean(item.get_text(" ", strip=True).split("—")[0])
        target_url = urljoin(API_URL, xml_link["href"])

        # Comprehensive evaluation filter for Spanish translations,
        # keywords, and path segments.
        
        is_spanish = (
            re.search(
                r"espa[nñ]ol|suplementos|dietéticos|dieteticos|"
                r"probióticos|ácido pantoténico|consumidor",
                title,
                re.I
            )
            or re.search(
                r"[¿¡]|\b(para|del|las|los|con|una|este|útil|sueño)\b",
                title,
                re.I
            )
            or "/es/" in target_url.lower()
            or "espanol" in target_url.lower()
        )


        if is_spanish:
            continue

        sources.append({
            "title": title,
            "url": target_url
        })

    # Clear duplicate definitions.
    unique_sources = list({s["url"]: s for s in sources}.values())
    print(f"Discovered {len(unique_sources)} clean English API targets.")
    return unique_sources


def split_passages(text, max_words=300, min_words=75):
    """Preserves clean paragraph boundaries for high-performance RAG context vectors."""
    paragraphs = [x.strip() for x in text.splitlines() if x.strip()]
    output, batch, words = [], [], 0

    for paragraph in paragraphs:
        pw = paragraph.split()

        if len(pw) > max_words:
            if batch:
                output.append("\n".join(batch))
                batch, words = [], 0

            for start in range(0, len(pw), max_words):
                output.append(" ".join(pw[start:start + max_words]))
            continue

        if words + len(pw) > max_words and batch:
            output.append("\n".join(batch))
            batch, words = [], 0

        batch.append(paragraph)
        words += len(pw)

    if batch:
        output.append("\n".join(batch))

    if len(output) > 1 and len(output[-1].split()) < min_words:
        output[-2] += "\n" + output.pop()

    return [p for p in output if len(p.split()) >= min_words]


def build_library(page, target_count, delay_base):
    sources = discover_english_fact_sheets(page)
    documents = []
    seen_text = set()

    for index, source in enumerate(sources, start=1):
        if target_count is not None and len(documents) >= target_count:
            break

        try:
            # The API streams structured XML sheets.
            soup = get_html_with_page(page, source["url"])

            # Wipe away metadata tags to keep text clean.
            for element in soup(["script", "style", "header", "footer"]):
                element.decompose()

            raw_text = soup.get_text("\n", strip=True)

            if len(raw_text.split()) < 100:
                continue

            # CHANGED: Extract topics from title and full document text.
            topics = extract_topics(source["title"], raw_text)

            passages = split_passages(raw_text)

            for part_idx, passage in enumerate(passages, start=1):
                fingerprint = clean(passage).lower()

                if fingerprint in seen_text:
                    continue

                seen_text.add(fingerprint)

                documents.append({
                    "id": f"supplement_{len(documents)+1:05d}",
                    "title": f"{source['title']} — segment {part_idx}",
                    "source": "NIH Office of Dietary Supplements",
                    "url": source["url"],
                    "topic": topics,
                    "text": passage
                })

            print(
                f"[{index}/{len(sources)}] "
                f"Chunked successfully: {source['title']} "
                f"| Topics: {topics}"
            )

        except Exception as error:
            print(f"Skipping error entry {source['title']}: {error}")

        # Variable random jitter delay mimics natural browser engagement.
        time.sleep(delay_base + random.uniform(0.5, 2.0))

    return documents


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", type=int, default=None)
    parser.add_argument("--delay", type=float, default=2.0)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/122.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1440, "height": 900}
        )

        # Apply anti-detection scripting.
        context.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', "
            "{ get: () => undefined });"
        )

        single_tab = context.new_page()

        final_docs = build_library(
            single_tab,
            args.target,
            args.delay
        )

        browser.close()

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(final_docs, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print(
        f"\nProcess Complete. Generated {len(final_docs)} "
        f"chunks inside: {args.output}"
    )


if __name__ == "__main__":
    main()
