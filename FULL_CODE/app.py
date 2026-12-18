"""Offline Streamlit storefront and evidence inspector."""

import json
import sys
from base64 import b64encode
from html import escape
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
from proofcart import DATA, Catalog, respond
from setup_data import ROOT

st.set_page_config(page_title="ProofCart · Saffron Retail", page_icon="🛍️", layout="wide")
assets = Path(__file__).with_name("assets")
illustration = b64encode((assets / "shop.svg").read_bytes()).decode("ascii")
st.markdown(
    """<style>

.stMainBlockContainer{max-width:1100px;padding-top:3.6rem}
.stApp{background:#f7f8f4;color:#182f2d}
[data-testid=stSidebar]{background:#e9efe9;border-right:1px solid #dae3db}
.hero{position:relative;overflow:hidden;background:#103e38;color:white;padding:34px;border-radius:22px;margin:0 0 20px}
.hero:after{content:'';position:absolute;right:-62px;top:-122px;width:320px;height:320px;
border-radius:50%;background:repeating-radial-gradient(circle,#c1ef8a60 0 1px,transparent 2px 13px)}
.hero b,.eyebrow{letter-spacing:2px;font-size:11px;font-weight:750;color:#bdeb98}
.hero h1{font-size:clamp(26px,3vw,42px);letter-spacing:-1.6px;color:white;padding:12px 0;line-height:1.12}
.hero p{font-size:15px;color:#dbebe4;max-width:70%;margin:0}
.hero>*{position:relative;z-index:1}
.eyebrow{color:#397061;letter-spacing:1.3px}
.money{font-weight:750;font-size:25px;letter-spacing:-.7px;margin:8px 0}
.stock,.chip{display:inline-block;border-radius:20px;padding:4px 10px;font-size:12px;background:#dff2df;color:#175338;font-weight:600}
.out_of_stock{background:#fbe4de;color:#88341e}.low_stock{background:#fff0cb;color:#825706}
.chip{background:#e5ede8;margin:2px 4px 3px 0}
[data-testid=stMetricValue]{font-size:1.6rem}
[data-testid=stChatMessage]{background:transparent;padding:8px 0}
[data-testid=stVerticalBlockBorderWrapper]{background:#fff;border-radius:16px}
.stButton button{border-radius:12px}
@media (prefers-reduced-motion:no-preference){
  @keyframes pc-enter{from{opacity:0;translate:0 10px}to{opacity:1;translate:0 0}}
  @keyframes pc-next{from{opacity:0;translate:0 10px}to{opacity:1;translate:0 0}}
  .stButton button{
    transition:transform 150ms ease,box-shadow 180ms ease,background-color 180ms ease,border-color 180ms ease;
  }
  @media(hover:hover){
    .stButton button:hover{transform:translateY(-2px);box-shadow:0 5px 14px #103e381a}
    [class*="st-key-pcCard"]:hover{box-shadow:0 6px 20px #103e3814}
  }
  .stButton button:active{transform:scale(.97);transition-duration:65ms;box-shadow:none}
  .hero,.chip,[data-testid=stChatMessage],[data-testid=stAlert],
  [data-testid=stDataFrame],[data-testid=stMetric],
  [data-testid=stExpander] details[open]>div{
    animation:pc-enter 260ms cubic-bezier(.2,.75,.25,1) backwards;
  }
  [class*="st-key-pcCard"]{
    animation:pc-enter 330ms cubic-bezier(.2,.75,.25,1) backwards;
    transition:box-shadow 200ms ease;border-radius:16px;
  }
  [class*="st-key-pcCardOdd"]{animation-name:pc-next}
  [class*="st-key-pcCard"][class*="slot1-"]{animation-delay:35ms}
  [class*="st-key-pcCard"][class*="slot2-"]{animation-delay:70ms}
  [class*="st-key-pcCard"][class*="slot3-"]{animation-delay:105ms}
  [class*="st-key-pcCard"][class*="slot4-"]{animation-delay:140ms}
  [class*="st-key-pcCard"][class*="slot5-"]{animation-delay:175ms}
}
[data-testid=stChatInput]{border:1px solid #96b3a6;border-radius:20px}
@media(max-width:760px){.hero:after{opacity:.22}.hero{padding:22px}.hero p{max-width:100%}}
 .proof-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(125px,1fr));gap:12px 16px;margin:12px 0}
.proof-grid div{border-top:1px solid #dce5dd;padding-top:8px;overflow-wrap:anywhere}
.proof-grid small{display:block;color:#50695f;font-size:12px;margin-bottom:3px}
.proof-grid strong{font-size:15px;font-weight:600;color:#153c34}
.proof-note{font-size:14px;line-height:1.55;color:#39564e;margin:8px 0}
.proof-source{display:inline-block;color:#165243;background:#e1f0e6;padding:5px 10px;border-radius:8px;font-size:13px;font-weight:600}
""" + (assets / "store.css").read_text("utf8").replace("SHOP_IMAGE", illustration) + "</style>",
    unsafe_allow_html=True,
)


