"""Shared language rules for chat and batch predictions."""

import itertools
import re

from rapidfuzz import fuzz, process
from rapidfuzz.distance import DamerauLevenshtein

POLICY = [
    ("3.4", "warranty claim|claim.*warranty"),
    ("3.3", "warranty.*(damage|exclude|not cover)"),
    ("3.2", "warranty cover"),
    ("4.3", "debited|failed payment"),
    ("5.2", "(ship|dispatch).*cancel|cancel.*after"),
    ("5.1", "cancel"),
    ("7.4", "price match|match.*price"),
    ("7.3", "coupon"),
    ("7.1", "gst|selling price"),
    ("7.2", "price change"),
    ("7.5", "sale.*return|discount.*return"),
    ("1.7", "damaged|wrong item|defective"),
    ("1.6", "exchange"),
    ("1.5", "refund|paise.*wapas"),
    ("1.2", "restocking|free return|return.*(fee|charge)"),
    ("1.3", "return.*(condition|packaging|tags)"),
    ("1.4", "start a return|how.*return|return kaise"),
    ("2.5", "pre ?order|back ?order|low stock mean"),
    ("2.4", "track.*order"),
    ("2.3", "international|dubai|outside india|where.*deliver|kaha+n?.*bhejte"),
    ("2.2", "delivery time|how long.*(deliver|ship)|delivery.*(days|din)"),
    (
        "2.1",
        "delivery charge|free (delivery|shipping)|shipping (cost|fee|charge)|shipping policy|^shipping$",
    ),
    ("4.2", r"\bcod\b|cash on delivery"),
    ("4.1", "payment method|accept upi"),
    ("8.1", "customer support|contact|helpline"),
    ("3.1", "warranty policy|which products.*warranty|^warranty$"),
]


def policy(q):
    if "return" in q:
        for pattern, section in [
            ("earbud|earphone", "6.2"),
            ("trimmer", "6.3"),
            (
                "shampoo|lotion|sun.?screen|lip balm|perfume|beauty|hair oil|face wash|deodorant",
                "6.1",
            ),
        ]:
            if re.search(pattern, q):
                return section
    return next((s for s, p in POLICY if re.search(p, q)), "1.1" if "return" in q else None)


ALIASES = {
    "earbuds": "Wireless Earbuds",
    "earphones": "Wired Earphones",
    "speaker": "Bluetooth Speakers",
    "mat": "Yoga Mats",
    "mixer": "Mixer Grinders",
    "cooker": "Pressure Cookers",
    "kettle": "Electric Kettles",
    "gloves": "Gym Gloves",
    "mouse": "Computer Mouse",
    "bat": "Cricket Bats",
    "duffel": "Duffel Bags",
    "container": "Storage Containers",
    "dabba": "Storage Containers",
    "kadai": "Kadai & Woks",
    "blocks": "Building Blocks",
    "jigsaw": "Jigsaw Puzzles",
    "puzzle": "Jigsaw Puzzles",
    "chappal": "Flip-Flops & Slippers",
    "trimer": "Trimmers",
    "induction chulha": "Induction Cooktops",
    "trolley": "Trolley Bags",
    "racket": "Badminton Rackets",
    "cable": "USB Cables",
    "perfume": "Deodorants & Perfumes",
    "school shoes": "Kids School Shoes",
    "teddy bear": "Soft Toys",
    "sling bag": "Handbags",
    "unicorn": "Soft Toys",
    "sweatshirt": "Hoodies & Sweatshirts",
    "lunch box": "Lunch Boxes",
}
FIELDS = [
    ("discount_inr", "discount"),
    ("mrp_inr", "mrp"),
    ("warranty_months", "warranty"),
    ("water_resistant", "water resistant"),
    ("paraben_free", "paraben free"),
    ("shoe_compartment", "shoe compartment"),
    ("induction_compatible", "induction (pe|compatible)"),
    ("dishwasher_safe", "dishwasher"),
    ("noise_cancellation", r"noise cancellation|\banc\b"),
    ("thickness_mm", "moti|thick"),
    ("weight_g", "weight"),
    ("battery_life_hours", "battery (life|backup)"),
    ("runtime_min", "ek charge|runtime"),
    ("auto_shutoff", "auto (cut|shut)"),
    ("care", "wash(ing)? machine|dho sakte|how to wash"),
    ("sizes", r"\bsizes?\b(?! (cotton|trolley))"),
    ("wattage_w", "kitne watt|wattage"),
    ("fits_laptop_upto_in", "inch.*laptop"),
    ("connectivity", "bluetooth hai|connectivity"),
    ("rating", "rating"),
    ("material", r"\bmaterial\b(?!s)|made of|fabric"),
    ("fit", r"\bfit\b"),
    ("colour", r"\bcolou?r\b"),
    ("stock_status", r"stock|available|abhi milega"),
    ("price_inr", r"\b(?:prices?|kitne|kitna|kitni|rate|cost|how much|daam|keemat)\b"),
]
UNITS = {
    "ml": "volume_ml",
    "litre": "capacity_l",
    "liter": "capacity_l",
    "l": "capacity_l",
    "mah": "capacity_mah",
    "mm": "thickness_mm",
    "cm": "diameter_cm",
    "jar": "jars",
    "w": "output_w",
    "watt": "wattage_w",
    "piece": "pieces",
    "pcs": "pieces",
    "pack": "pack_of",
}
ATTRS = (
    "colour",
    "material",
    "gender",
    "fit",
    "bed_size",
    "willow",
    "luggage_size",
    "pen_type",
    "calculator_type",
    "key_ingredient",
    "flavour",
    "animal",
    "puzzle_theme",
    "water_resistance_rating",
)


