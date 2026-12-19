"""Curated regression prompts for the offline shopping goal classifier."""

from proofcart import Catalog, respond, verified
CASES = {
    "Running Shoes": ("i need something for running", "kuch running ke liye chahiye", "mujhe jogging ke liye kuch chahiye", "daudne ke liye kya lu", "I need something for my morning jog under 3k"),
    "Walking Shoes": ("something for my evening walk", "mujhe tehalne ke liye kuch chahiye"),
    "Yoga Mats": ("something for yoga", "yoga ke liye kya loon"),
    "Hair Dryers": ("something to dry my wet hair", "baal sukhane ke liye kuch batao"),
    "Electric Kettles": ("something to boil water for tea", "pani ubalne ke liye kuch suggest karo"),
    "Room Heaters": ("something to warm up my bedroom", "kamra garam rakhne ke liye kuch batao"),
    "Power Banks": ("something for charging while travelling", "safar mein phone charge karne ke liye kuch batao"),
}
def evaluate(cat):
    failures = []
    for category, queries in CASES.items():
        for query in queries:
            r, s = respond(cat, query)
            if not (r["action"] == "clarify" and "suggestion" in s and category.lower() in r["answer_text"]):
                failures.append(query)
                continue
            a, _ = respond(cat, "yes", s)
            ids = a["cited_product_ids"]
            assert ids and verified(cat, a) and all(cat.products[i]["sub_category"] == category for i in ids)
    print("Failed:", failures)
    return failures