def catalog_ready(catalog):
    return hasattr(catalog, "department_names") and hasattr(catalog, "departments")


@st.cache_resource(validate=catalog_ready)
def load_catalog(revision):
    # Include imported search code in the cache key across Streamlit hot reloads.
    return Catalog()


if not (DATA / "catalogue.jsonl").exists():
    st.error("Run python FULL_CODE/setup_data.py from the project folder first.")
    st.stop()
cat = load_catalog(tuple(Path(__file__).with_name(name).stat().st_mtime_ns
                         for name in ("proofcart.py", "language.py", "semantic.py")))
history = st.session_state.setdefault("history", [])
prompt = None
with st.sidebar:
    st.markdown('<div class="brand"><span>✓</span> ProofCart</div>', unsafe_allow_html=True)
    st.caption("WINNERS EXE  /  RT-03")
    view = st.radio(
        "Workspace",
        ["Shopping assistant", "Evaluation", "How it works"],
        key="workspace",
        label_visibility="collapsed",
    )
    st.divider()
    if view == "Shopping assistant":
        if st.button("＋  New conversation", type="primary", width="stretch"):
            history.clear()
            st.session_state.pop("compare", None)
        st.subheader("Browse products")
        category = st.selectbox("Product type", sorted(set(cat.types.values())), index=None)
        if category and st.button("Show products", width="stretch"):
            prompt = "Show " + category
            history.clear()
            st.session_state.pop("compare", None)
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
    retrieval = ROOT / "reports/retrieval.json"
    if retrieval.exists():
        counts = json.loads(retrieval.read_text("utf8"))
        if counts["queries"] and counts["citations"]:
            st.caption(
                f"Practice product searches · First result relevant in {counts['first_hits']}/{counts['queries']} "
                f"queries · Product citation precision {counts['hits']/counts['citations']:.1%} "
                f"({counts['hits']}/{counts['citations']} relevant citations)"
            )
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

if view == "How it works":
    hero(
        "PROOFCART  /  RT-03",
        "From question to evidence",
        "Follow a query through the local search engine.",
    )
    st.graphviz_chart("""digraph {
    graph [bgcolor="transparent",rankdir=TB,nodesep=0.3,ranksep=0.32]
    node [shape=box,style="rounded,filled",fontname="Arial",fillcolor="#e3eee6",color="#b4cabb",fontcolor="#133d34",margin="0.23,0.13"]
    edge [color="#558878"]
    "Question + session filters" -> "Language and intent rules"
    "Language and intent rules" -> "SQLite and exact attributes" -> "Optional MiniLM ranking" -> "Answer / clarify / refuse"
    "Language and intent rules" -> "Policy subsection lookup" -> "Answer / clarify / refuse"
    "Answer / clarify / refuse" -> "Verify IDs, prices and facts" -> "Chat or JSONL"
    }""")
    st.subheader("Three-minute demo")
    for title, detail in [
        (
            "01  ·  Refine a search",
            "Ask for men’s cotton kurtas, then ‘under 1500’, then ‘cheapest’. Check the retained filters.",
        ),
        (
            "02  ·  Resolve ambiguity",
            "Ask ‘blue running shoe price’. Compare two options and inspect their catalogue records.",
        ),
        (
            "03  ·  Show the evidence",
            "Ask ‘free delivery’ and inspect §2.1. Then ask for waterproof running shoes. Water resistance alone cannot prove waterproofing.",
        ),
        (
            "04  ·  Explain the score",
            "Open Evaluation. Show the practice metrics, hidden-label disclaimer and query times. Embeddings rank candidates locally. Templates generate the answers.",
        ),
    ]:
        with st.container(border=True):
            st.markdown("**" + title + "**")
            st.write(detail)
    st.stop()


