"""Local regression checks plus the organizer's unmodified dev evaluator."""

import csv
import json
import os
import subprocess
import sys
from pathlib import Path

from predict import generate
from proofcart import DATA, Catalog, respond, value, verified
from setup_data import PACK, ROOT
from streamlit.testing.v1 import AppTest


def regressions(cat):
    for query in ("what is the material and rating of jeans", "jeans ka material aur rating batao"):
        prompt, pending = respond(cat, query)
        assert prompt["action"] == "clarify" and len(pending["choices"]) >= 2
        for choice in ("the second one", "I meant option 2", "dusra wala", "doosri wali"):
            answer, _ = respond(cat, choice, pending)
            assert answer["cited_product_ids"] == [pending["choices"][1]], choice
            assert {"material", "rating"} <= {f["field"] for f in answer["stated_facts"]}
            assert verified(cat, answer)
    for item in ("laptop", "phone", "TV", "medicines", "groceries", "jewellery", "vehicles"):
        for query in (f"mereko {item} chaiye", f"mujhe ek {item} chahiye hai", f"{item} dikhao"):
            reply, state = respond(cat, query)
            assert state.get("outside_catalogue") and reply["answer_text"].startswith("No,"), query
    for item, category in (("laptop sleeve", "Laptop Sleeves"), ("laptop backpack", "Backpacks")):
        reply, state = respond(cat, f"mereko {item} chaiye")
        assert reply["cited_product_ids"] and state["filters"]["sub_category"] == category
    for query, expected in (
        ("Would you mind showing me backpacks that are in stock right now under 2500?",
         {"sub_category": "Backpacks", "available": True, "max_price": 2499}),
        ("Bhai mujhe jeans dikhao jo stock mein ho aur rating kam se kam 4 ho aur 2000 se zyada nahi hona chahiye",
         {"sub_category": "Jeans", "available": True, "min_rating": 4, "max_price": 2000}),
        ("I was wondering if you could show me black jeans but I don't want to spend more than 2k",
         {"sub_category": "Jeans", "colour": "black", "max_price": 2000}),
    ):
        answer, state = respond(cat, query)
        assert answer["action"] == "answer" and state["filters"] == expected, query
    if not cat.ranker:
        prompt, pending = respond(cat, "something for my next trip under 2k")
        assert prompt["action"] == "clarify" and pending["waiting"]["max_price"] == 1999
    for category in sorted(set(cat.types.values())):
        for template in (
            "hey can you help me find some {} please",
            "bhai mujhe kuch {} dikha do na",
            "kya aapke paas {} mil sakte hain",
        ):
            query = template.format(category)
            result, _ = respond(cat, query)
            ids = result["cited_product_ids"]
            assert result["action"] == "answer" and ids and verified(cat, result), query
            assert all(cat.products[k]["sub_category"] == category for k in ids), query
    for query, limit, colour in (
        ("I'd like to see a pair of black jeans, my budget is Rs.2k", 2000, "black"),
        ("bhai mujhe laal kurta chahiye 1500 ke budget mein", 1500, "red"),
        ("I need a backpack that costs less than 2000", 1999, None),
        ("mujhe jeans chahiye 1500 se zyada nahi", 1500, None),
    ):
        result, state = respond(cat, query)
        assert result["action"] == "answer" and state["filters"]["max_price"] == limit, query
        for sku in result["cited_product_ids"]:
            row = cat.products[sku]
            assert row["price_inr"] <= limit and (not colour or value(row, "colour") == colour), query
    assert respond(cat, "shampoo pasand nahi aaya return kar du?")[0]["cited_policy_sections"]
    assert respond(cat, "jeans nahi chahiye")[0]["action"] == "refuse"
    assert respond(cat, "can you please tell me the price of jeans")[0]["action"] == "clarify"

    for query, category, metric, low, high in (
        ("most reviewed jeans under Rs.2k", "Jeans", "review_count", 0, 1999),
        ("running shoes biggest savings", "Running Shoes", "discount_inr", 0, 10**9),
        ("jeans 1k se 2k tak sabse zyada reviews", "Jeans", "review_count", 1000, 2000),
        ("kurta 1500 rupees tak sabse zyada bachat", "Kurtas", "discount_inr", 0, 1500),
    ):
        result, _ = respond(cat, query)
        candidates = [r for r in cat.products.values()
                      if r["sub_category"] == category and low <= r["price_inr"] <= high]
        candidates.sort(key=lambda r: (-value(r, metric), r["price_inr"], r["product_id"]))
        assert result["action"] == "answer" and verified(cat, result), query
        assert result["cited_product_ids"] == [r["product_id"] for r in candidates[:6]], query

    for query, size in (("size 32 jeans","32"),("running shoes size 8","UK 8")):
        result, state=respond(cat,query)
        assert result["action"]=="answer" and result["cited_product_ids"]
        assert all(size in cat.products[k]["attributes"]["sizes"] for k in result["cited_product_ids"])
    result,state=respond(cat,"naaku blue jeans 2000 lopu kavali")
    assert state["filters"]=={"colour":"blue","sub_category":"Jeans","max_price":2000}
    result,state=respond(cat,"show running shoes rated 4.5 and above")
    assert result["action"]=="answer" and state["filters"]["min_rating"]==4.5
    assert all(cat.products[k]["rating"]>=4.5 for k in result["cited_product_ids"])
    best,_=respond(cat,"top rated",state)
    assert best["action"]=="answer"
    assert cat.products[best["cited_product_ids"][0]]["rating"]==max(
        r["rating"] for r in cat.search(state["filters"]))
    high,_=respond(cat,"jeans price high to low")
    assert high["stated_prices"][0]["price_inr"]==max(
        r["price_inr"] for r in cat.search({"sub_category":"Jeans"}))
    _, previous = respond(cat, "jeans")
    for query in ("bootcut jeans", "bellbottom jeans", "bell bottom jeans", "bell-bottom jeans", "show holographic backpacks"):
        reply,previous=respond(cat,query,previous)
        assert previous.get("unlisted") and "listed in our catalogue" in reply["answer_text"], query
        assert reply["action"]=="refuse" and not reply["cited_product_ids"]
    assert respond(cat,"slim jeans")[0]["action"]=="answer"
    for phrase in ("kya hai", "kya bhejte hai", "aap kya kya bechte ho?", "kya milta hai"):
        response, state = respond(cat, phrase)
        assert state.get("overview") and len(response["cited_product_ids"]) == 10, phrase
    assert respond(cat, "kahan bhejte hai?")[0]["cited_policy_sections"] == ["2.3"]
    for query in ("do u have the blue running shoe", "blue running shoes hai kya",
                  "tumhare paas blue running shoes hai kya", "do you have the Sanchayo NimbusMax steel container set"):
        result, memory = respond(cat,query)
        assert result["action"]=="clarify" and memory["pending"]=="stock_status",query
        assert len({cat.products[k]["stock_status"] for k in memory["choices"]})>1
        picked,_=respond(cat,"2",memory)
        assert picked["action"]=="answer" and picked["cited_product_ids"]==[memory["choices"][1]]
    assert respond(cat,"show blue running shoes")[0]["action"]=="answer"
    _, options=respond(cat,"show blue running shoes")
    assert respond(cat,"what is its price?",options)[0]["action"]=="clarify"
    assert respond(cat, "tumare paas laptop hai kya")[0]["answer_text"] == "No, we don’t sell laptops."
    assert respond(cat, "tumare paas jeans hai kya")[0]["answer_text"].startswith("Yes, we have")
    for unclear in ("tumare paas xyzabc hai kya", "show jeans under 1"):
        assert respond(cat, unclear)[0]["answer_text"] == "Can you please rephrase your request, I don't have a confirmed match for that request"
    for query in ("tere paas laptop hai kya?", "kya aapke pas laptop hai?", "bhai tumhare paas laptops hain?"):
        reply, state = respond(cat, query)
        assert reply["answer_text"] == "No, we don’t sell laptops." and state.get("outside_catalogue")
    assert respond(cat, "tere paas electronics hai kya?")[1]["department"] == "Electronics Accessories"
    for term in ("laptop sleeves", "jeans"):
        reply, state = respond(cat, f"tere paas {term} hai kya?")
        assert reply["cited_product_ids"] and state["filters"]["sub_category"].lower() == term
    for name in cat.departments:
        result, context = respond(cat, "do u sell any " + name)
        assert context.get("department")==name and verified(cat,result),name
        assert all(cat.products[k]["category"]==name for k in result["cited_product_ids"])
    assert respond(cat,"do u sell any electronics")[1]["department"]=="Electronics Accessories"
    assert respond(cat,"show me clothes")[1]["department"]=="Apparel"
    _, prior = respond(cat, "show jeans")
    for question in ("do u sell any medicines", "Do you carry medication?", "medicines"):
        reply, state = respond(cat, question, prior)
        assert reply["action"] == "refuse" and state.get("outside_catalogue")
        assert reply["answer_text"] == "No, we don’t sell medicines."
    assert respond(cat, "show laptop sleeves")[0]["cited_product_ids"]
    assert not respond(cat, "show jeans under 1")[1].get("outside_catalogue")
    for question in ("what do you sell", "what do u sell?", "show me all categories"):
        overview, state = respond(cat, question)
        assert state.get("overview") and verified(cat, overview)
        assert {cat.products[k]["category"] for k in overview["cited_product_ids"]} == {p["category"] for p in cat.products.values()}
    assert respond(cat, "do you sell iPhones?")[0]["action"] == "refuse"
    reply, _ = respond(cat, "bhai mereko kurta dhikao")
    assert reply["action"] == "answer" and reply["cited_product_ids"]
    assert all(cat.products[k]["sub_category"] == "Kurtas" for k in reply["cited_product_ids"])
    for greeting in ("Hi!", "Hello", "hey there", "Namaste"):
        assert "How may I help" in respond(cat, greeting)[0]["answer_text"]
    for typo in ("la dies jeans", "la dies je ans", "la dies shirts"):
        prompt, pending = respond(cat, typo)
        assert prompt["answer_text"].startswith("Did you mean women’s")
        _, pending = respond(cat, "hi", pending)
        confirmed, state = respond(cat, "yes", pending)
        assert confirmed["cited_product_ids"] and state["filters"]["gender"] == "women"
    assert respond(cat, "hello, show jeans")[0]["cited_product_ids"]

    def ask(q, state=None):
        return respond(cat, q, state)

    result, state = ask("Blue running shoe kitne ka hai?")
    assert result["action"] == "clarify"
    picked, _ = ask("2", state)
    assert picked["cited_product_ids"] == [result["cited_product_ids"][1]]
    assert verified(cat, picked)
    picked["stated_prices"][0]["price_inr"] += 1
    assert not verified(cat, picked)
    question, state = ask("under ₹2000")
    assert question["action"] == "clarify"
    options, state = ask("show running shoes", state)
    assert options["action"] == "answer" and state["filters"]["max_price"] == 1999
    assert ask("English willow bat price")[0]["action"] == "clarify"
    _, state = ask("men's cotton kurta dikhao")
    _, state = ask("under ₹1,500", state)
    best, state = ask("inme sabse sasta", state)
    expected = [
        p["price_inr"]
        for p in cat.products.values()
        if p["sub_category"] == "Kurtas"
        and value(p, "material") == "cotton"
        and value(p, "gender") == "men"
        and p["price_inr"] < 1500
    ]
    assert best["stated_prices"][0]["price_inr"] == min(expected)
    assert state["filters"]["max_price"] == 1499
    for q in (
        "Waterproof running shoes",
        "Moonbrand running shoes",
        "show laptops",
        "EMI available?",
        "Trailnest DriftAir pink running shoe water resistant hai?",
        "SKU-INVALID",
    ):
        assert ask(q)[0]["action"] == "refuse", q
    assert ask("free delivery")[0]["cited_policy_sections"] == ["2.1"]
    assert ask("show running shoes")[0]["action"] == "answer"
    for phrase, lo, hi in [
        ("above 2000", 2001, None),
        ("over 2k", 2001, None),
        ("at least 2000", 2000, None),
        ("1500 se zyada", 1501, None),
        ("between 1k and 2.5k", 1000, 2500),
        ("from 1500 to 3000", 1500, 3000),
        ("under 2000", 0, 1999),
        ("up to 2000", 0, 2000),
    ]:
        r, s = ask("show running shoes " + phrase)
        assert r["action"] == "answer", phrase
        assert (
            s["filters"].get("min_price", 0) == lo
            and s["filters"].get("max_price") == hi
        )
        expected = {
            k
            for k, p in cat.products.items()
            if p["sub_category"] == "Running Shoes"
            and lo <= p["price_inr"] <= (hi or 10**9)
        }
        assert {p["product_id"] for p in cat.search(s["filters"])} == expected, phrase
    _, s = ask("show running shoes above 1000")
    _, s = ask("under 3000", s)
    _, s = ask("neele", s)
    _, s = ask("in stock only", s)
    assert s["filters"]["colour"] == "blue" and s["filters"]["available"]
    assert all(cat.products[k]["stock_status"] != "out_of_stock" for k in s["choices"])
    assert ask("under 500", s)[0]["action"] == "clarify"
    assert ask("compare 1 and 1", s)[0]["action"] == "clarify"
    pair, after = ask("compare 1 and 2", s)
    assert (
        set(pair["cited_product_ids"]) == set(s["choices"][:2])
        and len(pair["cited_product_ids"]) == 2
    )
    _, after = ask("remove budget", after)
    assert "min_price" not in after["filters"] and "max_price" not in after["filters"]
    assert ask("start over", after)[1] == {}
    state = {}
    for phrase in (
        "womens jeans",
        "womenssa jeans",
        "womena jeans",
        "womans jeans",
        "women’s jeans",
        "female jeasn",
        "ladies jeans",
        "ladies jeans",
    ):
        answer, state = ask(phrase, state)
        assert answer["action"] == "answer" and answer["cited_product_ids"], phrase
        assert all(
            cat.products[k]["sub_category"] == "Jeans"
            and value(cat.products[k], "gender") == "women"
            for k in answer["cited_product_ids"]
        )
    for typo, canonical in [
        ("womans runnning shooes", "women running shoes"),
        ("bluue backpaks", "blue backpacks"),
        ("cottn shirts", "cotton shirts"),
        ("tshrits", "t-shirts"),
        ("mens slim fit jeasn", "men slim jeans"),
        ("wirless earbds", "wireless earbuds"),
        ("air fryres", "air fryers"),
        ("eletric kettles", "electric kettles"),
        ("ygoa mats", "yoga mats"),
        ("calcluators", "calculators"),
        ("sunscren", "sunscreen"),
        ("buildng blocks", "building blocks"),
    ]:
        actual, filters = ask(typo)
        expected, correct = ask(canonical)
        assert (
            actual["cited_product_ids"]
            and filters == correct
            and actual["action"] == expected["action"]
        ), typo
    for unsupported in (
        "bootcut jeans",
        "bell bottom jeans",
        "UnknownBrand backpacks",
        "waterproof shoes",
    ):
        assert ask(unsupported, state)[0]["action"] == "refuse", unsupported
    # Repeating a category refines the active search unless explicitly reset.
    _, memory = ask("men's cotton kurta under 1500")
    for q in ("show blue kurtas under 1500", "show blue kurtas"):
        reply, memory = ask(q, memory)
        assert reply["action"] == "answer" and reply["cited_product_ids"]
        for sku in reply["cited_product_ids"]:
            item = cat.products[sku]
            assert item["price_inr"] < 1500
            assert all(
                value(item, k) == v
                for k, v in {
                    "gender": "men",
                    "material": "cotton",
                    "colour": "blue",
                }.items()
            )
    _, changed = ask("linen kurtas instead", memory)
    assert (
        changed["filters"]["material"] == "linen"
        and changed["filters"]["colour"] == "blue"
    )
    _, cleared = ask("any material", memory)
    assert (
        "material" not in cleared["filters"] and cleared["filters"]["max_price"] == 1499
    )
    _, fresh = ask("new search for kurtas", memory)
    assert fresh["filters"] == {"sub_category": "Kurtas"}
    for q in (
        "blue running shoe price",
        "show me the price of the blue running shoe",
        "could you tell me the price of blue running shoes?",
        "mujhe blue running shoes ka daam batao",
    ):
        reply, choice = ask(q, memory)
        assert reply["action"] == "clarify" and len(choice["choices"]) >= 2, q
        assert (
            "material" not in choice["filters"] and "max_price" not in choice["filters"]
        )
        assert ask("second", choice)[0]["cited_product_ids"] == [choice["choices"][1]]
    assert ask("show blue running shoes", choice)[0]["action"] == "answer"
    assert ask("show blue running shoes in stock only")[0]["action"] == "answer"
    stock, _ = ask("kadamb luma pro navy chappal in stock?")
    assert (
        stock["action"] == "answer"
        and stock["stated_facts"][0]["value"] == "out_of_stock"
    )
    for query in (
        "show me the price of mens jeans",
        "show me the material of mens jeans",
        "what fit are the mens jeans",
    ):
        prompt, context = ask(query)
        assert prompt["action"] == "clarify" and prompt["answer_text"].splitlines()[
            0
        ].endswith("?")
        selected, _ = ask("1", context)
        assert (
            selected["action"] == "answer"
            and selected["cited_product_ids"] == context["choices"][:1]
        )
    assert ask("show mens jeans")[0]["action"] == "answer"
    assert ask("show prices of mens jeans")[0]["action"] == "answer"
    assert (
        ask("kalamkar tidal fit fountain pen 20 wala pack kitne ka")[0]["action"]
        == "answer"
    )
    _, prior = ask("Men’s cotton kurta under ₹1,500")
    proposal, pending = ask("manns jeans", prior)
    assert proposal["answer_text"] == "Did you mean men’s jeans?"
    assert proposal["action"] == "clarify" and not proposal["cited_product_ids"]
    for reply in ("yes", "haan"):
        confirmed, context = ask(reply, pending)
        assert context["filters"] == {"gender": "men", "sub_category": "Jeans"}
        assert confirmed["cited_product_ids"]
    assert ask("no", pending)[1] == {}
    assert ask("women jeans", pending)[1]["filters"]["gender"] == "women"
    assert ask("manns shirts")[0]["action"] == "clarify"
    for category in set(cat.types.values()):
        short, _ = ask("can u show " + category)
        assert short["action"] == "answer" and short["cited_product_ids"], category
        assert all(cat.products[k]["sub_category"] == category for k in short["cited_product_ids"])
        first, context = ask(category)
        repeated, _ = ask(category, context)
        assert (
            first["cited_product_ids"]
            and first["cited_product_ids"] == repeated["cited_product_ids"]
        ), category
        r, _ = ask("show " + category)
        assert r["cited_product_ids"] and all(
            cat.products[sku]["sub_category"] == category
            for sku in r["cited_product_ids"]
        ), category