def words(q, term):
    return re.search(r"\b" + re.escape(term) + r"\b", q)


def purpose_query(q):
    """Separate a use case from its budget for a confirmation-only search."""
    q = re.sub(r"^(?:dikhao )?(.+?) ke liye some (?:batao|show)\b", r"some \1 ke liye", q)
    match = re.fullmatch(
        r"(?:(?:can you )?(?:i need|i want|show me|show|suggest|recommend|dikhao|find me|find) )?"
        r"(something (?:for|to|that) .+?|some .+? ke liye(?: chahiye| show)?)"
        r"( (?:under|below|up to|within|above) \d+| \d+ tak| between \d+ and \d+)?", q
    )
    if not match:
        return None
    purpose, budget = match.groups()
    # Translate common Hindi purpose phrases before using the English encoder.
    for pattern, gloss in (
        (r"pa+ni (?:garam karne|ubal+ne|ubaalne)", "boil water"),
        (r"ba+lo?n? (?:sukhane|sukhaane)", "dry my hair"),
        (r"(?:kamra|room) garam (?:karne|rakhne)", "keep my room warm"),
        (r"(?:lunch|khana) le jaane", "carry my lunch"),
        (r"yoga karne", "do yoga"),
    ):
        if re.fullmatch(r"some " + pattern + r" ke liye(?: chahiye| show)?", purpose):
            purpose = "something to " + gloss
            break
    return purpose, budget or ""