def send(text):
    st.session_state.next_question = text


def display(v):
    if v is None:
        return "Unlisted"
    if isinstance(v, list):
        return ", ".join(map(str, v))
    if isinstance(v, bool):
        return "Yes" if v else "No"
    return str(v).replace("_", " ")


def filter_label(key, value):
    if key in ("min_price", "max_price"):
        direction = "From" if key == "min_price" else "Up to"
        return f"{direction} ₹{value:,}"
    if key == "available" and value:
        return "In stock"
    if key == "min_rating":
        return f"★ {value:g} and up"
    if key == "sub_category":
        return str(value)
    return f"{key.replace('_', ' ').capitalize()} · {display(value)}"


def product_details(product):
    """Render a single source record in the shopper's vocabulary."""
    sku = product["product_id"]
    labels = {
        "colour": "Colour",
        "gender": "For",
        "rise": "Waist rise",
        "sizes": "Available sizes",
        "capacity_l": "Capacity (L)",
        "weight_g": "Weight (g)",
        "warranty_months": "Warranty (months)",
        "water_resistant": "Water resistant",
        "battery_life_hours": "Battery life (hours)",
        "fits_laptop_upto_in": "Laptop fit (inches)",
        "wattage_w": "Power (W)",
    }
    facts = {
        "Brand": product["brand"],
        "Category": product["sub_category"],
        "Selling price": f"₹{product['price_inr']:,}",
        "MRP": f"₹{product['mrp_inr']:,}",
    }
    facts.update(
        {
            labels.get(k, k.replace("_", " ").capitalize()): display(v)
            for k, v in product["attributes"].items()
        }
    )
    cells = "".join(
        f"<div><small>{escape(k)}</small><strong>{escape(str(v))}</strong></div>"
        for k, v in facts.items()
    )
    st.markdown(
        f'<span class="proof-source">Catalogue · {escape(sku)}</span>'
        f'<p class="proof-note">{escape(product["description"])}</p>'
        f'<div class="proof-grid">{cells}</div>',
        unsafe_allow_html=True,
    )


def comparison(ids):
    products = [cat.products[k] for k in ids]
    prices = [p["price_inr"] for p in products]
    spread = max(prices) - min(prices)
    sources = ", ".join(escape(k) for k in ids)
    summary = (f"Price range <strong>₹{min(prices):,} – ₹{max(prices):,}</strong>"
               f" · Difference <strong>₹{spread:,}</strong>" if spread
               else f"Same price <strong>₹{prices[0]:,}</strong> each")
    st.markdown(
        f'<div class="comparison-summary">{summary}<br><small>{sources}</small></div>',
        unsafe_allow_html=True,
    )
    fields = sorted(set().union(*(r["attributes"] for r in products)))
    data = {}
    for r in products:
        data[r["product_id"]] = {
            "Product": r["title"],
            "Price": f"₹{r['price_inr']:,}",
            "Stock": display(r["stock_status"]),
            "Rating": display(r["rating"]),
            "Reviews": str(r["review_count"]),
            **{k.replace("_", " ").capitalize(): display(r["attributes"].get(k)) for k in fields},
        }
    table = pd.DataFrame(data)
    if st.toggle("Only show differences", key="differences"):
        table = table[table.nunique(axis=1) > 1]
    st.dataframe(table, width="stretch", height="content", row_height=46)
    st.caption("Each column cites its catalogue ID. Unlisted details are unknown.")