def retrieval_report(reports):
    """Evaluate only after prediction. No test labels are used."""
    predictions = {r["question_id"]: r for r in map(json.loads, (reports / "dev.jsonl").read_text("utf8").splitlines())}
    hits = citations = queries = first_hits = 0
    for line in (DATA / "questions_dev_truth.jsonl").read_text("utf-8-sig").splitlines():
        truth = json.loads(line)
        # Refusals can identify a real product with an unlisted attribute.
        if truth["expected_action"] not in ("answer", "clarify"):
            continue
        relevant = set(truth["clarify_candidate_ids"] if truth["expected_action"] == "clarify"
                       else truth["acceptable_product_ids"])
        if not relevant:
            continue
        ids = predictions[truth["question_id"]]["cited_product_ids"]
        queries += 1
        first_hits += int(bool(ids) and ids[0] in relevant)
        hits += sum(sku in relevant for sku in ids)
        citations += len(ids)
    report = dict(queries=queries, first_hits=first_hits, hits=hits, citations=citations)
    (reports / "retrieval.json").write_text(json.dumps(report), encoding="utf8")
    print("Development retrieval:", report)


def validate(cat):
    sys.path.insert(0, str(PACK))
    import evaluate

    rows = [
        json.loads(s)
        for s in (ROOT / "submission/R3_predictions.jsonl")
        .read_text("utf8")
        .splitlines()
    ]
    with (DATA / "questions_test.csv").open(encoding="utf-8-sig") as f:
        ids = [q["question_id"] for q in csv.DictReader(f)]
    assert [r["question_id"] for r in rows] == ids and len(set(ids)) == 150
    evaluate.validate_submission(list(enumerate(rows, 1)))
    for r in rows:
        assert set(r["cited_policy_sections"]) <= cat.policy.keys()
        assert set(r["cited_product_ids"]) <= cat.products.keys()
        for price in r["stated_prices"]:
            sku = price["product_id"]
            assert (
                sku in r["cited_product_ids"]
                and price["price_inr"] == cat.products[sku]["price_inr"]
            )
            assert f"[{sku}] · ₹{price['price_inr']:,}" in r["answer_text"]
        for claim in r["stated_facts"]:
            assert claim["product_id"] in r["cited_product_ids"]
            assert (
                value(cat.products[claim["product_id"]], claim["field"])
                == claim["value"]
            )
    print("150 predictions validated against source records.")


