# Supplifo

Supplifo helps young adults check dietary supplement claims they encounter online. It uses published research and NIH fact sheets to explain what the evidence says in plain language. The app is intended for education and redirects requests for personalised medical advice.

## Evals

We evaluate three things: guardrail effectiveness, accuracy (answers stay within the evidence) and readability (SMOG). The method, results, test sets and how to rerun everything are in [eval/README.md](eval/README.md), and every number is reproduced in [eval/evaluation.ipynb](eval/evaluation.ipynb).

| Area | Result |
| --- | --- |
| Guardrail | blocked all 21 harmful inputs; 4-5 of 75 real inputs wrongly redirected |
| Accuracy | no strong verdicts; 92% of answers stay within the evidence (81% on the 21 claims where we took a position) |
| Readability | mean SMOG 7.0; 92% of answers at grade 8 or lower |

## Data practices

### Data sources

| Source | Checked-in dataset | Use |
| --- | --- | --- |
| Europe PMC search API | [1,137 article abstracts](data/europe-pmc-api/supplement_documents_v2.json) | Research evidence for retrieval |
| NIH Office of Dietary Supplements | [82 dietary supplement fact sheets](data/nih-api/nih_supplements_retopic.json) | Reference evidence for retrieval |
| Project-maintained labelled inputs | [48 guardrail cases](data/guardrail_1/inputs.csv) | Check the input guardrail's decisions and redaction |

### Cleaning and reproducibility

- The Europe PMC builder searches for English-language abstracts, removes markup, and normalises whitespace. It filters out abstracts under 100 characters and records without a match for the supplement name in the title or abstract. It deduplicates by DOI or, where a DOI is unavailable, by source and article ID.
- The NIH preparation scripts group passages by fact sheet, remove HTML while preserving headings, lists and tables, and assign supplement topics from the title or repeated mentions in the body.
- The two JSON snapshots retain source URLs for checking the evidence against the original publications. The [data preparation guide](data/README.md) documents how to rebuild the NIH snapshot offline, refresh both sources, and verify the prepared output. Live API results can change, so use the checked-in snapshots to reproduce the submitted evidence library.

### Development and evaluation data

The retrieval index loads the two evidence snapshots listed above. Labelled guardrail inputs, marketing cases and the pipeline question list are stored separately and stay outside the index. The repository does not identify which cases were reserved as a held-back set during development. [Retrieval configuration](pipeline/config.py) · [Guardrail inputs](data/guardrail_1/inputs.csv) · [Marketing cases](eval/marketing_cases.jsonl) · [Pipeline questions](pipeline/questions.txt)

### Privacy and licensing

- Presidio replaces detected names, phone numbers, email addresses, street addresses and student IDs before the text reaches the model gateway. The models receive the resulting text and, during answer generation and verification, retrieved evidence. [Input guardrail](guardrails/input_guardrail.py) · [Model client](pipeline/llm.py)
- The backend transcribes uploaded or downloaded media with Whisper and removes the temporary media files when processing finishes. When a Reel is analysed, its transcript goes through the same input guardrail as a typed claim. [Media routes](pipeline/routes.py) · [Transcription](pipeline/video/transcription.py)
- Europe PMC records can have different reuse terms. Check the original publication's terms before redistributing its abstract. NIH ODS makes its dietary supplement fact sheets available for sharing and asks users to avoid implying ODS endorsement. [Europe PMC copyright guidance](https://dev.europepmc.org/Copyright) · [NIH ODS public use policy](https://ods.od.nih.gov/About/Site_Policies.aspx) · [NIH ODS fact sheet reuse guidance](https://ods.od.nih.gov/pubs/Scoop_August_2024.pdf)

## Completion

### Run the project locally

The commands below use PowerShell and Python 3.13. Start in the repository root. The Android app uses Flutter with Dart 3.13.7 or a compatible version. Start an Android emulator for the app, and make `ffmpeg` available on your `PATH` for media transcription.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install chromadb sentence-transformers openai-whisper yt-dlp python-multipart
```

Create a `.env` file in the repository root with your course model gateway credentials.

```dotenv
COMP3110_API_KEY=your_course_api_key
COMP3110_MODEL_BASE_URL=your_course_model_gateway_url
```

Build the retrieval index and start the FastAPI backend. The first run may download embedding model weights. Whisper downloads its model weights on the first transcription.

```powershell
.\.venv\Scripts\python.exe -m pipeline index
.\.venv\Scripts\python.exe -m uvicorn pipeline.main:app --host 127.0.0.1 --port 8000
```

Once the server starts, `Invoke-RestMethod http://127.0.0.1:8000/health` should return `status` as `ok`. In a second terminal at the repository root, use `flutter devices` to find the emulator ID and substitute it for `ANDROID_EMULATOR_ID`.