if not history:
    st.markdown(
        '<div class="hero shopping"><b>SAFFRON RETAIL &nbsp; / &nbsp; SHOPPING ASSISTANT</b>'
        '<h1>What are you looking for?</h1>'
        '<p>Ask in English or Hinglish. Compare prices and check the source behind every answer.</p></div>',
        unsafe_allow_html=True,
    )
    st.markdown("#### Try a search")
    for col, (tag, icon, example) in zip(
        st.columns(3),
        [
            ("ON A BUDGET", "sell", "Men’s cotton kurta under ₹1,500"),
            ("COMPARE PRICES", "balance", "Blue running shoe kitne ka hai?"),
            ("DELIVERY", "local_shipping", "Free delivery kitne ke order pe milti hai?"),
        ],
    ):
        with col.container(border=True, key=f"idea-{icon}"):
            st.markdown(f":material/{icon}: &nbsp; **{tag}**")
            if st.button(example, width="stretch", icon=":material/arrow_outward:", icon_position="right"):
                prompt = example
    st.markdown("#### Explore the catalogue")
    with st.container(horizontal=True, key="browseShortcuts"):
        for label in ("Jeans", "Running shoes", "Backpacks", "Wireless earbuds", "All departments"):
            if st.button(label, key="browseHome-" + label):
                prompt = "What do you sell?" if label == "All departments" else "Show " + label
else:
    st.markdown('<div class="conversation">ProofCart <span>Shopping assistant</span></div>', unsafe_allow_html=True)
question = (
    st.chat_input("Find products or ask about policies…", max_chars=350)
    or prompt
    or st.session_state.pop("next_question", None)
)
if question:
    response, state = respond(
        cat, question, history[-1][2] if history else {}, str(len(history) + 1)
    )
    history.append((question, response, state))
    st.session_state.pop("compare", None)
    st.rerun()
