# ProofCart

Winners EXE · MLR Institute of Technology · ZENITH ’26 · Retail RT-03

ProofCart answers shopping questions using Saffron Retail's synthetic snapshot from 1 October 2026. It shows the product ID or policy subsection behind each answer. It asks which variant a shopper means when the requested values differ.

## Start on Windows

Install 64-bit Python 3.11 or newer with pip. Double-click **FULL_CODE/Start ProofCart.bat**. The launcher sets up a virtual environment and fetches the pinned resources on first use. Allow internet access for setup. Start it once before travelling. Subsequent launches use the local files. Stop the server with Ctrl+C.

For a manual setup from the repository root in PowerShell, run the following commands.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r FULL_CODE/requirements.txt
.\.venv\Scripts\python FULL_CODE/setup_data.py
.\.venv\Scripts\python FULL_CODE/check.py
.\.venv\Scripts\python -m streamlit run FULL_CODE/app.py --server.address localhost
```

On Linux or macOS use python3 for environment creation and .venv/bin/python for subsequent commands. The tested environment was Windows x64, Python 3.14, Streamlit 1.68 and ONNX Runtime 1.32.

## Try these conversations

1. Ask “Blue running shoe kitne ka hai?” and reply “2” to select the second cited variant. Open its catalogue record to see the evidence.
2. Start a new conversation. Ask “Men’s cotton kurta dikhao”, then “under ₹1,500”, then “inme sabse sasta”. Check that the cheapest selection retains gender, material and price.
3. Ask “Free delivery kitne ke order pe milti hai?” to see section 2.1. Try “EMI available?” to see how the assistant handles an undocumented policy.
4. Ask “Waterproof running shoes under ₹2,000?” Water resistance alone does not establish waterproofing. The prototype declines this request.
5. Open **Evaluation** for practice scores and downloadable per-query test, practice or live reports.

## Demo and offline rehearsal

Open **How it works** for the architecture diagram and jury walkthrough. Try “show running shoes above ₹1,000”, “under 3k”, “neele”, then “in stock only”. Strict lower and upper limits exclude the boundary. “At least”, “up to” and “between” include it. “Remove budget” clears both price limits. “Start over” clears the active search.

Turn on **Compare side by side** to compare two or three cited products. **Only show differences** hides shared values. You can also ask “compare 1 and 2”, pick an option by number, or click a product's selection button. Previous turns collapse into a history of the original answers.

On each Windows laptop, run **Start ProofCart.bat** once online. Close the server, disconnect from Wi-Fi and double-click **FULL_CODE/Check Offline.bat**. Alternatively run `python FULL_CODE/offline_check.py` in the prepared environment. The check blocks external Python socket connections and DNS lookups while allowing local loopback. It loads MiniLM, tests search and conversation logic, checks all product types and submission records, and exercises Streamlit with AppTest. Look for PASS, then launch the app again to rehearse in the actual browser. The script leaves the prediction file untouched. It does not simulate every laptop or block native libraries at OS level.

## Data and offline operation

[Official problem statements](https://www.zenith2k26.tech/problem-statements/) · [R3 resource pack](https://www.zenith2k26.tech/packs/R3_Grounded_Shopping_Assistant.zip)

setup_data.py checks SHA-256 hashes before unpacking the official archive into R3_Grounded_Shopping_Assistant/ beside FULL_CODE/. The application reads data/catalogue.jsonl and data/policy.md. The batch runner also reads questions_dev.csv and questions_test.csv. Only the practice evaluator consumes questions_dev_truth.jsonl. The organizer data, local reports, environment and model weights are excluded from Git.

The local ranker uses [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) (Apache-2.0) at revision 1110a243fdf4706b3f48f1d95db1a4f5529b4d41. It runs quantized ONNX inference on CPU. On a fresh installation, use `python FULL_CODE/setup_data.py --rules-only` to skip the model, then start Streamlit manually. Use `python FULL_CODE/predict.py --rules-only` for batch predictions without embeddings. No hosted API, generative model or API key is used.

## Architecture and limits

- **language.py** normalizes common English and Romanized Hindi phrases, finds split or misspelled brands and lines with RapidFuzz, and extracts attributes, units, stock, budgets and policy intent.
- **proofcart.py** builds an in-memory SQLite index over 5,000 records. Exact attribute checks distinguish missing values from false. An absent warranty follows §3.1. Product prices come from price_inr. Explicit stock filters exclude out-of-stock items. Other results include stock status.
- **semantic.py** ranks all eligible browsing matches using MiniLM cosine similarity (80%) and title word overlap (20%). Title vectors are cached in memory in batches of 32. Available items appear first during ordinary browsing. Explicit price and rating sorts use catalogue values. Ratings break ties by review count, then lower price. The UI shows up to six matches.
- For requests such as “something to boil water under 2k”, **purposes.py** checks for two groups of clues in English or Romanized Hindi. A unique match prompts the shopper to confirm. Multiple matches prompt a question about the product type. When no rule matches, local MiniLM can suggest a category if similarity reaches 0.50 and leads the next match by 0.06. These are heuristic thresholds. A recognized trailing budget carries over to the search.
- **Check Offline.bat** runs **purpose_checks.py** with MiniLM enabled and disabled. It covers 91 product types, one English and one Hinglish use case per type, each in three question forms. Each check verifies the prompt, confirms the suggestion and checks the cited results against the catalogue. These are curated regression cases. They do not measure accuracy on unseen language.

Try “size 32 jeans”, “running shoes rated 4.5 and above”, “top rated”, “price low to high” or “naaku blue jeans 2000 lopu kavali”. Star filters use an inclusive minimum and exclude unrated products. Romanized Telugu support covers a few common shopping phrases.
- **app.py** keeps per-session filters, choices and pending questions. Follow-ups can refine a search. Repeating a product type keeps earlier filters. Say “any material” or “any colour” to clear a filter. Change the product type or say “new search for kurtas” to start fresh. Use New conversation to clear context. No chat database is written.
- **predict.py** keeps independent state per conversation ID. **check.py** exercises all 91 types, clarification, unsupported requests, tampered prices, multi-turn filters, Streamlit and submission integrity.

The parser covers common phrases and supported fields. Unusual spelling, unknown constraints, mixed intents, negations and cross-category comparisons can be misinterpreted. Source verification checks record accuracy and cannot guarantee interpretation of a shopper's intent. The assistant has no customer account, payment or order access.

## Evaluation and handoff

Run `python FULL_CODE/check.py` in the prepared environment. It regenerates both prediction files, validates the 150 test rows with the organizer's schema, checks claims, runs the unmodified practice evaluator and tests the UI. For predictions alone run `python FULL_CODE/predict.py`. Timing values change on each run.

| Official practice metric | Local result |
| --- | ---: |
| Questions | 40 |
| Primary score | 1.000 |
| Action accuracy | 100% |
| Grounded rate on answers | 100% |
| Helpfulness on correct actions | 100% |
| Hallucinated prices | 0 |

Practice questions informed development. Test labels are hidden and the test score is unknown. Local reports appear in reports/dev_score.json and reports/score_details.jsonl. Query latency includes parsing, retrieval, optional embedding, formatting and validation. It excludes startup, file loading and browser rendering. LLM input and output tokens are zero because only an encoder is used. CPU time is reflected in latency.

The tracked **submission/R3_predictions.jsonl** contains one prediction per test question. For the event, use a fresh clone and the assigned team ID in the archive name teamID_R3.zip. Preserve README.md, FULL_CODE/ and submission/ at the root. Recheck any new on-site requirements before submission.

## Overall flow:
Hinglish question->
Python (language processing)->
SQLite (product filtering)->
MiniLM (semantic embeddings)->
NumPy (similarity ranking)->
Python (claim verification)->
Streamlit (final response)

## Product retrieval metrics

The Evaluation page reports product retrieval separately from the official score. After prediction, `check.py` compares product IDs with development labels for answer and clarification questions with known relevant products. Citation precision counts relevant IDs divided by all IDs returned on these questions. First-result accuracy counts a missing result as a miss. Refusals and policy-only questions remain in the official score.

## Credits

The organizers supplied the fictional catalogue, policies, questions and evaluator. The team proposal used ChatGPT. OpenAI Codex assisted with implementation, tests and documentation.