def ui():
    app = AppTest.from_file(
        str(Path(__file__).with_name("app.py")), default_timeout=45
    ).run()
    assert not app.exception
    app.chat_input[0].set_value("do u sell any electronics").run()
    next(b for b in app.button if b.label=="Chargers").click().run()
    assert app.session_state["history"][-1][2]["filters"]["sub_category"]=="Chargers"
    next(b for b in app.button if "New conversation" in b.label).click().run()
    app.chat_input[0].set_value("what do you sell?").run()
    assert not app.exception and len(app.expander)==10
    next(b for b in app.button if b.label=="Jeans").click().run()
    assert app.session_state["history"][-1][2]["filters"]["sub_category"]=="Jeans"
    next(b for b in app.button if "New conversation" in b.label).click().run()
    app.chat_input[0].set_value("blue running shoe price").run()
    assert not app.exception and len(app.expander) >= 2
    app.toggle[0].set_value(True).run()
    assert not app.exception and len(app.dataframe) == 1
    app.toggle[1].set_value(True).run()
    assert not app.exception and len(app.dataframe) == 1
    assert any("Which product" in m.value for m in app.markdown)
    app.button(key="quick0-0").click().run()
    assert app.session_state["history"][-1][1]["action"] == "answer"
    app.chat_input[0].set_value("SKU-1ZMXLG4J").run()
    assert not app.exception and not app.json
    assert any(
        "SKU-1ZMXLG4J" in m.value
        and "Waist rise" in m.value
        and "stretch denim" in m.value
        for m in app.markdown
    )
    app.chat_input[0].set_value("free delivery").run()
    assert any("Store policy · §2.1" in m.value for m in app.markdown)
    app.chat_input[0].set_value("Men’s cotton kurta under ₹1,500").run()
    app.chat_input[0].set_value("manns jeans").run()
    assert any("Did you mean men’s jeans?" in h.value for h in app.subheader)
    next(b for b in app.button if b.label == "Yes").click().run()
    assert app.session_state["history"][-1][2]["filters"] == {
        "gender": "men",
        "sub_category": "Jeans",
    }
    app.chat_input[0].set_value("manns jeans").run()
    next(b for b in app.button if b.label == "No").click().run()
    assert not app.exception and app.session_state["history"][-1][2] == {}
    app.radio(key="workspace").set_value("Evaluation").run()
    assert not app.exception and len(app.dataframe) == 1
    app.radio(key="workspace").set_value("How it works").run()
    assert not app.exception
    print("Streamlit conversation and report passed.")


if __name__ == "__main__":
    cat = Catalog()
    regressions(Catalog(False))
    generate(cat, "dev")
    generate(cat, "test")
    validate(cat)
    reports = ROOT / "reports"
    retrieval_report(reports)
    subprocess.run(
        [
            sys.executable,
            str(PACK / "evaluate.py"),
            "--submission",
            str(reports / "dev.jsonl"),
            "--truth",
            str(DATA / "questions_dev_truth.jsonl"),
            "--out",
            str(reports / "dev_score.json"),
            "--details",
        ],
        check=True,
        cwd=PACK,
        env=dict(os.environ, PYTHONUTF8="1"),
    )
    ui()
