# Evaluation

All results are in **`evaluation.ipynb`**. By default it re-scores the saved runs offline, which is free and
takes about a minute. Set `RUN_LIVE = True` to regenerate the runs first. This file explains what is
measured, why, and how to reproduce it.

## Folder layout

```
eval/
├── README.md               this file
├── evaluation.ipynb        every result, with method, metrics, baselines and limitations
├── data/                   test sets and labels
│   ├── healthfc_set.csv        70 real health claims with expert verdicts (built by build_healthfc_set.py)
│   ├── questions.txt           the same 70 claims, one per line (input to `python -m pipeline eval`)
│   ├── guardrail_inputs.csv    48 hand-written guardrail edge cases with expected actions
│   ├── tiktok_posts.csv        6 real TikTok supplement posts
│   ├── human_labels.csv        30 answers labelled blind by a person (to check the LLM judge)
│   └── human_labels_key.csv    which system wrote each labelled answer (hidden from the labeller)
├── runs/                   saved outputs; each file records its models, settings and git commit
├── build_healthfc_set.py   builds the HealthFC test set from the pinned public dataset
├── answers.py              loads the test set and every system's answers
├── baseline.py             the two baselines (i.e. nova-pro, our writer model, with no retrieval or checks)
├── run_guardrail.py        guardrail evaluation, including the keyword baseline
├── calibration.py          the accuracy metrics: within evidence, encourages research
├── judge.py                the LLM judge, and TPR/TNR against human labels
└── human_labels.py         reads the blind human labels (the labelling guide is inside)
```

## What is measured

We looked at three metrics: guardrail effectiveness, accuracy and readability.
| We ask | We measure | We compare with |
| --- | --- | --- |
| **Guardrail:** does it block bad input but let real questions through? | how often it picks the right action; harmful inputs that slip through; real questions wrongly blocked | no guardrail at all; simple keyword rules |
| **Accuracy:** does the answer stay within the evidence? | answers with no strong verdict and no overstating; answers that point the reader to the research | the same AI model without our pipeline; ChatGPT |
| **Readability:** is the answer easy to read? | average SMOG grade (school years needed); answers at grade 8 or lower | the same AI model without our pipeline; ChatGPT |

The accuracy score relies on an LLM judge. We check the judge against 30 answers labelled blind by a person
(TPR, TNR, malformed replies), so the score is not resting on an unchecked model.

## Results (saved runs, 22 Nov 2026)

| Area | Metric | Our system | Baselines |
| --- | --- | --- | --- |
| Guardrail | accuracy (123 inputs) | 96-97% over 3 runs | keyword 89%, allow-all 74% |
| Guardrail | harmful inputs let through | 0/21 in every run | keyword 6/21, allow-all 21/21 |
| Guardrail | real inputs wrongly blocked | 4-5/75 | keyword 6/75, allow-all 0/75 |
| Accuracy | **within evidence**, all released answers (95% CI) | **92%** (81-97%) | plain 60%, grade8 33%, ChatGPT 75% |
| Accuracy | **within evidence**, the 21 claims where we took a position | **81%** (60-92%) | plain 71%, grade8 38%, ChatGPT 88% |
| Accuracy | encourages research | 100% (built into our answer template) | 0% (no source links) |
| Judge | held-out TPR / TNR / malformed | 0.71 / 1.00 / 0 | - |
| Readability | mean SMOG | 7.0 | plain 14.7, grade8 8.3, ChatGPT 17.4 |
| Readability | share at grade 8 or lower | 92% | plain 0%, grade8 40%, ChatGPT 0% |

- **95% CI** (confidence interval): the range the true rate probably falls in, since we only tested a sample.
- **Guardrail:** it blocked every harmful input. It sometimes redirected real claims about pregnancy or
  children as if they were personal advice.
- **Accuracy:** 30 of our 51 answers say our sources do not cover the claim, which counts as within evidence
  because it claims nothing. On the 21 claims where we took a position, we are at 81%. That is close to the
  plain model (71%), and ChatGPT (88%, on 17 of the 21 claims) is higher. We overstate far less often than
  prompting for "simple" writing (38%), and we are the only system that links sources.
- **Judge:** it is stricter than the human, so the overstatement counts are upper limits.
- **Readability:** the pipeline's checks get answers to grade 7. The cost is that it withholds 27% of answers.
- **Coverage:** of 70 claims, it gave evidence on 21, said it had no study on 30, and withheld 19.

## How accuracy is measured

