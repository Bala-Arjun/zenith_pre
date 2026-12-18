"""ProofCart searches only the official snapshot. No labels enter this module."""

import json
import re
import sqlite3
from collections import defaultdict
from time import perf_counter

from language import ALIASES, ATTRS, FIELDS, clean, correct_terms, parse, policy, purpose_query
from setup_data import MODEL, PACK
from purposes import matches as purpose_matches

DATA = PACK / "data"


def value(row, key):
    if key == "discount_inr":
        return row["mrp_inr"] - row["price_inr"]
    return row.get(key, row["attributes"].get(key))


class Catalog:
    def __init__(self, semantic=True):
        rows = [
            json.loads(s)
            for s in (DATA / "catalogue.jsonl").read_text("utf8").splitlines()
        ]
        self.products = {r["product_id"]: r for r in rows}
        self.departments = defaultdict(dict)
        for row in rows:
            if row["stock_status"] != "out_of_stock":
                self.departments[row["category"]].setdefault(row["sub_category"], row["product_id"])
        self.department_names = {}
        for name in self.departments:
            parts = name.lower().split(" & ")
            for term in [*parts, " ".join(parts), " and ".join(parts)]:
                self.department_names[term] = name
        for name, aliases in {
            "Apparel": ["clothes", "clothing", "fashion", "garments", "kapde", "kapdey"],
            "Electronics Accessories": ["electronics", "electronic", "electronic accessories", "gadgets"],
            "Footwear": ["shoes", "footwear products", "joote"],
            "Small Appliances": ["appliances", "home appliances", "kitchen appliances"],
            "Sports & Fitness": ["sports equipment", "fitness gear", "gym equipment"],
            "Stationery & Office": ["office supplies", "stationary", "school supplies"],
            "Home & Kitchen": ["home decor", "kitchenware", "household"],
            "Beauty & Personal Care": ["beauty care", "personal grooming"],
            "Bags & Luggage": ["travel bags"],
            "Toys & Games": ["toys for kids", "kids toys"],
        }.items():
            if name in self.departments:
                self.department_names.update(dict.fromkeys(aliases, name))
        if len(self.products) != 5000:
            raise ValueError("Expected 5,000 distinct product IDs")
        sections = (DATA / "policy.md").read_text("utf8").split("### ")[1:]
        self.policy = {
            s.split()[0]: s.split("\n", 1)[1]
            .split("\n## ")[0]
            .strip()
            .replace("**", "")
            for s in sections
        }
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.execute(
            "CREATE TABLE items(product_id TEXT PRIMARY KEY, brand, line, sub_category, price, stock)"
        )
        self.brands = sorted({r["brand"].lower() for r in rows})
        self.lines = sorted({r["title"].split()[1].lower() for r in rows})
        self.variants = defaultdict(set)
        self.types = ALIASES.copy()
        for r in rows:
            _, line, third, *_ = r["title"].lower().split() + [""]
            if re.fullmatch(r"[xs]\d+|[1-9]00", third):
                self.variants[line].add(third)
            cat = r["sub_category"]
            term = clean(cat)
            self.types[term] = cat
            if term.endswith("s") and term != "jeans":
                self.types[term[:-1]] = cat
            self.db.execute(
                "INSERT INTO items VALUES(?,?,?,?,?,?)",
                (
                    r["product_id"],
                    r["brand"].lower(),
                    line,
                    cat,
                    r["price_inr"],
                    r["stock_status"],
                ),
            )
        self.patterns = sorted(self.types, key=len, reverse=True)
        self.attrs = {
            k: sorted(
                {str(r["attributes"][k]).lower() for r in rows if k in r["attributes"]},
                key=lambda x: (-len(x), x),
            )
            for k in ATTRS
        }
        known = (
            " ".join(self.patterns)
            + " "
            + " ".join(s for terms in self.attrs.values() for s in terms)
        )
        self.allowed = set(known.split()) | set(
            """
            a an the show me find i want would like do you have sell please what is how much does cost
            any that with for and of in stock only out available under below less than up to upto
            within budget max rs inr rupees cheapest cheap lowest most expensive price rate options
            suggest recommend list get can buy my some these those same this it are there need looking
            hai h ki ka ko ke kya kitne kitna kitni wale wali wala chahiye dikhao dikha do sabse sasti
            sasta saste jo ho andar se kam tak milega milegi konsa kaunsa kaunsi mehenga batao bhi
            inme toh ok color colour plz pls bacchon laptop aana size inch gear pack piece pieces pcs
            ml l litre litres liter jar jars watt watts w mm cm mah spf resistant water bluetooth
            wireless shell steel bag animal set induction compatible dishwasher safe rating material
            above at least between from clear remove no limit zyada jyada upar adhik instead now only rupee
            fabric made which its status tell about ones just also change make them to keep still same other sirf mujhe daam keemat prices brand gender
            fit warranty day off care uk s m xl xxl xs willow cheaper compare versus vs or ya
            minstars toprated ascending descending mostreviewed mostsaved
        """.split()
        )
        self.spellings = sorted(set(known.split()), key=lambda w: (-len(w), w))
        self.names = set(self.brands + self.lines)
        self.protected = self.allowed.union(
            self.names,
            {word for _, pattern in FIELDS for word in re.findall("[a-z]+", pattern)},
            {
                word.lower()
                for row in rows
                for word in re.findall("[A-Z][a-z]+", row["title"].split()[1])
            },
            "free mini plus care case charger refill extra gift external order next deals sale made".split(),
            "where when why which about brand model pink gold silver phone watch apple boat cheap nike sony".split(),
        )
        self.ranker = None
        if semantic and (MODEL / "model_quint8_avx2.onnx").exists():
            from semantic import Ranker

            self.ranker = Ranker()

    def search(self, params):
        if not any(
            k in params for k in ("line", "brand", "sub_category", "product_id")
        ):
            return []
        sql = "SELECT product_id FROM items WHERE price BETWEEN ? AND ?"
        args = [params.get("min_price", 0), params.get("max_price", 10**9)]
        attrs = params.copy()
        for key in ("product_id", "line", "brand", "sub_category"):
            if key in attrs:
                sql += f" AND {key}=?"
                args.append(attrs.pop(key))
        if params.get("available"):
            sql += " AND stock!='out_of_stock'"
        for k in (
            "min_rating",
            "available",
            "min_price",
            "max_price",
            "wireless",
            "min_in",
            "variant",
            "size",
        ):
            attrs.pop(k, None)
        found = []
        for (sku,) in self.db.execute(sql + " ORDER BY price,product_id", args):
            r = self.products[sku]
            if "min_rating" in params and (r["rating"] is None or r["rating"] < params["min_rating"]):
                continue
            if "size" in params and params["size"] not in (value(r, "sizes") or []):
                continue
            if params.get("wireless") and value(r, "connectivity") not in (
                "wireless",
                "bluetooth",
            ):
                continue
            if (
                "variant" in params
                and params["variant"] != r["title"].lower().split()[2]
            ):
                continue
            if (
                "min_in" in params
                and (value(r, "fits_laptop_upto_in") or 0) < params["min_in"]
            ):
                continue
            if all(
                value(r, k) == v or str(value(r, k)).lower() == v
                for k, v in attrs.items()
            ):
                found.append(r)
        return found