def conversational_query(q):
    """Translate request phrases while leaving product descriptions intact."""
    q = re.sub(r"[?!,]+", " ", q.replace("\u2019", "'"))
    q = " ".join(q.split()).strip(". ")
    q = re.sub(r"\b(?:i was wondering if you could|(?:would|can) you mind|can you possibly|any chance you can)\b", "can you", q)
    q = re.sub(r"\b(?:point me (?:towards?|to)|showing me|help me out with|i could use|i'm on the lookout for)\b", "show", q)
    q = re.sub(r"\b(?:i (?:don't|dont|do not) want to spend more than|i can afford up to|my budget (?:is )?capped at|mera budget hai|budget should be within) (\d+)\b", r"up to \1", q)
    q = re.sub(r"\b(\d+) (?:se (?:zyada|jyada) (?:nahi|nahin) (?:hona chahiye|ho|chahiye)|tak ka budget hai)\b", r"up to \1", q)
    # "stock me hai?" asks for a fact. "stock me ho" restricts the results.
    q = re.sub(r"\b(?:jo )?stock (?:mein|me) (?:ho|hona chahiye)\b", "in stock only", q)
    q = re.sub(r"\b(?:that (?:are|is) |which are )(?:currently |actually )?in stock(?: right now| at the moment)?\b", "in stock only", q)
    q = re.sub(r"\bin stock (?:right now|at the moment)\b", "in stock", q)
    q = re.sub(r"\b(?:aur|lekin|magar|but|as long as|provided)\b(?= (?:jo |in stock|rating|minstars|under|up to|above|only|\d|toprated))", "and", q)
    q = re.sub(r"\b(?:ki |uski )?rating (?:kam se kam|at least) (\d(?:\.\d+)?) (?:ho|honi chahiye)\b", r"minstars \1", q)
    q = re.sub(r"^(?:what (?:can|should) i use to|how can i) (.+)$", r"something to \1", q)
    q = re.sub(r"^(?:(?:mujhe|mereko|mere ko) )?(.+?) ke liye (?:kuch|koi cheez|kya lu|kya loon)(?: chahiye| chaiye| dikhao| show)?(?= (?:under|up to|\d+ tak)|$)", r"some \1 ke liye", q)
    q = re.sub(r"^(?:hi+|hello+|hey+|namaste)(?: there)?(?: proofcart)?\s+(?!(?:there|proofcart)$)", "", q)
    q = re.sub(r"^(?:(?:bhai|yaar|please|pls|plz|kindly|actually)\s+)+", "", q)
    q = re.sub(r"(?:\s+(?:please|pls|plz|thanks|thank you|yaar|na|ji))+$", "", q)
    q = re.sub(r"\b(\d+) se zyada (?:nahi|nahin)\b", r"up to \1", q)
    q = re.sub(r"\b(?:don't|dont|do not)\b", "not", q)
    q = re.sub(r"\b(?:i'd like|id like|i would like|i want) to (?:see|buy|browse|get)\b", "show", q)
    q = re.sub(r"\b(?:i'm|im|i am) (?:after|shopping for|trying to find|in the market for)\b", "show", q)
    q = re.sub(r"\b(?:can you |can i |could i )?(?:please |kindly )?help me (?:find|choose|pick|buy|get)\b", "show", q)
    q = re.sub(r"\b(?:can|could|may) i (?:see|get|buy|have|browse)\b", "show", q)
    q = re.sub(r"\b(?:do you (?:guys )?(?:carry|stock|offer)|have you got|do you happen to have)\b", "do you have", q)
    q = re.sub(r"\b(?:a pair of|a couple of|a few|kuch|koi)\b", "some", q)
    q = re.sub(r"\b(?:dikha+ (?:dena|dijiye|dijiyega|de|do)|dikha+iye|dikhao|dikhana|bata do|suggest karo|recommend karo)\b", "show", q)
    q = re.sub(r"\b(?:chaiye|chahie|chahiye tha|chahiye|chahiy[eay]+)\b", "chahiye", q)
    q = re.sub(r"^(?:kya )?(?:mujhe|mereko|mere ko) (.+) mil sak(?:ta|ti|te) (?:hai|hain|h)$", r"do you have \1", q)
    q = re.sub(r"\b(?:(?:that|which) )?(?:costs?|priced) (?=(?:under|below|less than|between|above|up to) \d)", "", q)
    q = re.sub(r"\bmil sak(?:ta|ti|te) (?:hai|hain|h)\b", "available", q)
    q = re.sub(r"(?<!kya )\b(?:milenge|milengi|milta|milti|milte) (?:hai|hain|h)\b", "available", q)
    q = re.sub(r"\b(?:mere paas|mera|meri|my) budget (?:is |hai |of )?(\d+)(?: hai)?\b", r"up to \1", q)
    q = re.sub(r"\b(\d+) (?:ke budget (?:me|mein)|ke andar|or less|or below)\b", r"up to \1", q)
    q = re.sub(r"\b(?:i can spend|i can go up to|keep it under|keep it below) (?:up to )?(\d+)\b",
               lambda m: ("under " if m[0].startswith("keep") else "up to ") + m[1], q)
    q = re.sub(r"\b(?:laal|lal)\b", "red", q)
    q = re.sub(r"\b(?:hara|hari|hare)\b", "green", q)
    q = re.sub(r"\b(?:peela|peeli|pila|pili)\b", "yellow", q)
    return q.strip()


