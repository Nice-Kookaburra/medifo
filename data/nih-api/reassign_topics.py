import argparse
import json
import re
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent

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

        if title_matches > 0:
            topics.append(supplement)

    if len(topics) == 0:
        for supplement in SUPPORTED_SUPPLEMENTS:
            pattern = (
                r"(?<!\w)"
                + re.escape(supplement)
                + r"(?!\w)"
            )

            text_matches = len(
                re.findall(pattern, text, re.IGNORECASE)
            )

            if text_matches >= 5:
                topics.append(supplement)

    return sorted(topics)

def main():
    parser = argparse.ArgumentParser(description="Reassign supplement topics in a cleaned NIH dataset.")
    parser.add_argument("--input", type=Path, default=DATA_DIR / "nih_supplements_cleaned.json")
    parser.add_argument("--output", type=Path, default=DATA_DIR / "nih_supplements_retopic.json")
    args = parser.parse_args()
    if args.input.resolve() == args.output.resolve():
        parser.error("Input and output paths must differ.")

    # Load the existing dataset
    with args.input.open(encoding="utf-8") as f:
        documents = json.load(f)

    title_count = 0
    text_count = 0
    no_topic_count = 0

    # Update each document's topics
    for document in documents:
        title = document.get("title") or ""
        text = document.get("text") or ""

        topics = extract_topics(title, text)

        # Determine where the topics were found
        title_topics = extract_topics(title, "")

        if title_topics:
            title_count += 1
        elif topics:
            text_count += 1
        else:
            no_topic_count += 1

        document["topic"] = topics

    # Save the updated dataset
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as f:
        json.dump(documents, f, indent=2, ensure_ascii=False)

    print(f"Total documents: {len(documents)}")
    print(f"Topics found in title: {title_count}")
    print(f"Topics found in text: {text_count}")
    print(f"No topics found: {no_topic_count}")
    print(f"Saved to: {args.output}")

if __name__ == "__main__":
    main()
