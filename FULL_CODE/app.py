"""Offline Streamlit storefront and evidence inspector."""

import json
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
from proofcart import DATA, Catalog, respond
from setup_data import ROOT

st.set_page_config(page_title="ProofCart · Saffron Retail", page_icon="🛍️", layout="wide")
st.markdown(
    """<style>
.stMainBlockContainer{max-width:1080px;padding-top:2.3rem}
[data-testid=stSidebar]{background:#edf2ec}
.hero{background:linear-gradient(110deg,#113c34,#205448);padding:28px 32px;color:white;
border-radius:18px;margin:6px 0 22px}
.hero b{font-size:11px;letter-spacing:2px;color:#d3eca8}
.hero h1{color:white;font-size:clamp(24px,4vw,38px);padding:10px 0;letter-spacing:-1px}
.hero p{margin:0;color:#e1efe8;font-size:15px}
[data-testid=stMetricValue]{font-size:1.6rem}
.stButton button{border-radius:12px}
</style>""",
    unsafe_allow_html=True,
)


@st.cache_resource
def load_catalog():
    return Catalog()


if not (DATA / "catalogue.jsonl").exists():
    st.error("Run python FULL_CODE/setup_data.py from the project folder first.")
    st.stop()
cat = load_catalog()
history = st.session_state.setdefault("history", [])
prompt = None
with st.sidebar:
    st.title("ProofCart")
    st.caption("WINNERS EXE  /  RT-03")
    view = st.radio("Workspace", ["Shopping assistant", "Evaluation"], label_visibility="collapsed")
    st.divider()
    if view == "Shopping assistant":
        if st.button("＋  New conversation", type="primary", width="stretch"):
            history.clear()
        st.subheader("Browse products")
        category = st.selectbox("Product type", sorted(set(cat.types.values())), index=None)
        if category and st.button("Show products", width="stretch"):
            prompt = "Show " + category
            history.clear()
        st.subheader("Store policies")
        for topic in ("Return window", "Delivery charges", "Warranty policy", "Payment methods"):
            if st.button(topic, width="stretch"):
                prompt = topic
    st.divider()
    st.caption(f"{len(cat.products):,} products · {len(cat.policy)} policy sections")
    st.caption("Offline · " + ("MiniLM + SQLite" if cat.ranker else "SQLite rules"))
    st.caption("Saffron Retail · Synthetic snapshot · 1 Oct 2026")


def hero(tag, title, subtitle):
    st.markdown(
        f'<div class="hero"><b>{tag}</b><h1>{title}</h1><p>{subtitle}</p></div>',
        unsafe_allow_html=True,
    )


if view == "Evaluation":
    hero(
        "QUALITY REPORT",
        "How ProofCart performed",
        "Practice scores come from the official evaluator. Test labels are hidden.",
    )
    report = ROOT / "reports/dev_score.json"
    if report.exists():
        score = json.loads(report.read_text("utf8"))
        c = score["components"]
        metrics = {
            "Practice score": score["primary_score"],
            "Grounded": c["grounded_rate_all_answered"],
            "Helpfulness": c["mean_helpfulness_when_action_correct"],
            "Refusal F1": c["refusal"]["f1"],
        }
        for col, (name, val) in zip(st.columns(4), metrics.items()):
            col.metric(name, f"{val:.1%}")
        st.caption(
            f"{score['n_truth_questions']} practice questions · {c['hallucinated_prices_total']} hallucinated prices · Clarification F1 {c['clarify']['f1']:.1%}"
        )
    else:
        st.info("Run python FULL_CODE/check.py to generate the practice report.")
    split = st.radio("Query report", ["Test", "Practice", "Live session"], horizontal=True)
    if split == "Live session":
        rows = [r for _, r, _ in history]
        questions = [q for q, _, _ in history]
    else:
        path = ROOT / (
            "submission/R3_predictions.jsonl" if split == "Test" else "reports/dev.jsonl"
        )
        rows = [json.loads(s) for s in path.read_text("utf8").splitlines()] if path.exists() else []
        questions = pd.read_csv(
            DATA / ("questions_test.csv" if split == "Test" else "questions_dev.csv")
        ).question_text.tolist()
    if rows:
        table = pd.DataFrame(rows)[
            ["question_id", "action", "latency_ms", "tokens_in", "tokens_out", "answer_text"]
        ]
        table.insert(1, "query", questions)
        for col, label, val in zip(
            st.columns(4),
            ["Queries", "Median", "95th percentile", "LLM tokens"],
            [
                len(rows),
                f"{table.latency_ms.median():.1f} ms",
                f"{table.latency_ms.quantile(0.95):.1f} ms",
                int(table.tokens_in.sum() + table.tokens_out.sum()),
            ],
        ):
            col.metric(label, val)
        st.caption(
            "Engine time excludes setup and rendering. No generative model calls or API costs."
        )
        st.bar_chart(table.action.value_counts(), horizontal=True, color="#26775d", height=175)
        st.dataframe(table, hide_index=True, width="stretch")
        st.download_button(
            "Download query report", table.to_csv(index=False).encode("utf-8-sig"), "proofcart.csv"
        )
    else:
        st.info("No queries recorded yet.")
    st.stop()

hero(
    "SAFFRON RETAIL  /  SHOPPING ASSISTANT",
    "What are you looking for?",
    "Search in English or Hinglish. Check the source behind each product or policy.",
)
if not history:
    for col, example in zip(
        st.columns(3),
        [
            "Men’s cotton kurta under ₹1500",
            "Blue running shoe kitne ka hai?",
            "Free delivery kitne ke order pe milti hai?",
        ],
    ):
        if col.button(example, width="stretch"):
            prompt = example
question = st.chat_input("Ask about a product, price or policy…", max_chars=350) or prompt
if question:
    response, state = respond(
        cat, question, history[-1][2] if history else {}, str(len(history) + 1)
    )
    history.append((question, response, state))
for question, r, state in history:
    with st.chat_message("user"):
        st.text(question)
    with st.chat_message("assistant", avatar="🛍️"):
        lines = r["answer_text"].splitlines()
        if not r["cited_product_ids"]:
            st.text(r["answer_text"])
        else:
            if len(lines) > len(r["cited_product_ids"]):
                st.markdown("**" + lines.pop(0) + "**")
            for sku, line in zip(r["cited_product_ids"], lines):
                product = cat.products[sku]
                with st.container(border=True):
                    title, details = line.split(" · ", 1)
                    st.markdown("**" + title + "**")
                    st.text(details)
                    with st.expander("Catalogue record · " + sku):
                        st.json(product)
        st.caption(f"{r['action'].upper()}  ·  {r['latency_ms']:.1f} ms  ·  0 LLM tokens")
if history and history[-1][2].get("filters"):
    st.caption(
        "Current search  /  "
        + "  ·  ".join(f"{k.replace('_', ' ')} = {v}" for k, v in history[-1][2]["filters"].items())
    )