def verified(cat, result):
    """Gate structured claims before any client or export sees them."""
    ids = result["cited_product_ids"]
    if (
        not set(ids) <= cat.products.keys()
        or not set(result["cited_policy_sections"]) <= cat.policy.keys()
    ):
        return False
    prices = result["stated_prices"]
    overview = bool(ids and not prices)
    if overview:
        return (
            result["action"] == "answer"
            and result["stated_facts"] == [
                {"product_id": sku, "field": field, "value": cat.products[sku][field]}
                for sku in ids for field in ("category", "sub_category")
            ]
            and result["answer_text"] == overview_text(cat, ids)
        )
    if [p["product_id"] for p in prices] != ids:
        return False
    for p in prices:
        sku = p["product_id"]
        price = cat.products[sku]["price_inr"]
        if (
            p["price_inr"] != price
            or f"[{sku}] · ₹{price:,}" not in result["answer_text"]
        ):
            return False
    return all(
        f["product_id"] in ids
        and value(cat.products[f["product_id"]], f["field"]) == f["value"]
        for f in result["stated_facts"]
    )


def department_for(cat, q):
    """Only route whole department requests, leaving specific filters intact."""
    q = re.sub(r"^(?:please |can you |do you |do you guys |what |which |kya |aap |do |any |show |list |browse |sell |offer |carry |have |me |all |your |the |some |dikhao )+", "", q)
    q = re.sub(r"(?: do you (?:have|sell|carry|offer)| available| products| items| stuff| please| dikhao| hai| kya| here| in stock)+$", "", q)
    return cat.department_names.get(q)


