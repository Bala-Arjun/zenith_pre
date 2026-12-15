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
    for category in set(cat.types.values()):
        r, _ = ask("show " + category)
        assert r["cited_product_ids"] and all(
            cat.products[sku]["sub_category"] == category for sku in r["cited_product_ids"]
        ), category


def validate(cat):
    sys.path.insert(0, str(PACK))
    import evaluate

    rows = [
        json.loads(s)
        for s in (ROOT / "submission/R3_predictions.jsonl").read_text("utf8").splitlines()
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
            assert value(cat.products[claim["product_id"]], claim["field"]) == claim["value"]
    print("150 predictions validated against source records.")


def ui():
    app = AppTest.from_file(str(Path(__file__).with_name("app.py")), default_timeout=45).run()
    assert not app.exception
    app.chat_input[0].set_value("blue running shoe price").run()
    assert not app.exception and len(app.expander) >= 2
    app.chat_input[0].set_value("1").run()
    assert app.session_state["history"][-1][1]["action"] == "answer"
    app.radio[0].set_value("Evaluation").run()
    assert not app.exception and len(app.dataframe) == 1
    print("Streamlit conversation and report passed.")


if __name__ == "__main__":
    cat = Catalog()
    regressions(Catalog(False))
    generate(cat, "dev")
    generate(cat, "test")
    validate(cat)
    reports = ROOT / "reports"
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