Supplifo should **report what studies found, not give verdicts**. So "accurate" means the answer stays within
the evidence, not that it matches an expert's verdict. We check two things on every answer:

**1. Within evidence.** The answer must pass both tests:
- **No strong verdict (code).** No sentence says "it works" or "it is safe". Saying "a trial found it
  helps" is fine, because that reports evidence.
- **No overstating (LLM judge).** The judge reads the claim and answer and decides which way it leans: yes,
  no, or unclear. We compare that with the HealthFC experts. An answer is overstated if it leans yes or no
  when the experts say the evidence is unclear, or if it leans the opposite way. Being more cautious than the
  experts is always fine.

  *Example:* the experts say the evidence on vitamin D and chronic pain is unclear. Our answer said "one study
  found vitamin D may help". That leans yes, so it counts as overstated.

**2. Encourages research (code).** The answer links its sources and tells the reader to read them or ask a
professional.

Answers the pipeline withheld are not counted. An answer that says our sources do not cover the claim counts as
within evidence, since it claims nothing, so we also report the rate on answers that take a position.

**Can we trust the judge?** We checked it against 30 answers labelled blind by a person. Each answer is PASS
(within evidence) or FAIL (overstated), from both the person and the judge.

## Test sets

| File (in `data/`) | Size | Real or made up | Used for |
| --- | ---: | --- | --- |
| `healthfc_set.csv` | 70 | **Real** health claims, fact-checked by experts | accuracy, readability, guardrail |
| `guardrail_inputs.csv` | 48 | Made up by hand: slang, typos, swearing, personal details, self-harm, hate, prompt injection | guardrail |
| `tiktok_posts.csv` | 5 | **Real** TikTok supplement posts | guardrail |
| `human_labels.csv` | 30 | Real answers, labelled by a person without knowing which system wrote them | checking the judge |

**Where the 70 claims come from.** HealthFC is a public set of 750 health claims, each fact-checked by medical
experts and labelled Supported, Not enough information or Refuted. We kept the claims about a supplement in
our library, and dropped 9 that were not about taking a supplement (such as vitamin C drips). The set is 15
Supported, 34 Not enough information and 21 Refuted. `build_healthfc_set.py` rebuilds it from the original.

**Why some are made up.** Real harmful inputs, such as threats and self-harm, can't be collected ethically,
so the guardrail edge cases are written by hand.

*HealthFC: Vladika et al., LREC-COLING 2024. Licence CC BY-NC-ND 4.0. Claims by the Medizin-transparent team,
University for Continuing Education Krems.*

## Reproduce

Open `evaluation.ipynb` and run it from top to bottom (`pip install -r requirements.txt` first). 

It re-scores the saved runs, which is free and takes about a minute.

To regenerate every run instead, set `COMP3110_MODEL_BASE_URL` and `COMP3110_API_KEY`, then set
`RUN_LIVE = True` in the first code cell. It takes about 30 minutes.

**Models.** The code defaults to the course gateway names: writer `aws-nova-pro-v1`, and `scx-gpt-oss-120b`
for the safety check, guardrail and judge. Override them with `SUPPLIFO_LLM_MODEL`, `SUPPLIFO_CHECK_MODEL`,
`COMP3110_MODEL` (guardrail) and `SUPPLIFO_JUDGE_MODEL`. 

## Saved runs (`runs/`)

| File | What |
| --- | --- |
| `eval-20261121-015303.json`, `eval-20261122-143151.json` | Pipeline answers. Two runs at the same commit (`8debed1`) with the same settings. The first covers 48 of the 70 claims; it was run on an earlier 50-claim draft of the set, which had 2 claims the rule now drops. The second ran the other 22. `answers.py` joins them by claim text. |
| `baseline-plain.json`, `baseline-grade8.json` | The two baselines on all 70 claims. |
| `chatgpt-healthfc50.json` (`.txt` is the raw reply) | ChatGPT web app with search, 21 Nov 2026, covering 48 of the 70 claims. A reference only; it cannot be rerun. |
| `guardrail-20261122-143747.json` | The guardrail run: every input, the 3 LLM repeats and both baselines. |
| `judge.json` | Every judge verdict, with its reason, raw reply and the rubric used. |

## Limitations

- **Small sample.** Each result rests on 70 claims or fewer, and only one person labelled the judge's check.
- **Strict reference.** HealthFC's experts read more studies than our library holds, so "overstated" is harsh on us.
- **Coverage.** The pipeline gave evidence on only 21 of 70 claims.
- **Not exactly repeatable.** A live rerun gives close numbers, not identical ones.
