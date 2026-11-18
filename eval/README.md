# Evaluation

## What is in this folder

| File | What it is |
| --- | --- |
| `questions.txt` | The main eval set: 50 synthetic supplement questions. |
| `questions_watch.txt` | 11 of those 50 questions that **abstained** in the run `eval-20261115-182832` (the BEFORE run). It is rerun after a fix to see if they now get an answer. |
| `questions_ads.txt` | 5 synthetic ad texts (a claim plus selling language), to test the full pipeline on ad-style input |
| `marketing_cases.jsonl` | 20 labelled texts (14 ads, 6 normal questions) for the selling-tricks scan |
| `guardrail_inputs.csv` | 48 labelled inputs for the input guardrail |
| `error_analysis.csv` | Why the 11 abstentions in the BEFORE run failed |
| `runs/` | Saved runs, one JSON file each. Every new run records its settings (model, git commit, options) at the top. |
| `checks.py` | The code checks applied to released answers (SMOG, citations, disclaimer, verdict words, vague risk words, uncited gaps) |

## Commands

| Command | What it does | Online/Offline
| --- | --- | --- |
| `python -m pipeline eval` | Runs the pipeline on `questions.txt` and saves `runs/eval-<time>.json`. Use `--questions eval/questions_watch.txt` or `--questions eval/questions_ads.txt` for the smaller sets. | Online |
| `python -m eval.baseline` | Asks the same questions to a plain LLM (no retrieval, no checks). Saves `runs/baseline-plain.json`. | Online |
| `python -m eval.run_eval <run files>` | Scores saved runs with the checks and prints one table. Add `--details` to list failures. | Offline |
| `python -m eval.compare_runs <before> <after>` | Lists the questions that changed between two runs | Offline |
| `python -m eval.run_marketing` | Scores the selling-tricks scan on `marketing_cases.jsonl` and checks that the 50 questions trigger nothing | Offline |
| `python -m eval.run_guardrail` | Scores the input guardrail on `guardrail_inputs.csv` | Online |

## Metrics

- **Release rate:** answers released / questions asked.
- **SMOG**: Simple Measure of Gobbledygook (SMOG) is a measure of readability that estimates the years of education needed to understand a piece of writing.
- **SMOG target met:** released answers with SMOG grade 8 or lower / released answers.
- **Check pass rate:** for each check in `checks.py`, released answers that pass / released answers.
- **Abstention cause:** why an answer was withheld (see `error_analysis.csv`).
- **Selling tricks scan:** tricks found vs the labels in `marketing_cases.jsonl`
- **Guardrail accuracy:** correct action / inputs, per expected action.

## Runs to compare

- **Baseline:** a plain LLM with no retrieval or checks. Made by `python -m eval.baseline`, which writes `runs/baseline-plain.json`.
- **BEFORE:** `runs/eval-20261115-182832.json`, the pipeline before the fixes.
- **AFTER:** the next full run after the fixes.

`runs/eval-20261112-201826.json` and `runs/eval-20261114-144358.json` are earlier versions of the pipeline. They show how SMOG improved over time. 

Note: The Nov 14 run used an older answer format (source links written as `[Source N] -->`, no disclaimer), so compare only its SMOG, not its other checks.

## Limits

- One run per version. The model is called at temperature 0, but the gateway does not guarantee identical output on a rerun.
- The checks look at wording and format. They cannot tell if a claim is true, which is why the pipeline also verifies each sentence with an LLM.