def clean(q):
    q = re.sub(r"(?<=\d),(?=\d)", "", q.lower()).replace(",", " ").replace("₹", " ").replace("'s", "").replace("’s", "")
    # Normalize currency before expanding shorthand such as Rs.1.5k.
    q = re.sub(r"\b(?:rs\.?|inr)\s*(?=\d)", " ", q)
    q = " ".join(q.split())
    q = re.sub(r"\b(\d{1,6}(?:\.\d{1,3})?)k\b", lambda m: str(round(float(m[1]) * 1000)), q)
    q = re.sub(r"(?<=\d)\s*(?:rupees?|rupaye|rupay|rs|inr)\b", "", q)
    q = re.sub(r"\b(\d+)\s*(?:se|to|[-–])\s*(\d+)\s+tak\b", r"between \1 and \2", q)
    q = re.sub(r"\b(\d+)\s*–\s*(\d+)\b", r"\1 to \2", q)
    q = re.sub(r"\b(?:most[- ]reviewed|most reviews|highest review count|sabse zyada reviews)\b", "mostreviewed", q)
    q = re.sub(r"\b(?:biggest savings|highest savings|maximum savings|largest rupee discount|sabse zyada bachat)\b", "mostsaved", q)
    q = re.sub(r"\b(?:i am|i'm|im) looking for\b", "show", q)
    # Expand conversational shorthand before checking for unknown product constraints.
    q = re.sub(r"\b(can|could|would|do|will) u\b", r"\1 you", q)
    q = re.sub(r"\b(?:could|would|will) you\b", "can you", q)
    q = re.sub(r"^bhai\s+", "", q)
    q = re.sub(r"\b(?:naaku|naku|kaavaali|kavali|kaavali|chupinchu|choopinchu|chupinchandi|dikha do|dikhaoge)\b", "show", q)
    q = re.sub(r"\b(\d+) (?:lopu|lopala|ke andar mein)\b", r"\1 ke andar", q)
    q = re.sub(r"\b(?:dhara|entha|enthaa|kimat|kimmat)\b", "price", q)
    q = re.sub(r"\b(?:atyanta choukaga|sabse saste|sabse sasti|lowest priced)\b", "cheapest", q)
    q = re.sub(r"\b(?:top[- ]rated|best[- ]rated|highest[- ]rated|highest rating|sabse achi rating)\b", "toprated", q)
    q = re.sub(r"\b(?:rated |rating )?(?:at least )?(\d+(?:\.\d+)?)\s*(?:\+|and above|or higher|or more)\s*(?:stars?|rating)\b", r"minstars \1", q)
    q = re.sub(r"\b(?:at least )?(\d+(?:\.\d+)?) stars?(?: and above| or higher| or more)?\b", r"minstars \1", q)
    q = re.sub(r"\b(?:rated|rating) (?:at least )?(\d+(?:\.\d+)?)(?:\s*(?:\+|and above|or higher|or more))?(?: stars?)?", r"minstars \1", q)
    q = re.sub(r"\b(?:price )?(low to high|high to low)\b",lambda m:"ascending" if m[1].startswith("low") else "descending",q)
    q = re.sub(r"\b(?:sort by|sorted by) (ascending|descending|toprated|mostreviewed|mostsaved)\b",r"\1",q)
    q = conversational_query(q)
    # Normalize Hinglish availability questions before routing departments and exclusions.
    possession = re.fullmatch(
        r"(?:kya\s+)?(?:tere|tumh?a{1,2}re|aapke|apke|aap ke|ap ke)\s+pa+s\s+(.+)",
        q.strip(" ?!."),
    )
    if possession:
        product = re.sub(
            r"(?:\s+(?:hai|hain|h|kya|milega|milegi|milenge|available))+$",
            "", possession[1],
        )
        q = "do you have " + product
    q = re.sub(r"\b(?:mujhe|mujhey|mere liye|mere ?ko|dikhana|dikhaao|dhikao)\b", "dikhao", q)
    q = re.sub(r"\b(?:ke neeche|se niche|se neeche)\b", "se kam", q)
    q = re.sub(r"\b(?:no more than|at most|not more than|up to|budget of|maximum of)\b", "up to", q)

    q = re.sub(r"\b(?:more than|higher than|over)\b(?=\s*\d)", "above", q)
    q = re.sub(r"\b(?:no less than|not less than|minimum)\b", "at least", q)
    q = re.sub(
        r"\b(?:running sneakers|running trainers|jogging shoes|daudne ke joote)\b",
        "running shoes",
        q,
    )
    q = re.sub(r"\b(?:neela|neeli|neele)\b", "blue", q)
    q = re.sub(r"\b(?:kala|kale|kaale|kaali)\b", "black", q)
    q = re.sub(r"\b(?:safed|safed rang)\b", "white", q)
    q = re.sub(r"[^a-z0-9. -]", " ", q)
    for a, b in [
        ("t-shirts", "tshirts"),
        ("t shirts", "tshirts"),
        ("t-shirt", "tshirt"),
        ("t shirt", "tshirt"),
        ("facewash", "face wash"),
        ("kaala ", "black "),
        ("powerbank", "power bank"),
        ("water-resistant", "water resistant"),
        ("ladies", "women"),
        ("gray", "grey"),
    ]:
        q = re.sub(r"\b" + re.escape(a.strip()) + r"\b", b.strip(), q)
    q = re.sub(r"\b(?:wom[ae]ns*|females?|lady)\b", "women", q)
    q = re.sub(r"\b(?:mans?|mens|males?)\b", "men", q)
    q = re.sub(r"\b(?:childrens?|child|kid)\b", "kids", q)
    q = re.sub(r"\bjean\b", "jeans", q)
    q = re.sub(r"\b(slim|relaxed|skinny|straight|regular|oversized) fit\b", r"\1", q)
    return " ".join(q.split()).strip(".")


