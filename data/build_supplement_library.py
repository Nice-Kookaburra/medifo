"""
Build a source-linked supplement RAG library from public NIH pages.

Usage:
    pip install playwright beautifulsoup4
    playwright install chromium
    python build_supplement_library.py --target 300 --delay 2.0

Outputs JSON and Python modules with exactly these keys per record:
    id, title, source, url, topic, text
"""
import argparse
import json
import re
import time
from pathlib import Path
from urllib.parse import urljoin, urlparse, urldefrag

from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

SEEDS = [
    "https://ods.od.nih.gov/factsheets/list-all/",
    "https://nih.gov"
]
ALLOWED_HOSTS = {"ods.od.nih.gov", "www.nccih.nih.gov"}


def get_html_with_browser(playwright_context, url):
    """Launches a realistic headless browser frame to evade strict WAF 403 blocks."""
    browser = playwright_context.chromium.launch(headless=True)
    
    context = browser.new_context(
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        viewport={"width": 1280, "height": 800},
        locale="en-US"
    )
    
    page = context.new_page()
    
    page.set_extra_http_headers({
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
        "Upgrade-Insecure-Requests": "1"
    })
    
    print(f"Navigating browser to: {url}")
    response = page.goto(url, wait_until="domcontentloaded", timeout=30000)
    
    if not response or response.status != 200:
        status = response.status if response else "No Response"
        browser.close()
        raise RuntimeError(f"Server rejected connection with HTTP Status: {status}")
        
    html = page.content()
    browser.close()
    return BeautifulSoup(html, "html.parser")


def clean(s):
    return re.sub(r"\s+", " ", s).strip()


def candidates(p):
    urls = {}
    for seed in SEEDS:
        try:
            print(f"Fetching links from seed: {seed}")
            soup = get_html_with_browser(p, seed)
        except Exception as e:
            print(f"CRITICAL: Could not fetch seed {seed} due to: {e}")
            continue

        for a in soup.find_all("a", href=True):
            url, _ = urldefrag(urljoin(seed, a["href"]))
            parsed = urlparse(url)
            
            # FIX: Skip any Spanish translations, paths, or query selectors
            if "/es/" in parsed.path.lower() or "espanol" in parsed.path.lower():
                continue
                
            if parsed.hostname not in ALLOWED_HOSTS:
                continue
            if parsed.hostname == "ods.od.nih.gov":
                ok = "/factsheets/" in parsed.path.lower() and not re.search(r"/list[-/]", parsed.path, re.I)
            else:
                ok = parsed.path.startswith("/health/")
            if not ok:
                continue
            url = parsed._replace(query="", fragment="").geturl()
            label = clean(a.get_text(" ", strip=True))
            
            # Additional visual anchor check to exclude Spanish UI link variants
            if len(label) < 3 or "en español" in label.lower():
                continue
            urls.setdefault(url, label)
    return urls


def article_text(soup):
    for tag in soup(["script", "style", "nav", "footer", "header", "aside", "form", "noscript"]):
        tag.decompose()
    root = (soup.select_one("main") or soup.select_one("article") or
            soup.select_one("#main-content") or soup.body)
    if root is None:
        return ""
    lines = []
    for tag in root.find_all(["h1", "h2", "h3", "p", "li"]):
        if tag.name == "li" and tag.find_parent("li"):
            continue
        line = clean(tag.get_text(" ", strip=True))
        if len(line) < 25 and tag.name not in ("h1", "h2", "h3"):
            continue
        if line and (not lines or line != lines[-1]):
            lines.append(("# " if tag.name.startswith("h") else "") + line)
    return "\n".join(lines)


def split_passages(text, max_words=300, min_words=75):
    paragraphs = [x.strip() for x in text.splitlines() if x.strip()]
    output, batch, words = [], [], 0
    for paragraph in paragraphs:
        pw = paragraph.split()
        if len(pw) > max_words:
            if batch:
                output.append("\n".join(batch)); batch, words = [], 0
            for start in range(0, len(pw), max_words):
                output.append(" ".join(pw[start:start + max_words]))
            continue
        if words + len(pw) > max_words and batch:
            output.append("\n".join(batch)); batch, words = [], 0
        batch.append(paragraph)
        words += len(pw)
    if batch:
        output.append("\n".join(batch))
    if len(output) > 1 and len(output[-1].split()) < min_words:
        output[-2] += "\n" + output.pop()
    return [p for p in output if len(p.split()) >= min_words]


def topic_from_title(title, url):
    path = urlparse(url).path.strip("/").split("/")
    if "factsheets" in path and len(path) > path.index("factsheets") + 1:
        slug = path[path.index("factsheets") + 1]
        slug = re.sub(r"-(consumer|healthprofessional|health-professional)$", "", slug, flags=re.I)
        return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", slug).replace("-", " ").lower()
    return re.sub(r"[^a-z0-9 ]", "", title.lower()).strip()[:80]


def build(p, target, delay):
    discovered = candidates(p)
    print(f"Discovered {len(discovered)} candidate pages")
    documents, seen_text, succeeded, failed = [], set(), 0, 0
    
    for idx, (url, label) in enumerate(discovered.items(), 1):
        try:
            soup = get_html_with_browser(p, url)
            title = clean(soup.title.get_text(" ", strip=True)) if soup.title else label
            text = article_text(soup)
            if len(text.split()) < 100:
                continue
            topic = topic_from_title(label, url)
            source = "NIH Office of Dietary Supplements" if "ods.od.nih.gov" in url else "NIH NCCIH"
            passages = split_passages(text)
            count = 0
            for part_index, passage in enumerate(passages, 1):
                fingerprint = clean(passage).lower()
                if fingerprint in seen_text:
                    continue
                seen_text.add(fingerprint)
                documents.append({
                    "id": f"supplement_{len(documents)+1:05d}",
                    "title": f"{title} — passage {part_index}",
                    "source": source,
                    "url": url,
                    "topic": topic,
                    "text": passage,
                })
                count += 1
            if count:
                succeeded += 1
            if succeeded % 10 == 0 and count:
                print(f"Pages successfully processed: {succeeded}, entries generated: {len(documents)}")
            if len(documents) >= target:
                break
        except Exception as exc:
            failed += 1
            print(f"Skipping {url}: {exc}")
        finally:
            # FIX: Restored correct method layout structure for structural script execution pacing
            time.sleep(delay)
            
    return documents, {"candidate_urls": len(discovered), "pages_used": succeeded,
                       "pages_failed": failed, "entries": len(documents),
                       "distinct_topics": len(set(d["topic"] for d in documents)),
                       "source_urls": len(set(d["url"] for d in documents))}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", type=int, default=300)
    parser.add_argument("--delay", type=float, default=2.0) # Configured default delay window to 2 seconds
    parser.add_argument("--output", default="supplement_documents.json")
    args = parser.parse_args()
    
    with sync_playwright() as p:
        docs, summary = build(p, args.target, args.delay)
        
    output = Path(args.output)
    output.write_text(json.dumps(docs, ensure_ascii=False, indent=2), encoding="utf-8")
    output.with_suffix(".py").write_text(
        "# Auto-generated source-linked supplement passages.\n" +
        "documents = " + repr(docs) + "\n", encoding="utf-8")
    output.with_name("supplement_manifest.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8")
    
    print(json.dumps(summary, indent=2))
    if len(docs) < args.target:
        print(f"WARNING: target {args.target} not met; only {len(docs)} verified passages collected.")


if __name__ == "__main__":
    main()
