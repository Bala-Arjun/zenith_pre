import csv
import json
import re
import sqlite3
from pathlib import Path

ROOT = Path(__file__).parent
ALIASES = dict(sneakers="shoes", shoe="shoes", trainers="shoes", jogging="running",
               rainproof="waterproof", bags="backpack", bag="backpack", rucksack="backpack",
               backpacks="backpack", shirts="shirt", jackets="jacket")
TOPICS = {"returns": r"returns?|refunds?", "shipping": r"shipping|delivery|ship",
          "warranty": r"warrant(?:y|ies)"}
FILLER = set("i me my we a an the is are there have you do can could would please show find want need looking for of in any some with and that which what how much does cost price available stock recommend suggest products options only them ones about get buy give to".split())
PRICE = re.compile(r"\b(under|below|less than|up to|upto|at most|max|within|over|above|at least|budget)\s*(\d+)\b")
OPS = {"over": ">", "above": ">", "at least": ">=", "under": "<", "below": "<", "less than": "<"}


def database(folder=ROOT):
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute("""CREATE TABLE products(id TEXT PRIMARY KEY COLLATE NOCASE,
        name TEXT, category TEXT, price INTEGER CHECK(price>=0),
        stock INTEGER CHECK(stock>=0), features TEXT) STRICT""")
    with (folder / "products.csv").open(encoding="utf-8-sig", newline="") as file:
        for item in csv.DictReader(file):
            values = [item[k].strip() for k in "id name category price stock features".split()]
            if not all(values[:3]):
                raise ValueError("Missing product identity")
            values[2] = values[2].lower()
            values[3:5] = [v or None for v in values[3:5]]
            values[5] = "|".join(x.strip().lower() for x in values[5].split("|"))
            db.execute("INSERT INTO products VALUES(?,?,?,?,?,?)", values)
    db.execute("CREATE TABLE policies(topic TEXT PRIMARY KEY, body TEXT)")
    policies = json.loads((folder / "policies.json").read_text(encoding="utf-8-sig"))
    db.executemany("INSERT INTO policies VALUES(?,?)", policies.items())
    return db


def verify(db, table, claim):
    if table not in ("products", "policies"):
        return False
    key = "id" if table == "products" else "topic"
    source = db.execute(f"SELECT * FROM {table} WHERE {key}=?", (claim.get(key),)).fetchone()
    return source is not None and dict(source) == claim


def answer(db, query, previous="", rank=None):
    def reply(text, kind="clarify", rows=(), context=""):
        claims = [dict(row) for row in rows]
        if any(not verify(db, kind, c) for c in claims):
            return reply("Source verification failed.", "decline")
        return dict(text=text, kind=kind, claims=claims, context=context)

    q = query.lower().strip().rstrip("?.!")
    topics = [k for k, pattern in TOPICS.items() if re.search(rf"\b(?:{pattern})\b", q)]
    if topics:
        rows = [db.execute("SELECT * FROM policies WHERE topic=? AND trim(body)!=''", (k,)).fetchone() for k in topics]
        if not all(rows):
            return reply("I couldn't verify the requested terms.", "decline")
        return reply("General store terms only. Individual eligibility is unverified.", "policies", rows)

    q = re.sub(r"(?<=\d),(?=\d{3}\b)", "", q)
    q = re.sub(r"₹|\b(?:rs\.?|inr)\s*(?=\d)|\brupees\b", " ", q)
    q = " ".join(q.replace("-", " ").split()).replace("water proof", "waterproof")
    q = " ".join(ALIASES.get(w,w) for w in q.split())
    categories = {r[0] for r in db.execute("SELECT DISTINCT category FROM products")}
    features = {s for r in db.execute("SELECT DISTINCT features FROM products") for s in r[0].split("|") if s}
    where, params = [], []

    def price(match):
        where.append("price " + OPS.get(match[1], "<=") + " ?")
        params.append(int(match[2]))
        return " "

    if re.search(r"\d{12,}", q):
        return reply("Please use a smaller whole-rupee budget.")
    rest = PRICE.sub(price, q)
    ids = re.findall(r"\bp\d+\b", rest)
    rest = re.sub(r"\bp\d+\b", "", rest)

    def extract(words):
        nonlocal rest
        found = []
        for word in sorted(words, key=len, reverse=True):
            rest, count = re.subn(rf"\b{re.escape(word)}\b", " ", rest)
            if count:
                found.append(word)
        return found

    cats, attrs = extract(categories), extract(features)
    unknown = [w for w in rest.split() if w not in FILLER]
    if unknown:
        return reply("I can't verify “" + " ".join(unknown) + "”. Try a listed category, feature or ID.", "decline")
    if len(cats) + len(ids) > 1:
        return reply("Please choose one category or one product ID.")
    if not cats and not ids:
        if previous and (attrs or where):
            cats = [previous]
        else:
            return reply("Which category should I search? Include your features and budget.")
    if ids:
        where.append("id = ?")
        params.append(ids[0])
    else:
        where.extend(["category = ?", "stock > 0", "price IS NOT NULL"])
        params.append(cats[0])
    for attr in attrs:
        where.append("instr('|' || features || '|', ?) > 0")
        params.append("|" + attr + "|")
    rows = db.execute("SELECT * FROM products WHERE " + " AND ".join(where) + " ORDER BY price,id", params).fetchall()
    context = cats[0] if cats else ""
    if not rows:
        return reply("No confirmed match. Try another feature, budget or ID.", "decline", context=context)
    if rank and len(rows) > 1:
        order = rank(query, rows)
        if sorted(order) == list(range(len(rows))):
            rows = [rows[i] for i in order]
    label = "Product record" if ids else f"{len(rows)} confirmed in stock · {context}"
    return reply(label + (" · showing 6" if len(rows)>6 else ""), "products", rows[:6], context)