def correct_terms(q, catalog):
    """Correct a single edit only when the nearest catalogue term is unambiguous."""

    def correct(token):
        if token in catalog.protected or not token.isalpha() or len(token) < 4:
            return token
        if re.fullmatch(r"womens{1,2}[a-z]?", token):
            return "women"
        matches = process.extract(
            token, catalog.spellings, scorer=DamerauLevenshtein.distance, score_cutoff=1, limit=2
        )
        if not matches:
            return token
        best = matches[0][0]
        if len(matches) > 1 and matches[1][0].rstrip("s") != best.rstrip("s"):
            return token
        if len(best) < 4 and (len(token) != 4 or not token.startswith(best)):
            return token
        return best

    tokens = q.split()
    protected = set()
    for i, (a, b) in enumerate(itertools.pairwise(tokens)):
        if a + b in catalog.names:
            protected.update((i, i + 1))
    return " ".join(t if i in protected else correct(t) for i, t in enumerate(tokens))


def parse(q, catalog, old):
    """Retain refinements when the shopper repeats the current product type."""
    tokens = q.split()
    category = next((catalog.types[t] for t in catalog.patterns if words(q, t)), None)
    if "shoe compartment" in q and "duffel" not in q:
        category = None
    changed = category and category != old.get("sub_category")
    params = {} if changed or "sku-" in q else old.copy()
    if category:
        params["sub_category"] = category
    sku = re.search(r"\bsku-\w+", q)
    if sku:
        params["product_id"] = sku[0].upper()
    # Match one- or two-word spellings of catalogue brands and lines.
    chunks = tokens + [a + b for a, b in itertools.pairwise(tokens)]
    for key, choices in [("brand", catalog.brands), ("line", catalog.lines)]:
        hit = next((s for s in chunks if s in choices), None)
        if not hit:
            matches = [
                process.extractOne(s, choices, scorer=fuzz.ratio, score_cutoff=86)
                for s in chunks
                if len(s) >= 5
            ]
            best = max(filter(None, matches), key=lambda m: m[1], default=None)
            hit = best[0] if best else None
        if hit:
            if key == "brand" and hit != params.get(key) and "wala" not in q:
                params.pop("line", None)
            if hit != params.get(key):
                params.pop("variant", None)
            params[key] = hit
    for key, choices in catalog.attrs.items():
        match = next((s for s in choices if words(q, s)), None)
        if match:
            params[key] = match
    if "steel" in tokens and "triply" not in tokens:
        params["material"] = "stainless steel"
    if "hard shell" in q:
        params["shell"] = "hard"
    if "laptop" in tokens and params.get("sub_category") == "Backpacks":
        params["laptop_compartment"] = True
    if "wireless" in tokens and category in ("Computer Mouse", "Keyboards"):
        params["wireless"] = True
    if "water resistant" in q and not re.search("hai|kya|is |does |resistant[?]", q) and category:
        params["water_resistant"] = True
    if "animal puzzle" in q:
        params["puzzle_theme"] = "animals"
    if category in ("Kids Wear", "Kids School Shoes") and params.get("gender") == "kids":
        params.pop("gender")
    size = re.search(r"\bsize (xs|s|m|l|xl|xxl|uk ?\d+|\d{1,2})\b", q)
    if size:
        selected = re.sub(r"UK\s*", "UK ", size[1].upper())
        if selected.isdigit() and params.get("sub_category") in catalog.departments["Footwear"]:
            selected = "UK "+selected
        params["size"] = selected
    stars = re.search(r"\bminstars (\d+(?:\.\d+)?)", q)
    if stars:
        params["min_rating"] = float(stars[1])
    if re.search(r"\b(?:any|clear|remove) rating\b",q):
        params.pop("min_rating",None)
    for value, unit in re.findall(
        r"\b(\d+(?:\.\d+)?)\s*(?:wala )?(" + "|".join(UNITS) + r")s?\b", q
    ):
        key = UNITS[unit]
        if key == "output_w" and category != "Chargers":
            key = "wattage_w"
        params[key] = float(value)
    for key, pattern in [("spf", r"spf\s*(\d+)"), ("min_in", r"(\d+(?:\.\d+)?) inch")]:
        m = re.search(pattern, q)
        if m:
            params[key] = float(m[1])
    if "line" in params:
        for token in tokens:
            if token in catalog.variants.get(params["line"], set()):
                params["variant"] = token
    if re.search(r"\b(?:remove|clear|no) (?:budget|price limit)\b", q):
        params.pop("min_price", None)
        params.pop("max_price", None)
    if re.search(r"\b(?:any colou?r|remove colou?r)\b", q):
        params.pop("colour", None)
    for attr in ("material", "gender", "size", "fit", "brand"):
        if re.search(rf"\b(?:any|remove|clear) {attr}\b", q):
            params.pop(attr, None)
            if attr == "brand":
                params.pop("line", None)
                params.pop("variant", None)
    interval = re.search(r"\b(?:between |from )?(\d+)\s*(?:and|to|-|se)\s*(\d+)\b(?! saal|y)", q)
    minimum = re.search(r"\b(above|at least)\s*(\d+)\b", q)
    lower = re.search(r"\b(\d+) se (zyada|jyada|upar|adhik)\b", q)
    if minimum or lower:
        params["min_price"] = int(minimum[2] if minimum else lower[1]) + int(
            bool(lower) or minimum[1] == "above"
        )
    budget = re.search(
        r"\b(under|below|less than|up to|upto|within|max|budget)\s*(?:rs\.?\s*)?(\d+)\b", q
    )
    hindi = re.search(r"\b(\d+) (?:rs )?(ke andar|se kam|tak)\b", q)
    if budget or hindi:
        params["max_price"] = int(budget[2] if budget else hindi[1]) - int(
            budget[1] in ("under", "below", "less than") if budget else hindi[2] == "se kam"
        )
    if interval:
        params["min_price"], params["max_price"] = map(int, interval.groups())
    if re.search(
        "jo (stock|available)|in stock only|only in stock|show.*in stock|available only|cheapest.*in stock|in stock.*under",
        q,
    ):
        params["available"] = True
    if re.search(
        r"\b(?:only available|only show available|available options|sirf stock me)", q
    ) and not re.search(r"\b(is|are|kya|hai)\b", q):
        params["available"] = True
    return params
