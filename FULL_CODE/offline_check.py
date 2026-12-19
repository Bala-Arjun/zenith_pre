"""Run a preflight without downloading files or changing predictions."""

import sys
from pathlib import Path


def offline(event, args):
    if event in {"socket.connect", "socket.getaddrinfo", "socket.sendto"}:
        host = args[0] if event == "socket.getaddrinfo" else args[1][0]
        if host in ("127.0.0.1", "::1", "localhost"):
            return
        raise RuntimeError("Offline preflight blocked network access")


def main():
    sys.addaudithook(offline)

    from check import regressions, ui, validate
    from proofcart import Catalog, respond
    from purpose_checks import check_purposes
    from intent_checks import evaluate

    cat = Catalog()
    assert len(cat.products) == 5000 and len(cat.policy) == 30
    assert cat.ranker is not None, "Run setup_data.py while online to cache MiniLM."
    assert not evaluate(cat)
    for query in ("something for gym", "something for hair", "something for running and walking"):
        prompt, pending = respond(cat, query)
        assert prompt["action"] == "clarify" and "suggestion" not in pending
    _, pending = respond(cat, "something for running under 3k")
    assert respond(cat, "haan", pending)[1]["filters"]["max_price"] == 2999
    assert respond(cat, "show running shoes")[0]["cited_product_ids"]
    for query, category, limit in (
        ("I need something to boil water under 2k", "Electric Kettles", 1999),
        ("mujhe baal sukhane ke liye kuch chahiye 2000 tak", "Hair Dryers", 2000),
        ("something to keep my room warm under 5k", "Room Heaters", 4999),
    ):
        prompt, pending = respond(cat, query)
        assert prompt["action"] == "clarify" and not prompt["cited_product_ids"]
        assert "suggestion" in pending, query
        assert respond(cat, "no", pending)[1] == {}
        answer, state = respond(cat, "haan", pending)
        assert answer["action"] == "answer" and answer["cited_product_ids"]
        assert state["filters"]["max_price"] == limit
        for sku in answer["cited_product_ids"]:
            item = cat.products[sku]
            assert item["sub_category"] == category and item["price_inr"] <= limit
    prompt, pending = respond(cat, "something to charge my phone on the go under 1500")
    assert prompt["action"] == "clarify" and "suggestion" not in pending
    assert respond(cat, "chargers", pending)[1]["filters"]["max_price"] == 1499
    check_purposes(cat)
    rules = Catalog(False)
    check_purposes(rules)
    regressions(rules)
    validate(cat)
    ui()
    print(
        f"PASS | Python {sys.version.split()[0]} | {Path(__file__).parent} | local model, catalogue, chat, comparison and dashboard"
    )


if __name__ == "__main__":
    main()
