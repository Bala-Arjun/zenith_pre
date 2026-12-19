# ProofCart

![ProofCart · Offline shopping assistant built with Python, Streamlit, SQLite, MiniLM and ONNX](FULL_CODE/assets/banner.svg)

**ProofCart helps shoppers find products and verify the answers in English and Hinglish.** It searches 5,000 products across 91 product types and 30 policy sections. After a one-time setup, it runs locally on CPU without an API key or GPU.

[Quick start](#quick-start) · [Features](#features) · [Architecture](#architecture) · [Benchmarks](#benchmarks) · [Predictions](submission/R3_predictions.jsonl)

## The Problem with AI Shopping Assistants

A search for `bootcut jeans` could return a real pair of straight-fit jeans at the right price and still get the answer wrong. The Saffron Retail snapshot has 17 straight-fit pairs, 18 skinny-fit pairs and **no bootcut jeans**.

ProofCart tells the shopper that bootcut jeans are missing from the catalogue. When the shopper asks for `skinny jeans`, it shows matching pairs with their selling prices, stock status and product IDs.

![ProofCart declines bootcut jeans, then returns two skinny-fit options with product IDs, prices and stock status](FULL_CODE/assets/fits.png)

## What makes ProofCart different?

**The model helps find products. The catalogue supplies the facts.** A shopper can ask for “something to boil water under 2k” without knowing the term *electric kettle*. ProofCart suggests the category and asks for confirmation. Once the shopper agrees, it searches for kettles priced below ₹2,000.

The local MiniLM encoder can rank matches or suggest a category. It cannot set prices, override a budget or write store policy. Python builds the response from retrieved records, then checks the cited facts before displaying it.

![ProofCart shopping assistant with product browsing, policy shortcuts and English and Hinglish example queries](FULL_CODE/assets/assistant.png)

## Features

ProofCart can handle longer requests with several constraints in one sentence. For example, “Bhai mujhe jeans dikhao jo stock mein ho aur rating kam se kam 4 ho aur 2000 se zyada nahi hona chahiye” returns only in-stock jeans rated at least 4 stars and priced at ₹2,000 or less.

| What the shopper needs | How ProofCart handles it |
|---|---|
| Search in everyday language | Understands common English and Romanized Hindi phrases, spelling variants and price shorthand. |
| Refine a search | Carries budget, material and colour across turns. A new conversation clears the context. |
| Resolve ambiguity | Asks which variant the shopper means when matching products differ on a requested detail. |
| Compare options | Shows up to three items side by side. **Only show differences** hides shared values. |
| Check the evidence | Opens a catalogue record by product ID or shows the relevant policy subsection. |
| Know when information is missing | Declines unsupported claims, including waterproofing when the record only establishes water resistance. |

<details>
<summary><strong>Try six conversations</strong></summary>

Start a **New conversation** for each row. Send each quoted message as a separate turn.

| What to check | Ask ProofCart | What to look for |
|---|---|---|
| Multiple facts | “Jeans ka material aur rating batao” → “dusra wala” | A clarification, then the selected product’s material, rating and ID |
| Retained constraints | “Men’s cotton kurta dikhao” → “under ₹1,500” → “inme sabse sasta” | The cheapest match keeps the earlier material, gender and budget |
| Unnamed product | “I need something to boil water under 2k” → “yes” | Confirmation before searching electric kettles below ₹2,000 |
| Hinglish intent | “Mujhe baal sukhane ke liye kuch chahiye” → “haan” | A hair dryer suggestion followed by cited products |
| Policy evidence | “Free delivery kitne ke order pe milti hai?” | The delivery rule and section §2.1 |
| Missing information | “Waterproof running shoes under ₹2,000?” | A refusal because water resistance alone cannot establish waterproofing |

</details>

## Technology stack

| Technology | Why we use it |
|---|---|
| Python and Streamlit | The chat UI and the batch runner share one response engine. Streamlit keeps conversation state per session. |
| RapidFuzz | Checks possible spelling corrections against catalogue vocabulary. |
| SQLite | Applies structured constraints locally without a separate database service. |
| MiniLM and ONNX Runtime | Encodes queries and product titles on CPU for semantic matching. |
| NumPy and pandas | Compute similarity scores, build comparisons and summarize evaluation results. |

## Architecture

![A cotton kurta search retains its budget through language processing, retrieval and verification before ProofCart answers, clarifies or refuses](FULL_CODE/assets/architecture.svg)

The chat interface and batch runner call the same response engine. Follow the middle path for a named product, the left path for a policy question or the right path when the shopper describes a need.

[![Detailed offline architecture showing chat and batch inputs, three retrieval paths, the decision and verification steps, and chat or JSONL output](FULL_CODE/assets/architecture-detail.svg)](FULL_CODE/assets/architecture-detail.svg)

<details>
<summary><strong>Follow a request through the source code</strong></summary>

1. **Interpret the request.** [language.py](FULL_CODE/language.py) normalizes English and Romanized Hindi, handles spelling variants with RapidFuzz and extracts product attributes, prices and policy intent. [app.py](FULL_CODE/app.py) keeps filters and pending choices in the current Streamlit session.
2. **Resolve an unnamed need.** [purposes.py](FULL_CODE/purposes.py) checks bilingual clues. If no rule matches, [intent.py](FULL_CODE/intent.py) uses TF-IDF similarity to category profiles built locally from those clues. MiniLM can then compare the original request and a limited English translation of Romanized Hindi terms against category names. All suggestions require confirmation. Try “I need something for running” or “Mujhe jogging ke liye kuch chahiye”. No additional model downloads are required.
3. **Filter before ranking.** [proofcart.py](FULL_CODE/proofcart.py) uses in-memory SQLite and exact catalogue checks. “Under” and “above” are strict. “Up to”, “at least” and “between” include their boundaries. Explicit stock filters exclude unavailable items.
4. **Rank eligible products.** [semantic.py](FULL_CODE/semantic.py) combines MiniLM cosine similarity (80%) with title-word overlap (20%) for browsing. Available items appear first. Explicit sort requests use catalogue values. The interface shows up to six product cards.
5. **Answer, clarify or refuse.** Product claims cite product IDs, selling prices come from `price_inr` and policy answers cite subsections. If matching variants differ on a requested fact, ProofCart asks which one the shopper means. If evidence is missing, it declines unsupported claims. A missing attribute is distinct from a recorded false value.
6. **Generate the submission.** [predict.py](FULL_CODE/predict.py) calls the same response engine as the UI and keeps separate state per conversation ID. [check.py](FULL_CODE/check.py) validates predictions and runs the organizer’s unmodified evaluator.

</details>

<details>
<summary><strong>How the evidence checks work</strong></summary>

[`verified()`](FULL_CODE/proofcart.py) checks that product IDs and policy sections exist. It compares each structured fact with its cited product and checks the displayed SKU and selling price against `price_inr`. A failed check replaces the response with a refusal.

A missing attribute is different from a recorded false value. For example, a product with no recorded water-resistance information cannot support a “yes” or “no” answer. The checks establish record consistency, but a shopper’s intent can still be misunderstood.

</details>

## Quick start

### Windows

> **If Windows blocks a launcher**, first verify the ZIP’s source and review the batch file. If you trust it, right-click the extracted `.bat` file → **Properties** → **General** → **Unblock** → **Apply** → **OK**. If the checkbox is missing or the block persists, use the manual installation steps below. Leave [Smart App Control](https://support.microsoft.com/en-us/windows/security/threat-malware-protection/smart-app-control-has-blocked-an-app-with-a-dangerous-file-extension) enabled.

1. Extract the entire project. Install 64-bit Python 3.11 or newer with pip and make sure `python` works in PowerShell.
2. With internet access, double-click [Start ProofCart.bat](FULL_CODE/Start%20ProofCart.bat). It creates `.venv`, installs dependencies, downloads the data and model, then starts Streamlit on localhost.
3. Open the local URL printed in the terminal if the browser does not open automatically. Keep the terminal open while using the app. Stop it with **Ctrl+C**.
4. To verify offline operation, disconnect from Wi-Fi and run [Check Offline.bat](FULL_CODE/Check%20Offline.bat). Look for **PASS**. Start the app again using the same launcher.

<details>
<summary><strong>Manual installation on Windows, Linux or macOS</strong></summary>

Run from the repository root in PowerShell. The tested environment used Windows x64, Python 3.14.7, Streamlit 1.68.0, ONNX Runtime 1.32.0 and tokenizers 0.23.3.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r FULL_CODE/requirements.txt
.\.venv\Scripts\python.exe FULL_CODE/setup_data.py
.\.venv\Scripts\python.exe -m streamlit run FULL_CODE/app.py --server.address localhost
```

On Linux or macOS, create the environment with `python3 -m venv .venv` and replace `.\.venv\Scripts\python.exe` with `.venv/bin/python` in subsequent commands. Windows is the tested platform.

</details>

<details>
<summary><strong>Data, model downloads and troubleshooting</strong></summary>

[RT-03 problem statement](https://www.zenith2k26.tech/problem-statements/?id=RT-03) · [Official resource pack](https://www.zenith2k26.tech/packs/R3_Grounded_Shopping_Assistant.zip) · [MiniLM model](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2)

[setup_data.py](FULL_CODE/setup_data.py) verifies SHA-256 checksums for the archive and model files. It uses the quantized ONNX version of all-MiniLM-L6-v2 (Apache-2.0), revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`. Keep these local resources beside `FULL_CODE/` after setup.

| Local path | Purpose |
|---|---|
| `R3.zip` | Cached organizer archive used by the Windows launcher |
| `R3_Grounded_Shopping_Assistant/data/` | Catalogue, policies and question files |
| `R3_Grounded_Shopping_Assistant/evaluate.py` | Official development evaluator |
| `models/tokenizer.json` and `models/model_quint8_avx2.onnx` | Local tokenizer and CPU model |

- **Fresh clone on an offline machine** — Prepare the environment and download resources before disconnecting. Git excludes local data, weights, reports and the virtual environment.
- **Checksum mismatch** — Verify the organizer archive or model revision before retrying. The setup script stops if the downloaded bytes differ.
- **Rules-only run** — On a fresh install, add `--rules-only` to the setup command to skip model downloads, then run Streamlit manually. For batch generation, pass `--rules-only` to `predict.py`. The full offline check requires cached model files.

</details>

## Benchmarks

![Evaluation dashboard showing practice scores above the latency and action breakdown for 150 test queries](FULL_CODE/assets/evaluation.png)

*The top panel scores 40 labeled practice questions. The lower panel shows how ProofCart handled 150 test queries. The bars count actions taken, not correct answers.*

| Evidence | Result | Interpretation |
|---|---:|---|
| Organizer’s development evaluator | 1.000 / 1.000 | 40 labeled questions, all actions correct |
| Development action classes | 22 answers · 8 clarifications · 10 refusals | Precision, recall and F1 were 1.000 for each class |
| Development grounding | 100% | Zero hallucinated prices reported by the evaluator |
| First-result accuracy | 26/26 | First cited product was relevant on eligible development questions |
| Product citation precision | 64/64 | Every cited product on those 26 questions was relevant |
| Unnamed-product regression checks | 546/546 per mode | Passed with MiniLM enabled and disabled |
| Submitted predictions | 150/150 validated | Schema, question IDs and source consistency checked |

**The hidden test score is unknown.** The 40 labeled development questions informed implementation. The organizer’s evaluator scores action choice, grounding and helpfulness. Each fabricated price costs three points on a question worth at most one.

<details>
<summary><strong>How to interpret the retrieval, regression and latency results</strong></summary>

The retrieval checks cover development questions that require an answer or clarification and have labeled product IDs. First-result accuracy counts a missing result as a miss. Citation precision divides relevant product citations by all product citations on those questions. Policy-only questions and refusals remain in the official score.

The [unnamed-product checks](FULL_CODE/purpose_checks.py) cover 91 product types × 2 languages × 3 question forms. Each test checks the suggestion, confirms it and verifies the returned products. These curated tests measure regression coverage, not accuracy on unseen phrasing.

The [submitted JSONL](submission/R3_predictions.jsonl) records one result per test question. Across its 150 rows, the dashboard reports **7.7 ms median** and **31.1 ms at the 95th percentile** using linear interpolation. Timings include parsing, retrieval, optional embedding, formatting and verification. They exclude startup, data loading and browser rendering. Hardware and cache state affect repeat runs. Generative LLM input and output counts are zero because MiniLM encodes text locally. Its CPU work is included in latency.

</details>

### Reproduce the results

After setup, choose the command for the review you want to perform. Run these from the repository root.

| Task | PowerShell command | Effect on tracked predictions |
|---|---|---|
| Verify the submitted file and offline demo | `.\.venv\Scripts\python.exe -X utf8 FULL_CODE/offline_check.py` | Preserves the file |
| Run regression tests, regenerate predictions and score development questions | `.\.venv\Scripts\python.exe -X utf8 FULL_CODE/check.py` | Rewrites the file |
| Generate predictions only | `.\.venv\Scripts\python.exe -X utf8 FULL_CODE/predict.py` | Rewrites the file |

<details>
<summary><strong>Offline checks and report files</strong></summary>

The offline check blocks external Python socket connections and DNS lookups while allowing localhost. It exercises the model, fallback search, conversation flow and Streamlit UI. This is a Python-level check. It does not isolate native libraries at the operating-system level.

After `check.py`, inspect `reports/dev_score.json` for the organizer’s score, `reports/score_details.jsonl` for individual outcomes and `reports/retrieval.json` for retrieval counts. The UI can export per-query reports. Development labels are used for evaluation after predictions are generated.

The [evaluation script](FULL_CODE/check.py) runs separately after prediction. The response engine never reads development answer labels.

</details>

## Where ProofCart could be used

| Setting | Example use | What it would need |
|---|---|---|
| Online store | Help shoppers narrow a catalogue by fit, material and budget | A maintained product feed and the store’s current policies |
| In-store kiosk | Compare variants when connectivity is unreliable | A local snapshot with a visible refresh date |
| Customer support | Find the return or warranty section behind an answer | Approved policy documents with stable section IDs |
| Sales counter | Help staff interpret short English and Hinglish requests | Local product vocabulary and tests for that retailer’s catalogue |

These are potential deployments. The prototype works with the supplied Saffron Retail snapshot. It cannot promise live availability, look up a customer’s order, take payment or authorize a refund.

## Team and credits

**ZENITH ’26 · Retail RT-03 · Winners EXE · MLR Institute of Technology**

Built for [RT-03 · The Conversational Shopping Assistant That Doesn't Lie](https://www.zenith2k26.tech/problem-statements/?id=RT-03). The demo uses Saffron Retail’s synthetic catalogue and policy snapshot dated 1 October 2026.

<details>
<summary><strong>RT-03 requirements and verification checklist</strong></summary>

The [official challenge](https://www.zenith2k26.tech/problem-statements/?id=RT-03) asks for grounded product discovery over a fixed catalogue. The [detailed R3 brief](https://www.zenith2k26.tech/problem-statements/R3.md) defines the output format, scoring and submission rules.

| Requirement | Where reviewers can verify it |
|---|---|
| Working chat for short, code-mixed questions | Launch [the Streamlit app](FULL_CODE/app.py) and try the [sample conversations](#features). |
| Product and policy evidence | Inspect product IDs on cards, policy section numbers in replies and the citation fields in [the JSONL](submission/R3_predictions.jsonl). |
| Explicit answer, clarification and refusal | Compare `skinny jeans`, `blue running shoe kitne ka hai` and `bootcut jeans`. Check the action recorded under **Evaluation**. |
| Grounding, helpfulness and refusal accuracy | Run [check.py](FULL_CODE/check.py) for the organizer’s evaluator. Each fabricated price costs three points, while a perfect question earns one. |
| Per-query latency and token cost | Select **Evaluation → Query report**. Inspect `latency_ms`, `tokens_in` and `tokens_out` for test, practice or live queries. |
| Multi-turn budget constraint (stretch) | Ask for men’s cotton kurtas, then set a budget and ask for the cheapest option. Check that each constraint survives. |
| Offline operation and submission | Run the [offline check](FULL_CODE/offline_check.py) on the prepared machine to validate [all 150 predictions](submission/R3_predictions.jsonl). |

</details>

The organizers supplied the synthetic catalogue, policies, questions and evaluator. The team proposal used ChatGPT. OpenAI Codex assisted with implementation, tests and documentation.

[Back to top](#proofcart)
