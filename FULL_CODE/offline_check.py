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

    cat = Catalog()
    assert len(cat.products) == 5000 and len(cat.policy) == 30
    assert cat.ranker is not None, "Run setup_data.py while online to cache MiniLM."
    assert respond(cat, "show running shoes")[0]["cited_product_ids"]
    regressions(Catalog(False))
    validate(cat)
    ui()
    print(
        f"PASS | Python {sys.version.split()[0]} | {Path(__file__).parent} | local model, catalogue, chat, comparison and dashboard"
    )


if __name__ == "__main__":
    main()
