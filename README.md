# ProofCart · Offline shopping assistant

**ZENITH ’26 · Retail RT-03 · Winners EXE · MLR Institute of Technology**

ProofCart helps shoppers search Saffron Retail’s synthetic catalogue in English and Hinglish. Ask “Jeans ka material aur rating batao” and it shows variants with different answers. Reply “dusra wala” to get both details for the second product. Open the product card to check the source record.

The assistant searches **5,000 products across 91 product types** and **30 policy sections** from the 1 October 2026 snapshot. It runs on CPU after a one-time online setup. No API key, hosted inference service or GPU is required.

[Run the demo](#run-the-demo) · [RT-03 checklist](#rt-03-checklist) · [Review predictions](submission/R3_predictions.jsonl) · [Reproduce results](#reproduce-the-results)

![ProofCart shopping assistant with product browsing, policy shortcuts and English and Hinglish example queries](FULL_CODE/assets/assistant.png)

### How is ProofCart different from traditional AI?

The key design choice is **which decisions the model can make**. A keyword search may miss “something to boil water” because the shopper never typed “kettle”. ProofCart can recognize the purpose using bilingual clues or local MiniLM embeddings. It asks whether to search for electric kettles before showing products.

A general-purpose chatbot can generate a plausible price from its training. In ProofCart, MiniLM can suggest a product type or rank eligible items. It cannot set a price, change stock, override a budget or write a return policy. Python builds the reply from retrieved records and fixed response templates. The system uses an embedding model and does not require an instruction-generating model.

### Where could it be used?

| Setting | Example use | What it would need |
|---|---|---|
| Online store | Help shoppers narrow a catalogue by fit, material and budget | A maintained product feed and the store’s current policies |
| In-store kiosk | Compare variants when connectivity is unreliable | A local snapshot with a visible refresh date |
| Customer support | Find the return or warranty section behind an answer | Approved policy documents with stable section IDs |
| Sales counter | Help staff interpret short English and Hinglish requests | Local product vocabulary and tests for that retailer’s catalogue |

These are potential deployments. The prototype works with the supplied Saffron Retail snapshot. It cannot promise live availability, look up a customer’s order, take payment or authorize a refund.

### How does ProofCart guard against hallucinations?

| Risk | Safeguard | How to check |
|---|---|---|
| A real but irrelevant substitute | Apply product constraints before ranking. Decline a missing fit. | Compare [bootcut and skinny jeans](#does-proofcart-respect-the-requested-fit). |
| A guessed variant | Compare the requested facts across matches. Ask a short question when they differ. | Ask “Blue running shoe kitne ka hai?” and pick a cited option. |
| An invented price | Read the selling price from `price_inr`. Check the structured price and the displayed SKU–price pair against the record. | Open **Product details** and compare the price with the cited record. |
| An unsupported property | Treat missing information as unknown. | Ask for waterproof running shoes. Water resistance alone cannot establish waterproofing. |
| A fabricated store rule | Retrieve the relevant policy text and cite its subsection. Decline unsupported questions. | Compare “Free delivery kitne ke order pe milti hai?” with “EMI available?” |

Before a reply reaches the UI or prediction file, [`verified()`](FULL_CODE/proofcart.py) checks that cited IDs and sections exist and that structured product facts agree with the cited records. A failed check replaces the response with a refusal. **The verifier checks record consistency.** It cannot prove that every sentence is supported or that the shopper’s intent was interpreted correctly. The [development results](#results-and-scope) show zero fabricated prices on 40 labeled questions. Unseen queries can still expose errors.

## RT-03 checklist

The [official challenge](https://www.zenith2k26.tech/problem-statements/?id=RT-03) asks for grounded product discovery over a fixed catalogue. The [detailed R3 brief](https://www.zenith2k26.tech/problem-statements/R3.md) defines the output format, scoring and submission rules.

| Requirement | Where reviewers can verify it |
|---|---|
| Working chat for short, code-mixed questions | Launch [the Streamlit app](FULL_CODE/app.py) and try the [walkthrough](#two-minute-walkthrough). |
| Product and policy evidence | Inspect product IDs on cards, policy section numbers in replies and the citation fields in [the JSONL](submission/R3_predictions.jsonl). |
| Explicit answer, clarification and refusal | Compare `skinny jeans`, `blue running shoe kitne ka hai` and `bootcut jeans`. Check the action recorded under **Evaluation**. |
| Grounding, helpfulness and refusal accuracy | Run [check.py](FULL_CODE/check.py) for the organizer’s evaluator. Each fabricated price costs three points, while a perfect question earns one. |
| Per-query latency and token cost | Select **Evaluation → Query report**. Inspect `latency_ms`, `tokens_in` and `tokens_out` for test, practice or live queries. |
| Multi-turn budget constraint (stretch) | Ask for men’s cotton kurtas, then set a budget and ask for the cheapest option. Check that each constraint survives. |
| Offline operation and submission | Run the [offline check](FULL_CODE/offline_check.py) on the prepared machine. See [packaging instructions](#limits-and-submission) for the code and all 150 predictions. |

## Run the demo

### Windows quick start

1. Extract the entire project. Install 64-bit Python 3.11 or newer with pip and make sure `python` works in PowerShell.
2. With internet access, double-click [Start ProofCart.bat](FULL_CODE/Start%20ProofCart.bat). It creates `.venv`, installs dependencies, downloads the data and model, then starts Streamlit on localhost.
3. Open the local URL printed in the terminal if the browser does not open automatically. Keep the terminal open while using the app. Stop it with **Ctrl+C**.
4. To verify offline operation, disconnect from Wi-Fi and run [Check Offline.bat](FULL_CODE/Check%20Offline.bat). Look for **PASS**. Start the app again using the same launcher.

### Manual setup

Run from the repository root in PowerShell. The tested environment used Windows x64, Python 3.14.7, Streamlit 1.68.0, ONNX Runtime 1.32.0 and tokenizers 0.23.3.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r FULL_CODE/requirements.txt
.\.venv\Scripts\python.exe FULL_CODE/setup_data.py
.\.venv\Scripts\python.exe -m streamlit run FULL_CODE/app.py --server.address localhost
```

On Linux or macOS, create the environment with `python3 -m venv .venv` and replace `.\.venv\Scripts\python.exe` with `.venv/bin/python` in subsequent commands. Windows is the tested platform.

## Two-minute walkthrough

### Does ProofCart respect the requested fit?

![ProofCart declines bootcut jeans, then returns two skinny-fit options with product IDs, prices and stock status](FULL_CODE/assets/fits.png)

Start a new conversation and try these two searches in order.

| Shopper | ProofCart |
|---|---|
| `bootcut jeans` | “We don’t have bootcut jeans listed in our catalogue.” No product cards appear. |
| `skinny jeans` | Shows only skinny-fit jeans. Open **Product details** on any result to verify the fit and product ID. |

The catalogue contains **18 skinny-fit jeans and no bootcut jeans**. It also contains 17 straight-fit pairs. Returning one of those for a bootcut request would give the shopper a real product with the wrong fit. ProofCart declines the request instead. This distinction matters because a valid product ID alone does not make a recommendation relevant.

### More conversations to try

Start a **New conversation** for each row. Send each quoted message as a separate turn.

| What to check | Ask ProofCart | What to look for |
|---|---|---|
| Multiple facts | “Jeans ka material aur rating batao” → “dusra wala” | A clarification, then the selected product’s material, rating and ID |
| Retained constraints | “Men’s cotton kurta dikhao” → “under ₹1,500” → “inme sabse sasta” | The cheapest match keeps the earlier material, gender and budget |
| Unnamed product | “I need something to boil water under 2k” → “yes” | Confirmation before searching electric kettles below ₹2,000 |
| Hinglish intent | “Mujhe baal sukhane ke liye kuch chahiye” → “haan” | A hair dryer suggestion followed by cited products |
| Policy evidence | “Free delivery kitne ke order pe milti hai?” | The delivery rule and section §2.1 |
| Missing information | “Waterproof running shoes under ₹2,000?” | A refusal because water resistance alone cannot establish waterproofing |

Use **Compare side by side** to inspect two or three products. **Only show differences** hides shared values. Open **Evaluation** for per-query timing, actions and token counts. **How it works** explains the search flow.

## Reproduce the results

After setup, choose the command for the review you want to perform. Run these from the repository root.

| Task | PowerShell command | Effect on tracked predictions |
|---|---|---|
| Verify the submitted file and offline demo | `.\.venv\Scripts\python.exe -X utf8 FULL_CODE/offline_check.py` | Preserves the file |
| Run regression tests, regenerate predictions and score development questions | `.\.venv\Scripts\python.exe -X utf8 FULL_CODE/check.py` | Rewrites the file |
| Generate predictions only | `.\.venv\Scripts\python.exe -X utf8 FULL_CODE/predict.py` | Rewrites the file |

The offline check blocks external Python socket connections and DNS lookups while allowing localhost. It exercises the model, fallback search, conversation flow and Streamlit UI. This is a Python-level check. It does not isolate native libraries at the operating-system level.

### Results and scope

![Evaluation dashboard showing practice scores above the latency and action breakdown for 150 test queries](FULL_CODE/assets/evaluation.png)

*The top panel scores 40 labeled practice questions. The lower panel shows how ProofCart handled 150 test queries. The bars count actions taken, not correct answers.*

| Evidence | Result | Interpretation |
|---|---:|---|
| Organizer’s development evaluator | 1.000 / 1.000 | 40 labeled questions, all actions correct |
| Development action classes | 22 answers · 8 clarifications · 10 refusals | Precision, recall and F1 were 1.000 for each class |
| Development grounding | 100% | Zero hallucinated prices reported by the evaluator |
| First relevant result | 26/26 | First cited product was relevant on eligible development questions |
| Product citation precision | 64/64 | Every cited product on those 26 questions was relevant |
| Unnamed-product regression checks | 546/546 per mode | Passed with MiniLM enabled and disabled |
| Submitted predictions | 150/150 validated | Schema, question IDs and source consistency checked |

**The hidden test score is unknown.** Development questions informed implementation. The last four rows are local checks. Retrieval metrics use development answers and clarifications with labeled product IDs. Policy-only questions and refusals stay in the official evaluation. Each unnamed-product test uses one of three question forms around one English or Hinglish use case per type. These curated checks do not measure accuracy on unseen phrasing.

The [submitted JSONL](submission/R3_predictions.jsonl) records one result per test question. Across its 150 rows, the dashboard reports **7.7 ms median** and **31.1 ms at the 95th percentile** using linear interpolation. Timings include parsing, retrieval, optional embedding, formatting and verification. They exclude startup, data loading and browser rendering. Hardware and cache state affect repeat runs. Generative LLM input and output counts are zero because MiniLM encodes text locally. Its CPU work is included in latency.

After `check.py`, inspect `reports/dev_score.json` for the organizer’s score, `reports/score_details.jsonl` for individual outcomes and `reports/retrieval.json` for retrieval counts. The UI can export per-query reports. Development labels are used for evaluation after predictions are generated.

## How a question becomes an answer

![A cotton kurta search retains its budget through language processing, retrieval and verification before ProofCart answers, clarifies or refuses](FULL_CODE/assets/architecture.svg)

1. **Interpret the request.** [language.py](FULL_CODE/language.py) normalizes English and Romanized Hindi, handles spelling variants with RapidFuzz and extracts product attributes, prices and policy intent. [app.py](FULL_CODE/app.py) keeps filters and pending choices in the current Streamlit session.
2. **Resolve an unnamed need.** [purposes.py](FULL_CODE/purposes.py) matches bilingual clues. A unique match triggers a confirmation question. Multiple matches prompt a product-type question. With no rule match, MiniLM can suggest a category at cosine similarity ≥ 0.50 with a lead ≥ 0.06 over the runner-up. These thresholds are heuristics.
3. **Filter before ranking.** [proofcart.py](FULL_CODE/proofcart.py) uses in-memory SQLite and exact catalogue checks. “Under” and “above” are strict. “Up to”, “at least” and “between” include their boundaries. Explicit stock filters exclude unavailable items.
4. **Rank eligible products.** [semantic.py](FULL_CODE/semantic.py) combines MiniLM cosine similarity (80%) with title-word overlap (20%) for browsing. Available items appear first. Explicit sort requests use catalogue values. The interface shows up to six product cards.
5. **Answer, clarify or refuse.** Product claims cite product IDs, selling prices come from `price_inr` and policy answers cite subsections. If matching variants differ on a requested fact, ProofCart asks which one the shopper means. If evidence is missing, it declines unsupported claims. A missing attribute is distinct from a recorded false value.
6. **Generate the submission.** [predict.py](FULL_CODE/predict.py) calls the same response engine as the UI and keeps separate state per conversation ID. [check.py](FULL_CODE/check.py) validates predictions and runs the organizer’s unmodified evaluator.

## Data, model and troubleshooting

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

## Limits and submission

ProofCart uses a fixed synthetic snapshot. It cannot check live inventory, customer accounts, payments or orders. Unfamiliar slang, complex negation and cross-category comparisons can still be misunderstood. Source verification checks recorded facts but cannot guarantee that the intended product was understood.

For the event, zip a fresh clone as `teamID_R3.zip` using the assigned team ID. Keep `README.md`, `FULL_CODE/` and `submission/R3_predictions.jsonl` together at the project root. Include the demo and prediction code. The submitted predictions are already tracked in Git.

## Credits

The organizers supplied the synthetic catalogue, policies, questions and evaluator. The team proposal used ChatGPT. OpenAI Codex assisted with implementation, tests and documentation.