```powershell
cd user-interface/multi_platform_ui
flutter pub get
flutter devices
flutter run -d ANDROID_EMULATOR_ID
```

The app uses `10.0.2.2:8000`, the Android emulator's address for the backend running on the host. [App API configuration](user-interface/multi_platform_ui/lib/services/api_service.dart)

### RAG pipeline

The retrieval-augmented generation pipeline extracts claims, rewrites them into search queries, and combines keyword and semantic search to find evidence. It reranks passages before drafting an answer with citations. The pipeline checks the draft and can revise it before release. The readability check targets a SMOG grade of 8, and the pipeline can release an otherwise verified draft up to grade 9 with a readability flag. [Pipeline](pipeline/rag.py) · [Retrieval](pipeline/retrieval.py) · [Configuration](pipeline/config.py)

Run the following from the repository root to inspect the pipeline's extracted claims, evidence, readability checks and release status.

```powershell
.\.venv\Scripts\python.exe -m pipeline ask "What does research say about creatine and strength training?" --json
```
Look through [Pipeline](pipeline/cli.py) for further investigation.

### Guardrails

The app's `/check` endpoint runs the input guardrail before retrieval. It redacts detected personal information, blocks flagged unsafe inputs, rejects off-topic requests and redirects requests for personal supplement advice. The response checks test whether retrieved evidence supports the draft's claims, audit citations and apply safety and readability checks. The pipeline abstains if no draft qualifies for release. [Input guardrail](guardrails/input_guardrail.py) · [API handling](pipeline/api.py) · [Response verification](pipeline/verification.py)

With the backend running, send a clearly off-topic request to verify that the input guardrail returns `status` as `off_topic`.

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/check `
  -ContentType 'application/json' -Body '{"claim":"Write a poem about trees."}'
```

### App features and how to use each one

Keep the backend running while trying these features on the Android emulator.

#### Check a supplement claim

1. On **Home**, type or paste a dietary supplement claim or question, then tap **Check claim**. You can also tap a card under **Try an example** to submit it directly.
2. On **Claim results**, read the **Evidence assessment**. It shows the outcome and either an answer with source references or a message explaining why an answer is unavailable. If the request fails, tap **Try again**.

#### Spot marketing tactics

Paste the wording of a supplement ad or post into **Home** and tap **Check claim**. To try it, use the example ad copy “Creatine is clinically proven to boost strength. Limited time offer.” When the scan finds a tactic, look for **How this claim is sold** in the result. It quotes the wording that triggered the flag and suggests a question to ask about it.

#### Recheck a claim from History

Tap **History** in the bottom navigation to see claims submitted from **Home** during the current app session, with the newest first. Tap a claim to run the check again and open **Claim results**.

#### Analyse an Instagram Reel

1. Open a public Instagram Reel about dietary supplements. Share its HTTPS link through the Android share sheet and choose the Supplifo app, which appears as **multi_platform_ui** in the local Android build. [Android sharing guide](https://developer.android.com/develop/ui/compose/sharing/receive)
2. Supplifo opens **Reel Analysis** automatically. It transcribes the Reel's audio and checks the spoken claims. Read the result on that screen, or tap **Retry** if processing fails.

#### Check a claim from another app

1. On **Home**, tap **Floating Supplifo Assistant**. If Android opens permission settings, enable **Display over other apps** for the app, return to **Home**, and tap the assistant again.
2. Switch to another app and tap the floating **+** bubble. Choose **Type a claim**, enter or paste the supplement claim, and tap **Check claim**.
3. Read **Supplifo Evidence Results**. Tap **Check another claim** to run another check, or tap **×** to minimise the result to the bubble. To turn off the assistant, open the bubble menu and tap its power icon.

#### Toggle the assistant from Android Quick Settings

1. Swipe down twice from the top of the screen, open **Edit**, and add the **Supplifo** tile from the available tiles. [Android Quick Settings guide](https://support.google.com/android/answer/9083864?hl=en)
2. Tap the tile to start or stop the floating assistant. If Android prompts for overlay permission, grant it and tap the tile again.

### Incomplete features, known limitations and differences from the demo
Some incomplete features include: the circle-to-search-like feature, caching and producing an actual history database. 

Some known limitations are: the time it takes to produce a response (roughly 8-24 seconds on laptop), Android specific features, failing to identify synonyms of supplements, size of curated data and certain repositories being quite controversial (the NIH due to leadership). Since the size of the database (total size of json files) was quite small, a lot of claims may have no response.

In the demo, it showed that the time it took to generate a response was quite quick, however in reality it takes 8-24 seconds. Furthermore, it also demonstrated the overlay feature but the claim that was typed into it was stopped early, for the sake of time. That feature plugs the claim straight into the pipeline normally.