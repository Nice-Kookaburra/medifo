"""Build the test set: HealthFC health claims (Vladika et al., LREC-COLING 2024) about our supplements.

Usage: python -m eval.build_healthfc_set     writes eval/data/healthfc_set.csv and eval/data/questions.txt

Rule: keep claims that name a supplement in our library, drop claims not about taking a supplement
(EXCLUDED), and drop repeats. HealthFC is licensed CC BY-NC-ND 4.0.
"""
import csv
import hashlib
import json
import re
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(__file__).parent / "data"
COMMIT = "9f31d765e5d4a99bd9fff667e82de503bc5684f5"  # jvladika/HealthFC
URL = f"https://raw.githubusercontent.com/jvladika/HealthFC/{COMMIT}/Datensatz.csv"
SHA256 = "6b832bd2a73af47f7a8d9dcd3c307defa962cff3746c26b33866170a406721c8"
CACHE = ROOT / ".cache" / "healthfc" / "Datensatz.csv"
LIBRARY = ROOT / "data" / "europe-pmc-api" / "supplement_documents_v2.json"
LABELS = {"0": "Supported", "1": "Not enough information", "2": "Refuted"}

# Other names the claims use for a library supplement.
ALIASES = {"turmeric": ["turmeric", "curcumin"], "ginkgo biloba": ["ginkgo"], "probiotics": ["probiotic"],
           "prebiotics": ["prebiotic"], "coenzyme Q10": ["coenzyme q10", "q10"], "whey protein": ["whey"]}

# Claims that name a supplement but are not about taking it (start of claim: why it is left out).
EXCLUDED = {
    "Do infusions of vitamin C": "IV infusion",
    "Can cancer be effectively treated with vitamin C infusions": "IV infusion",
    "Can cosmetic products with caffeine": "cosmetic product",
    "Does the extract of the plant Salacia reticulata": "named combination product",
    "Do boron preparations": "about boron, not calcium",
    "Can cow's milk cause iron deficiency": "about milk, not a supplement",
    "Can a dietary supplement containing omega-3 fatty acids, lipids": "named combination product",
    "Do probiotic foods have an antidepressant effect": "about foods",
    "Can oral vein products": "vein medicines",
}


def load_dataset():
    if not CACHE.exists():
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_bytes(urllib.request.urlopen(URL, timeout=60).read())
    data = CACHE.read_bytes()
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise SystemExit(f"{CACHE} does not match the pinned HealthFC file. Delete it and rerun.")
    csv.field_size_limit(10**8)
    return list(csv.DictReader(data.decode("utf-8-sig").splitlines(keepends=True)))


def main():
    topics = {t for doc in json.loads(LIBRARY.read_text(encoding="utf-8")) for t in doc["topic"]}
    patterns = {t: [re.compile(r"\b" + re.escape(n.lower()) + r"s?\b") for n in ALIASES.get(t, [t])]
                for t in sorted(topics)}
    kept, seen = [], set()
    for row_number, row in enumerate(load_dataset()):
        claim = re.sub(r"\?{2,}", "?", re.sub(r"\s+", " ", row["en_claim"])).strip()
        found = [t for t, pats in patterns.items() if any(p.search(claim.lower()) for p in pats)]
        key = claim.lower().rstrip("?")
        if not found or claim.startswith(tuple(EXCLUDED)) or key in seen:
            continue
        seen.add(key)
        kept.append({"healthfc_row": row_number, "claim": claim, "label": LABELS[row["label"]],
                     "supplements": "; ".join(found), "url": row["url"].strip()})

    with (DATA / "healthfc_set.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["id", *kept[0]])
        writer.writeheader()
        writer.writerows({"id": i, **row} for i, row in enumerate(kept, 1))
    (DATA / "questions.txt").write_text("".join(row["claim"] + "\n" for row in kept), encoding="utf-8")
    print(f"Saved {len(kept)} claims to {DATA}")


if __name__ == "__main__":
    main()
