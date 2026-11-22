# Data sources and preparation

## Datasets used by Supplifo

| Source | Dataset | Use |
| --- | --- | --- |
| [Europe PMC search API](https://www.ebi.ac.uk/europepmc/webservices/rest/search) | [europe-pmc-api/supplement_documents_v2.json](europe-pmc-api/supplement_documents_v2.json) | 1,137 article abstracts for evidence retrieval. |
| [NIH Office of Dietary Supplements fact sheet API](https://ods.od.nih.gov/api/) | [nih-api/nih_supplements_retopic.json](nih-api/nih_supplements_retopic.json) | 82 fact sheets for evidence retrieval. |
| Labelled examples maintained in this repository | [guardrail_1/inputs.csv](guardrail_1/inputs.csv) | 48 inputs for the [input guardrail evaluator](../guardrails/eval_input.py). |

The retrieval datasets are configured in [pipeline/config.py](../pipeline/config.py).
The NIH preparation inputs are also checked in. [supplement_documents.json](nih-api/supplement_documents.json)
contains 2,851 source passages, and [nih_supplements_cleaned.json](nih-api/nih_supplements_cleaned.json)
contains the 82 cleaned fact sheets used for topic assignment.

## Reproduce the NIH dataset offline

Run these commands from the repository root using the Python environment for this project.
The cleaning step uses Beautiful Soup 4.15.0. The commands write all outputs to
`.cache/data-prep/` so you can compare them with the checked-in snapshots.

```sh
python -m pip install beautifulsoup4==4.15.0
python data/nih-api/combine_nih_documents.py --input data/nih-api/supplement_documents.json --output .cache/data-prep/nih_combined.json
python data/nih-api/clean_dataset.py --input .cache/data-prep/nih_combined.json --output .cache/data-prep/nih_supplements_cleaned.json
python data/nih-api/reassign_topics.py --input .cache/data-prep/nih_supplements_cleaned.json --output .cache/data-prep/nih_supplements_retopic.json
```

1. **Combine passages.** Group by source, normalized URL, and title with the segment suffix removed. Join each fact sheet's passages in input order.
2. **Clean the text.** Decode HTML entities, remove markup and script/style content, and normalize whitespace while preserving heading, paragraph, list, and table boundaries. The script prints the record and character counts. Use `--report PATH` to save those counts.
3. **Assign topics.** Match supported supplement names in the title first. If the title yields no matches, use names found at least five times in the body. Topics are sorted and stored as a JSON list.

The checked-in source should produce 82 combined records, 82 cleaned records with zero
empty text fields, and 82 records after topic assignment. Compare the generated files with
the checked-in snapshots using parsed JSON so line endings do not affect the comparison.
For example, verify the final output with this command.

```sh
python -c "import json; from pathlib import Path; paths = ('.cache/data-prep/nih_supplements_retopic.json', 'data/nih-api/nih_supplements_retopic.json'); generated, checked_in = (json.loads(Path(p).read_text(encoding='utf-8')) for p in paths); assert generated == checked_in, 'NIH dataset differs'; print('NIH dataset matches')"
```

## Refresh from the live sources

Run from the repository root. The API results can change over time, so review the output
and any fetch errors before promoting the new files.

**Europe PMC.** The builder searches for English-language supplement articles with abstracts
and requests up to 30 results per supplement. It removes markup, normalizes whitespace,
drops abstracts under 100 characters, and requires the supplement name in the title or
abstract. Records are deduplicated by DOI when available or by source and article ID.
Matches from multiple searches contribute to the same record's topic list.

```sh
python -m pip install requests
python data/europe-pmc-api/build_supplement_library.py --output .cache/data-prep/supplement_documents_v2.json
```

**NIH ODS.** The builder discovers English-language fact sheet XML links, extracts text,
splits it into passages, and removes duplicate passages. It writes the raw input for the
three-step NIH preparation above.

```sh
python -m pip install beautifulsoup4==4.15.0 playwright
python -m playwright install chromium
python data/nih-api/build_supplement_library.py --output .cache/data-prep/nih_raw.json
```

To prepare the fresh NIH scrape, run the three NIH commands above with
`.cache/data-prep/nih_raw.json` as the first command's input. After review, copy the scratch
outputs over their corresponding checked-in datasets, including the raw NIH scrape and
the cleaned NIH snapshot when refreshing NIH. In the configured pipeline environment, run
`python -m pipeline index --rebuild` to update the retrieval index.

## Input guardrail evaluation

The labelled CSV is edited directly. Each row supplies an ID, an input, its expected action,
and notes. For `sanitize` rows, fill in `expected_clean_text` with the exact expected output.
Run the evaluator from the repository root in the configured project environment.

```sh
python -m guardrails.eval_input
```
