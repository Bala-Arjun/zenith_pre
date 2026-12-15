# ProofCart

Winners EXE · MLR Institute of Technology · Retail RT-03

Double-click **Start ProofCart.bat** on Windows. The first run needs Python with venv and internet access to install Streamlit. Tested with Python 3.14. Stop the local server with Ctrl+C.

## Manual setup

From this folder in PowerShell run

```
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python check.py
.\.venv\Scripts\python -m streamlit run app.py --server.address localhost
```

## Walkthrough

1. Ask “Waterproof running shoes under ₹2,000?” Open P102 to see the ₹1,499 price and exact features. P105 is a jacket, P106 is sold out and P113 has no features.
2. Ask “Under 1250” to search shoes again with a new budget. Only the category carries over.
3. Try “P113 waterproof” or “leather shoes” to see a refusal. Ask “under 1000” in a fresh chat for clarification.
4. Ask “shipping and returns” for the two source passages. Policy words take priority over product filters. Ask separate questions for product search and policy lookup.

## Data and limitations

The 13 products and three policy excerpts are fictional fixtures. Replace products.csv with UTF-8 rows in the same schema. Use unique P + digits IDs, plain names, singular lowercase categories except shoes, whole INR prices, integer stock counts and pipe-separated confirmed features. Leave unknown fields blank. Check inconsistent attributes upstream. Map new synonyms in ALIASES. Replace policies.json values with reviewed plain text under returns, shipping and warranty. Remove unavailable keys. Update demo labels in app.py after switching data and adapt the fixture tests before evaluating a different catalog.

Each rerun loads local files into SQLite. A rule parser recognizes category, ID, feature, synonyms and budget comparisons. Under is exclusive and up to is inclusive. Searches require stock and price. ID lookup can expose missing data or sold-out records. Unknown terms generally stop retrieval. The parser has limited grammar and does not interpret complex conditions, negation, or arbitrary product names. Results show up to six matches. Source checks compare every returned row with SQLite. They cannot establish that the underlying records are true. Policy lookup quotes general terms only.

## Optional semantic ranking

In a compatible environment install sentence-transformers and faiss-cpu with pip. Set the PowerShell environment variable $env:PROOFCART_EMBED to the absolute directory of a local SentenceTransformer model before launching. semantic.py builds a FAISS cosine ranking over SQL matches. No model weights are bundled. The default uses ascending price and deterministic templates, with zero model tokens. The proposed instruct model was unavailable. Optional ranking has not been tested with organizer assets.

## Evaluation

check.py tests 14 labeled queries, a follow-up, claim tampering and Streamlit interactions. It reports p50 and p95 for warm answer calls across 30 repetitions excluding initial data load and UI. These are fixture checks. The deck's rejection and helpfulness targets still need independent evaluation on organizer data.
