from proofcart import database, answer, verify
from time import perf_counter
from streamlit.testing.v1 import AppTest

db = database()
cases = {
    "Waterproof running shoes under ₹2,000?":["P102"],
    "rainproof trainers below Rs. 2000":["P102","P107"],
    "waterproof backpacks under 2000":["P109"],
    "waterproof bags up to 2000":["P109","P114"],
    "water resistant backpack":["P108"],
    "P106":["P106"],
    "P113 waterproof":"decline",
    "under 1000":"clarify",
    "red running shoes":"decline",
    "P999":"decline",
    "leather shoes":"decline",
    "shoes and shirts":"clarify",
    "return policy":["returns"],
    "shipping and warranty":["shipping","warranty"],
}
times = []
for _ in range(30):
    for query, expected in cases.items():
        start = perf_counter()
        r = answer(db, query)
        times.append((perf_counter()-start)*1000)
        actual = [c.get("id",c.get("topic")) for c in r["claims"]] or r["kind"]
        assert actual == expected, (query,actual)
        assert all(verify(db,r["kind"],c) for c in r["claims"])
assert answer(db,"under 1250","shoes")["claims"][0]["id"] == "P103"
for q, edit in [("P102",dict(price=1)),("returns",dict(body="Unlimited"))]:
    r = answer(db,q)
    assert not verify(db,r["kind"],r["claims"][0]|edit)
times.sort()
print(f"{len(cases)} cases passed. Engine p50 {times[len(times)//2]:.3f} ms, p95 {times[int(len(times)*.95)]:.3f} ms. Default model tokens: 0")
app = AppTest.from_file("app.py",default_timeout=20).run()
assert not app.exception
app.chat_input[0].set_value(next(iter(cases))).run()
assert not app.exception and "P102" in app.expander[0].label
app.chat_input[0].set_value("Shipping").run()
assert not app.exception and "shipping" in app.expander[-1].label
print("Chat smoke test passed")