def overview_text(cat, ids):
    categories = {cat.products[sku]["category"] for sku in ids}
    if len(categories) == 1:
        name = next(iter(categories))
        return "\n".join([f"Yes, we sell {name.lower()}. Here are some options."] +
                         [f"{cat.products[sku]['sub_category']} [{sku}]" for sku in ids])
    lines = ["Here’s what we sell, with one example from each category."]
    for sku in ids:
        row = cat.products[sku]
        lines.append(f"{row['category']} · {row['sub_category']} [{sku}]")
    return "\n".join(lines)


def respond(cat, query, memory=None, qid="live"):
    start = perf_counter()
    q = clean(query)
    old = memory or {}
    result = {
        "question_id": qid,
        "action": "refuse",
        "answer_text": "Can you please rephrase your request, I don't have a confirmed match for that request",
        "cited_product_ids": [],
        "cited_policy_sections": [],
        "stated_prices": [],
        "stated_facts": [],
        "tokens_in": 0,
        "tokens_out": 0,
    }

    def finish(state=None):
        if not verified(cat, result):
            result.update(
                action="refuse",
                answer_text="I couldn't verify this answer.",
                cited_product_ids=[],
                cited_policy_sections=[],
                stated_prices=[],
                stated_facts=[],
            )
            state = {}
        result["latency_ms"] = round((perf_counter() - start) * 1000, 3)
        return result, state if state is not None else old

    greeting = re.match(
        r"^(?:hi+|hello+|hey+|namaste|good (?:morning|afternoon|evening))(?: there)?(?: proofcart)?(?:\s+|$)",
        q,
    )
    if greeting:
        q = q[greeting.end() :].strip()
        if not q:
            result.update(
                action="clarify",
                answer_text="Hi! How may I help you today? I can find products, compare prices or explain store policies.",
            )
            return finish()
    department = department_for(cat, q)
    if department or re.fullmatch(
        r"(?:(?:aap|tum|aap log|tum log|aapke paas|tumhare paas|tere paas) )?"
        r"kya(?: kya)?(?: (?:products?|items?|samaan|saman|sab))?"
        r"(?: (?:bechte|bechthe|bechta|bhejte|bhejthe|milta|milte|rakhte))?(?: hai| hain| ho| h)|"
        r"(?:please )?(?:(?:what|which)(?: products| items| categories| all)? (?:do you (?:sell|carry|have|offer)|are available)|"
        r"(?:can you )?(?:show|list|browse)(?: me)?(?: all| the| your)? (?:categories|catalogue|catalog|products|items)|what can i buy(?: here)?)(?: please)?",
        q,
    ):
        examples = cat.departments[department] if department else {
            name: next(iter(types.values())) for name,types in cat.departments.items()
        }
        ids = [examples[name] for name in sorted(examples)[:10]]
        result.update(
            action="answer", answer_text=overview_text(cat, ids), cited_product_ids=ids,
            stated_facts=[
                {"product_id": sku, "field": field, "value": cat.products[sku][field]}
                for sku in ids for field in ("category", "sub_category")
            ],
        )
        return finish({"overview": True,"department":department})
    # Explicit exclusions in the RT-03 catalogue brief, section 2. Match the
    # complete request so accessories like laptop sleeves remain searchable.
    for name, pattern in (
        ("medicines", r"medicines?|medications?|meds|dawai(?:yan)?"),
        ("phones", r"(?:mobile |smart ?|i)?phones?"),
        ("laptops", r"laptops?"),
        ("TVs", r"(?:smart )?(?:tvs?|televisions?)"),
        ("groceries", r"groceries|grocery items"),
        ("jewellery", r"jewell?ery"),
        ("vehicles", r"vehicles?"),
    ):
        if re.fullmatch(
            r"(?:(?:(?:do|can) you|does (?:the|your) store|do you guys) )?"
            r"(?:(?:sell|carry|have|stock|offer|show|show me|i want|i need|dikhao) )?"
            rf"(?:(?:any|some|a|an|ek) )?(?:{pattern})"
            r"(?: available| here| in stock| please| chahiye(?: hai)?| dikhao| show)?",
            q,
        ):
            result["answer_text"] = f"No, we don’t sell {name}."
            return finish({"outside_catalogue": True})
    if old.get("suggestion"):
        suggestion = old["suggestion"]
        old = old["previous"]
        if q in {"yes", "yeah", "y", "yep", "haan", "ha", "ok", "correct"}:
            query = q = suggestion
        elif q in {"no", "n", "nope", "nahi", "nah", "cancel"}:
            result.update(
                action="clarify",
                answer_text="What would you like to search for instead?",
            )
            return finish({})

    if re.search(
        r"\b(emi|loyalty|gift wrap|made in|restock date|full charge|paani me|waterproof|not available|except|without|not|excluding)\b",
        q,
    ):
        return finish()
    if re.search(
        r"\b(?:under|below|above|at least|up to|between|within|from)\s*\d+\.\d+", q
    ):
        result.update(
            action="clarify", answer_text="Could you give the budget in whole rupees?"
        )
        return finish()
    if re.search(r"\d{12,}", q):
        return finish()
    section = policy(q)
    if section:
        result.update(
            action="answer",
            answer_text=f"{cat.policy[section]} [§{section}]",
            cited_policy_sections=[section],
        )
        return finish()
    # A negative experience can still be a valid return-policy question.
    if re.search(r"\b(?:nahi|nahin)\b", q):
        return finish()
    intent = purpose_query(q)
    if intent:
        purpose, budget = intent
        category = None
        if not re.search(r"\d|\b(?:or|under|above|below|within|size|rating|only|ya)\b", purpose):
            candidates = purpose_matches(purpose)
            if len(candidates) == 1 and candidates[0] in cat.types.values():
                category = candidates[0]
            elif not candidates and cat.ranker and " and " not in purpose:
                category = cat.ranker.suggest_category(purpose, cat.types.values())
        result["action"] = "clarify"
        if category:
            result["answer_text"] = f"Should I search for {category.lower()}{budget}?"
            return finish({"suggestion": clean("show " + category + budget), "previous": {}})
        result["answer_text"] = "Which product type should I look for?"
        return finish({"waiting": parse(budget.strip(), cat, {})} if budget else {})
    if q in ("start over", "new search", "reset", "clear filters"):
        result.update(
            action="clarify", answer_text="What would you like to look for next?"
        )
        return finish({})
    if re.match(r"^(?:new search|start over|reset|clear filters) ", q):
        old = {}
        q = re.sub(r"^(?:new search|start over|reset|clear filters) (?:for )?", "", q)
    choices = old.get("choices", [])
    pair = re.fullmatch(
        r"(?:compare )?(?:options? )?([1-6]) (?:and|with|vs|aur) (?:option )?([1-6])", q
    )
    if pair:
        a, b = [int(n) - 1 for n in pair.groups()]
        if max(a, b) >= len(choices) or a == b:
            result.update(
                action="clarify",
                answer_text="Choose two different numbers from the current list.",
            )
            return finish()
        q = f"compare {choices[a].lower()} vs {choices[b].lower()}"
    ordinal_groups = (
        "1 first pehla pahla pehli", "2 second doosra dusra dusri doosri",
        "3 third teesra tisra teesri", "4 fourth chautha chauthi",
        "5 fifth paanchva panchva", "6 sixth chhatha chatha",
    )
    ordinals = {word: i for i, group in enumerate(ordinal_groups) for word in group.split()}
    pick = re.fullmatch(
        r"(?:(?:i mean|i meant|i want|i choose|dikhao|show me) )?(?:the )?"
        r"(?:(?:option|number) )?(\w+)(?: one| option| wala| wali)?(?: chahiye)?", q
    )
    if pick and choices and pick[1] in ordinals:
        index = ordinals[pick[1]]
        if index >= len(choices):
            return finish()
        q = choices[index].lower()
    # Ask before applying uncertain gender spellings across product categories.
    candidate = re.sub(r"\bm[ae]n{2,}s*\b", "men", q)
    # Rejoin accidental spaces only for recognized words, then ask for confirmation.
    joined = []
    for token in candidate.split():
        merged = joined[-1] + token if joined else ""
        if merged in {"ladies", "womens", "mens", "female", "male", "women", "men"} or (
            len(merged) >= 4
            and merged in cat.spellings
            and (joined[-1] not in cat.allowed or token not in cat.allowed)
        ):
            joined[-1] = clean(merged)
        else:
            joined.append(token)
    candidate = " ".join(joined)
    candidate = re.sub(r"\bwom[ae]n{2,}s*\b", "women", candidate)
    if candidate != q:
        candidate = correct_terms(candidate, cat)
        filters = parse(candidate, cat, old.get("filters", {}))
        if filters.get("sub_category") and cat.search(filters):
            label = re.sub(r"\b(men|women)\b", r"\1’s", candidate)
            result.update(action="clarify", answer_text=f"Did you mean {label}?")
            return finish({"suggestion": candidate, "previous": old})
        return finish()
    q = correct_terms(q, cat)
    order = next((term for term in ("toprated","ascending","descending","mostreviewed","mostsaved") if term in q.split()),None)
    explicit = parse(q, cat, {})
    params = (
        parse(q, cat, old.get("filters", {})) if old.get("filters") else explicit.copy()
    )
    if old.get("waiting"):
        params = old["waiting"] | params
    if not 0 <= params.get("min_rating",0) <= 5:
        result.update(action="clarify", answer_text="What minimum rating should I use, from 0 to 5 stars?")
        return finish()
    if params.get("min_price", 0) > params.get("max_price", 10**12):
        result.update(
            action="clarify",
            answer_text="The lower price exceeds the upper limit. What range should I use?",
        )
        return finish()
    if (
        not any(k in params for k in ("brand", "line", "product_id", "sub_category"))
        and ("min_price" in params or "max_price" in params)
        and re.fullmatch(
            r"(?:(?:under|above|below|up to|within|between|from|at least) )?\d+(?:(?: and | to |-)\d+| ke andar| se kam| tak)?",
            q,
        )
    ):
        result.update(
            action="clarify",
            answer_text="Which product type should I look for within that budget?",
        )
        return finish({"waiting": params})
    if (
        "sub_category" not in params
        and not any(k in params for k in ("line", "brand", "product_id"))
        and re.search(r"\bshoes?\b", q)
    ):
        result.update(
            action="clarify",
            answer_text="Which type of shoes? Try running, walking or formal shoes.",
        )
        return finish()
    if "brand" not in params and "line" not in params and "sub_category" in params:
        # Do not silently drop an unfamiliar brand or unsupported product constraint.
        unknown = [
            t for t in q.split() if t not in cat.allowed
            and not re.fullmatch(r"\d+(-\d+)?(\.\d+)?(w|ml|l|mm|mah|cm)?", t)
        ]
        if unknown:
            # A named style with a known product type is a catalogue lookup.
            # Never infer absence just because the parser doesn't know a word.
            category = params["sub_category"]
            if "sub_category" in explicit and all(re.fullmatch(r"[a-z-]+", t) for t in unknown):
                def compact(text):
                    return re.sub(r"[^a-z0-9]", "", text.lower())

                terms = compact(" ".join(unknown))
                if len(terms) >= 3 and not any(
                    terms in compact(f"{row['title']} {row['description']} {row['attributes']}")
                    for row in cat.products.values() if row["sub_category"] == category
                ):
                    name = " ".join(unknown) + " " + category.lower()
                    result["answer_text"] = f"We don’t have {name} listed in our catalogue."
                    return finish({"filters": params, "unlisted": True})
            return finish()
    if not q or (
        old
        and not explicit
        and params == old.get("filters")
        and not re.search(
            "under|above|between|within|up to|dikhao|remove|clear|fabric|made of|fit|sizes|toprated|ascending|descending|mostreviewed|mostsaved",
            q,
        )
        and not re.search(
            r"price|stock|kitn|warranty|cheap|sabse|sast|rating|size|available|material|discount|sku-|show|colour|color|cost|rate|battery|weight|water resistant|dishwasher|induction",
            q,
        )
    ):
        return finish()
    requested = [f for f, p in FIELDS if re.search(p, q)]
    if (
        "fit" in requested
        and explicit.get("line", "").endswith("fit")
        and not re.search(r"\b(?:what|which|the) fit\b", q)
    ):
        requested.remove("fit")
    # Distinguish "blue colour" and "any material" from questions about a field.
    for k in ("colour", "fit", "material"):
        if k in requested and (
            k in explicit
            or re.search(r"\b(any|remove|clear) (material|fit|colou?r)\b", q)
        ):
            requested.remove(k)
    field = requested[0] if requested else None
    if field=="rating" and re.search(r"\b(?:any|clear|remove) rating\b",q):
        field=None
    # A request to display a specific fact remains a lookup even if it begins with "show".
    lookup = bool(
        re.search(
            r"\b(?:price|rate|cost|how much|kitne|kitna|kitni|daam|keemat|rating|warranty)\b",
            q,
        )
    )
    browsing = bool(
        re.search(
            r"\b(?:show|list|find|dikhao|chahiye|options|suggest|recommend|prices)\b", q
        )
    )
    if field == "sizes" and (params.get("bed_size") or "size" in explicit):
        field = None
    if field == "water_resistant" and "water_resistant" in params:
        field = None
    stock_question = bool(
        re.search(r"\b(?:is|are|kya|hai|status)\b", q) or query.strip().endswith("?")
    )
    if (
        field == "stock_status"
        and "available" in params
        and not lookup
        and (not stock_question or (browsing and "in stock only" in q))
    ):
        field = None
    elif field == "stock_status" and lookup and re.search(r"\bprice\b", q):
        field = "price_inr"
    if (
        not field
        and not browsing and not order and not explicit.get("min_rating")
        and old.get("pending")
        and (
            "product_id" in params
            or params.get("sub_category") == old.get("filters", {}).get("sub_category")
        )
    ):
        field = old["pending"]
        requested = old.get("pending_fields", [field])
    cheap = re.search(r"cheapest|lowest|sabse (sast|kam)|least expensive", q)
    expensive = re.search(r"most expensive|sabse meh", q)
    compare = (
        re.search(r" (?:vs|versus|ya|or) ", q)
        if re.search("cheap|sasta|compare", q)
        else None
    )
    heading = ""
    if compare:
        left, right = q[: compare.start()], q[compare.end() :]
        first = parse(left, cat, {})
        second = parse(right, cat, {})
        shared = {
            k: v
            for k, v in (first | second).items()
            if k in ("brand", "line", "sub_category")
        }
        groups = [cat.search(shared | part) for part in (first, second)]
        if not all(groups):
            return finish()
        rows = sorted(
            {r["product_id"]: r for group in groups for r in group[:3]}.values(),
            key=lambda r: r["price_inr"],
        )
        heading = "From lowest to highest price"
        field = "price_inr"
    else:
        rows = cat.search(params)
    state = {"filters": old.get("filters", {}) if pair else params}
    if order and compare is None and not (cheap or expensive):
        if order=="toprated":
            rows=sorted((r for r in rows if r["rating"] is not None),
                        key=lambda r:(-r["rating"],-r["review_count"],r["price_inr"]))
            heading="Highest rated first"
        elif order in ("mostreviewed", "mostsaved"):
            metric = "review_count" if order == "mostreviewed" else "discount_inr"
            rows.sort(key=lambda r: (-value(r, metric), r["price_inr"], r["product_id"]))
            heading = "Most reviewed first" if order == "mostreviewed" else "Largest savings in rupees first"
        else:
            rows.sort(key=lambda r:r["price_inr"],reverse=order=="descending")
            heading="Highest price first" if order=="descending" else "Lowest price first"
    if not rows:
        return finish(state if params else {})
    if (cheap or expensive) and not compare:
        rows = [rows[-1] if expensive else rows[0]]
        heading = "Highest price" if expensive else "Lowest price"
        field = "price_inr"
    # A shopper requesting a specific fact may still begin with "show me".
    fact_question = field and (
        not re.search(r"\b(prices|ratings|list all|options with)\b", q)
    )
    listing = (
        not fact_question
        and not lookup
        and not (field == "stock_status" and stock_question)
        and (
            browsing
            or (
                not field
                and any(k in params for k in ("min_price", "max_price", "available"))
            )
        )
    )
    # A general assortment question ("do you sell jeans?") differs from a
    # stock lookup for a specific model or variant ("do you have the blue pair?").
    availability = re.search(
        r"\b(?:do you (?:have|sell|carry|offer)|can i buy|hai kya|mil(?:ega|egi|enge))\b", q
    )
    specific = any(k in params for k in ("line","brand","colour","variant","size","product_id")) or re.search(
        r"\b(?:the|this|that|yeh|ye|woh)\b", q
    )
    if not field and availability and specific and not browsing and not listing:
        field = "stock_status"
    if not field and ("line" in params or "brand" in params) and not listing:
        field = "price_inr"
    vals = {str(value(r, field)) for r in rows} if field else set()
    # Check every requested detail, even when the first one is identical.
    details = [field] if field else []
    if field and not (cheap or expensive or compare) and (
        re.search(r"\b(?:and|aur|also|bhi|as well as)\b", q)
        or ("stock_status" in requested and "price_inr" in requested)
        or ("product_id" in params and old.get("pending_fields") and not lookup)
    ):
        details = list(dict.fromkeys([field, *requested]))
        if "size" in params and "sizes" in details and field != "sizes":
            details.remove("sizes")
    differences = [field] if len(vals) > 1 else []
    for key in details[1:]:
        if len({str(value(row, key)) for row in rows}) > 1:
            differences.append(key)
    ambiguous = bool(differences) and not compare and not listing
    if field and vals == {"None"} and field != "warranty_months":
        result["answer_text"] = "The requested detail isn't listed for this selection."
        return finish(state)
    if ambiguous:
        result["action"] = "clarify"
        state["pending"] = differences[0]
        state["pending_fields"] = details
        # Include contrasting examples for each differing fact within the six cards.
        examples = [rows[0]]
        for key in differences:
            if len(examples) >= 6:
                break
            if all(value(row, key) == value(rows[0], key) for row in examples):
                examples.append(next(row for row in rows if str(value(row, key)) != str(value(rows[0], key))))
        chosen = {row["product_id"] for row in examples}
        rows = examples + [row for row in rows if row["product_id"] not in chosen]
        labels = {
            "price_inr": "the price",
            "stock_status": "availability",
            "warranty_months": "the warranty",
            "sizes": "sizes",
            "rating": "the rating",
            "material": "the material",
            "fit": "the fit",
            "colour": "the colour",
        }
        topic = labels.get(differences[0], "that detail")
        heading = f"Which product should I check for {topic}?"
    else:
        result["action"] = "answer"
        if not heading and availability and field in (None, "stock_status"):
            available = [row for row in rows if row["stock_status"] != "out_of_stock"]
            if available:
                rows = available
                heading = "Yes, we have matching products in stock." if len(rows)>1 else "Yes, we have this in stock."
            else:
                heading = "We carry this selection, but it’s currently out of stock."
        if len(rows)>1 and not (field or compare or order):
            if cat.ranker:
                rows = cat.ranker(q, rows)
            rows.sort(key=lambda row: row["stock_status"]=="out_of_stock")
        if order=="toprated" or ("min_rating" in params and not field):
            field=field or "rating"
    sort_field = {"mostreviewed": "review_count", "mostsaved": "discount_inr"}.get(order)
    lines = []
    for i, r in enumerate(rows[:6], 1):
        sku = r["product_id"]
        result["cited_product_ids"].append(sku)
        result["stated_prices"].append({"product_id": sku, "price_inr": r["price_inr"]})
        line = f"{i}. {r['title']} [{sku}] · ₹{r['price_inr']:,}"
        for key in dict.fromkeys(["stock_status", field, *details, sort_field]):
            if key in (None, "price_inr"):
                continue
            v = value(r, key)
            if v is None:
                if key == "warranty_months":
                    line += " · No brand warranty [§3.1]"
                    result["cited_policy_sections"] = ["3.1"]
                else:
                    line += f" · {key.replace('_', ' ')} unlisted"
                continue
            result["stated_facts"].append({"product_id": sku, "field": key, "value": v})
            label = key.replace("_", " ") + ": " if key != "stock_status" else ""
            shown = ", ".join(v) if isinstance(v, list) else str(v).replace("_", " ")
            line += f" · {label}{shown}"
        lines.append(line)
    state["choices"] = result["cited_product_ids"].copy()
    result["answer_text"] = "\n".join(([heading] if heading else []) + lines)
    return finish(state)