for index, (question, r, state) in enumerate(history):
    current = index == len(history) - 1
    if not current:
        with st.expander(f"{index + 1}  ·  {question}"):
            st.text(r["answer_text"])
        continue
    with st.chat_message("user"):
        st.text(question)
    filters = state.get("filters", {})
    if filters and r["cited_product_ids"]:
        st.markdown(
            "".join(
                f'<span class="chip">{escape(filter_label(k, v))}</span>'
                for k, v in filters.items()
            ),
            unsafe_allow_html=True,
        )
    ids = r["cited_product_ids"]
    if state.get("department") and ids:
        department = state["department"]
        st.subheader(r["answer_text"].splitlines()[0])
        st.caption("Choose a product type to see prices. Each ID cites an example from the catalogue.")
        columns = st.columns(2)
        for n,(label,sku) in enumerate(sorted(cat.departments[department].items())):
            with columns[n%2]:
                st.button(label, key=f"department-{index}-{sku}",on_click=send,args=("Show "+label,),width="stretch")
                st.caption(f"Example · {sku}")
    elif state.get("overview") and ids:
        st.subheader("Browse the store")
        st.caption("Pick a category, then choose a product type to see matching items.")
        for sku in ids:
            example = cat.products[sku]
            department = example["category"]
            with st.expander(department):
                st.caption(f"Example · {example['sub_category']} [{sku}]")
                types = sorted({p["sub_category"] for p in cat.products.values() if p["category"] == department})
                for label in types:
                    st.button(label, key=f"browse-{index}-{sku}-{label}", on_click=send,
                              args=("Show " + label,), width="stretch")
    elif not ids:
        if state.get("suggestion"):
            with st.container(border=True):
                st.subheader(r["answer_text"])
                yes, no = st.columns(2)
                yes.button(
                    "Yes",
                    type="primary",
                    key=f"confirm{index}",
                    on_click=send,
                    args=("Yes",),
                    width="stretch",
                )
                no.button("No", key=f"decline{index}", on_click=send, args=("No",), width="stretch")
        elif state.get("outside_catalogue"):
            st.info(r["answer_text"])
            st.caption("Source · RT-03 catalogue brief, section 2")
        elif r["action"] == "refuse":
            st.warning(r["answer_text"])
        else:
            if r["cited_policy_sections"]:
                for section in r["cited_policy_sections"]:
                    with st.container(border=True):
                        st.markdown(
                            f'<span class="proof-source">Store policy · §{escape(section)}</span>',
                            unsafe_allow_html=True,
                        )
                        st.text(cat.policy[section])
            else:
                st.info(r["answer_text"])
    else:
        lines = r["answer_text"].splitlines()
        if len(lines) > len(ids):
            heading = lines.pop(0)
            if r["action"] == "clarify":
                with st.container(border=True):
                    st.markdown("### " + heading)
                    st.caption("Choose an option below or reply with its number.")
                    with st.container(horizontal=True, gap="small"):
                        for offset in range(len(ids)):
                            st.button(str(offset + 1), key=f"quick{index}-{offset}",
                                      on_click=send, args=(str(offset + 1),))
            else:
                st.write(heading)
        if len(ids) > 1:
            if st.toggle(
                "Compare side by side", key="compare", value=question.lower().startswith("compare ")
            ):
                chosen = st.multiselect(
                    "Choose up to three options",
                    ids,
                    default=ids[:2],
                    max_selections=3,
                    format_func=lambda k: f"{ids.index(k) + 1} · {cat.products[k]['title']} [{k}]",
                    key=f"pick{index}",
                )
                if len(chosen) >= 2:
                    comparison(chosen)
                else:
                    st.caption("Choose at least two products.")
        for n, (sku, line) in enumerate(zip(ids, lines)):
            if n % 2 == 0:
                cols = st.columns(2 if len(ids) > 1 else 1)
            product = cat.products[sku]
            stock = product["stock_status"]
            # Alternate animations when Streamlit reuses a card across consecutive turns.
            phase = "Odd" if index % 2 else "Even"
            with cols[n % 2].container(border=True, key=f"pcCard{phase}-slot{n}-{index}"):
                st.markdown(
                    f'<div class="eyebrow">OPTION {n + 1:02} &nbsp; / &nbsp; {sku}</div>',
                    unsafe_allow_html=True,
                )
                st.markdown(f'<div class="product-name">{escape(product["title"])}</div>', unsafe_allow_html=True)
                st.markdown(
                    f'<div class="money">₹{product["price_inr"]:,} &nbsp; <span class="stock {stock}">{display(stock)}</span></div>',
                    unsafe_allow_html=True,
                )
                detail = line.split(" · ", 3)
                if len(detail) > 3:
                    st.write(detail[-1])
                st.caption(
                    f"Rating {display(product['rating'])}  ·  {product['review_count']} reviews"
                )
                if len(ids) > 1:
                    st.button(
                        f"Choose option {n + 1}",
                        key=f"select{index}-{sku}",
                        on_click=send,
                        args=(str(n + 1),),
                        width="stretch",
                    )
                with st.expander("Product details · " + sku):
                    product_details(product)
        if len(ids) > 1 and filters.get("sub_category"):
            for col, text in zip(st.columns(4), ["Cheapest", "Top rated", "In stock only", "Remove budget"]):
                col.button(text, on_click=send, args=(text,), width="stretch")
    status = {"answer":"Answered", "clarify":"Waiting for your reply", "refuse":"No verified answer"}
    label = "Outside our catalogue" if state.get("outside_catalogue") else status[r["action"]]
    if state.get("unlisted"):
        label = "Not listed in the catalogue"
    st.caption(f"{label} · Processed locally in {r['latency_ms']:.1f} ms")
