import os
import streamlit as st
from proofcart import answer, database, verify

st.set_page_config(page_title="ProofCart · Retail", page_icon="🛒")
st.markdown("""<style>
.stApp {background:#f6f8f5;color:#162f2c}
[data-testid=stSidebar]{background:#e7efe9}
.stMainBlockContainer{padding-top:3rem;max-width:850px}
.banner{background:#103c35;color:white;padding:30px;border-radius:20px;margin-bottom:20px}
.banner small{letter-spacing:3px;color:#bbefb3;font-weight:bold}
.banner h1{color:white;font-size:2.5rem;letter-spacing:-1px}
[data-testid=stVerticalBlockBorderWrapper]{background:white}
</style>""", unsafe_allow_html=True)
db = database()
rank = None
if os.getenv("PROOFCART_EMBED"):
    from semantic import make_ranker
    rank = st.cache_resource(make_ranker)(os.environ["PROOFCART_EMBED"])

history = st.session_state.setdefault("history", [])
prompt = None
with st.sidebar:
    st.header("ProofCart")
    st.caption("WINNERS EXE   /   RT-03")
    if st.button("＋  New conversation", use_container_width=True):
        history.clear()
    st.divider()
    st.subheader("Browse the catalog")
    for category, count in db.execute("SELECT category,count(*) FROM products GROUP BY category ORDER BY category"):
        if st.button(f"{category.title()}   ·   {count}", use_container_width=True):
            prompt = category
    st.subheader("Store policies")
    for topic in ["Returns","Shipping","Warranty"]:
        if st.button(topic, use_container_width=True):
            prompt = topic
    st.caption("Sample data • Local SQLite" + (" • FAISS" if rank else ""))
    st.caption("Follow-ups reuse the category only. Repeat any features and budget you want to keep.")

st.markdown("""<div class="banner"><small>PROOFCART &nbsp; / &nbsp; SHOPPING ASSISTANT</small>
<h1>What are you looking for?</h1>Ask about a product, set a budget or check a store policy.</div>""", unsafe_allow_html=True)
st.caption("Demo catalog and fictional store policies · Open a source below any result to check its details.")
if not history:
    for example in ("Waterproof running shoes under ₹2,000?", "Black backpacks up to ₹2,000", "What is your return policy?"):
        if st.button("↗   " + example):
            prompt = example
prompt = st.chat_input("Try a feature, price limit or product ID…", max_chars=400) or prompt
if prompt:
    context = history[-1][1]["context"] if history else ""
    history.append((prompt, answer(db, prompt, context, rank)))
for question, result in history:
    with st.chat_message("user"):
        st.text(question)
    with st.chat_message("assistant", avatar="🛒"):
        if any(not verify(db,result["kind"],c) for c in result["claims"]):
            st.warning("Source changed. Please search again.")
            continue
        st.text(result["text"])
        for c in result["claims"]:
            with st.container(border=True):
                if "id" in c:
                    left, right = st.columns([3,1])
                    left.subheader(c["name"])
                    right.subheader(f"₹{c['price']:,}" if c["price"] is not None else "Unpriced")
                    stock = "Stock unknown" if c["stock"] is None else f"{c['stock']} in stock"
                    st.caption(stock + "   •   " + (c["features"].replace("|","   •   ") or "Features unknown"))
                    source = "products.csv · " + c["id"]
                else:
                    st.subheader(c["topic"].title())
                    st.text(c["body"])
                    source = "policies.json · " + c["topic"]
                with st.expander("✓  Verified source  /  " + source):
                    st.json(c)
db.close()
