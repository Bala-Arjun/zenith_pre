"""End-to-end unnamed product searches, one pair per catalogue type."""

from proofcart import respond, verified

CASES = {
    "Air Fryers": ("make crispy fries with less oil", "kam tel mein crispy snacks banane"),
    "Art & Craft Kits": ("make creative paper cutouts", "kagaz cutting aur gluing karne"),
    "Backpacks": ("carry gear on both shoulders", "peeth par samaan le jane"),
    "Badminton Rackets": ("smash a shuttlecock", "shuttle maarne"),
    "Bedsheets": ("cover my mattress", "gadde par bichane"),
    "Bluetooth Speakers": ("play music loudly at a party", "tez gaane bajane"),
    "Board Games": ("play dice with family", "family ke saath paasa khelne"),
    "Body Lotion": ("moisturize dry skin", "sukhi skin ko naram karne"),
    "Building Blocks": ("stack pieces into towers", "tower banane"),
    "Calculators": ("do quick math", "jaldi hisab karne"),
    "Chargers": ("charge my device from a wall socket", "socket se mobile charge karne"),
    "Colours & Crayons": ("shade my drawings", "drawing mein rang bharne"),
    "Computer Mouse": ("move the cursor on my screen", "cursor chalane"),
    "Cricket Bats": ("hit sixes on the pitch", "chakke lagane"),
    "Curtains": ("block light from my windows", "khidki se roshni rokne"),
    "Cushion Covers": ("dress up the pillows on my couch", "sofa ke takiye sajane"),
    "Deodorants & Perfumes": ("smell fresh all day", "pasine ki badbu hatane"),
    "Desk Organisers": ("keep stationery tidy on my table", "table par stationery rakhne"),
    "Dinner Sets": ("serve guests on matching plates", "mehman ko thali mein khana parosne"),
    "Duffel Bags": ("carry my gym clothes", "gym ka samaan le jane"),
    "Dumbbells": ("do bicep curls", "haath se wazan uthane"),
    "Electric Kettles": ("boil water for tea", "paani garam karne"),
    "Ethnic Footwear": ("wear on my feet at a traditional wedding", "shaadi mein pairon mein pehenne"),
    "Face Wash": ("clean dirt off my face", "chehra saaf karne"),
    "Fans": ("circulate air around the room", "thandi hawa chalane"),
    "Files & Folders": ("organize loose documents", "kagaz sambhalne"),
    "Flip-Flops & Slippers": ("wear on my feet indoors", "ghar mein pairon mein pehenne"),
    "Footballs": ("kick into a goal", "goal maarne"),
    "Formal Shoes": ("wear on my feet for an interview", "office mein pairon mein pehenne"),
    "Frying Pans": ("fry eggs for breakfast", "anda talne"),
    "Geometry Boxes": ("draw circles and measure angles", "gola banane"),
    "Gym Gloves": ("protect my palms when lifting", "gym mein grip sudharne"),
    "Hair Dryers": ("dry my hair after a shower", "baal sukhane"),
    "Hair Oil": ("massage my scalp", "sir ki champi karne"),
    "Hair Straighteners": ("straighten curly hair", "baal seedhe karne"),
    "Hand Blenders": ("puree soup in the pot", "soup smooth banane"),
    "Handbags": ("carry makeup in a purse", "haath mein makeup le jane"),
    "Hoodies & Sweatshirts": ("wear as a warm pullover with a hood", "thand mein topi wala pehenne"),
    "Induction Cooktops": ("cook using electricity at home", "bijli se khana pakane"),
    "Irons": ("remove wrinkles from clothes", "kapdo ki silwate hatane"),
    "Jackets": ("wear as an outer layer in winter", "sardi mein zip wala pehenne"),
    "Jeans": ("wear as denim trousers", "denim wali pant pehenne"),
    "Jigsaw Puzzles": ("assemble a picture from pieces", "tasveer ke tukde jodne"),
    "Kadai & Woks": ("deep fry pakoras", "pakode talne"),
    "Keyboards": ("type on a desktop", "computer par typing karne"),
    "Kids School Shoes": ("wear on my feet with a school uniform", "school uniform ke saath pairon mein pehenne"),
    "Kids Wear": ("dress my child in a casual outfit", "bacche ke kapde lene"),
    "Kurtas": ("wear as festive clothing for men", "ladko ko tyohar par pehenne"),
    "Kurtis": ("wear over leggings for women", "ladkiyon ko leggings ke saath pehenne"),
    "Laptop Sleeves": ("protect my laptop from scratches", "laptop ko scratch se bachane"),
    "Lip Balm": ("soothe chapped lips", "phate honth theek karne"),
    "Lunch Boxes": ("pack a meal for work", "khana office le jane"),
    "Mixer Grinders": ("grind dry spices", "masale peesne"),
    "Mobile Stands": ("prop my phone upright", "mobile ko table par tikane"),
    "Notebooks": ("write notes during lectures", "class ke notes likhne"),
    "Pencils": ("write then erase mistakes", "likhne ke baad mitane"),
    "Pens": ("sign documents in ink", "syahi se likhne"),
    "Power Banks": ("charge devices while travelling", "safar mein mobile charge karne"),
    "Pressure Cookers": ("cook lentils quickly", "jaldi daal pakane"),
    "Remote Control Cars": ("drive a toy from across the room", "door se khilona chalane"),
    "Resistance Bands": ("do stretching with elastic", "rubber se kasrat karne"),
    "Room Heaters": ("keep my room warm", "kamra garam rakhne"),
    "Running Shoes": ("support my feet while jogging", "daudne ke waqt pairon mein pehenne"),
    "STEM Kits": ("try science experiments at home", "science ke prayog karne"),
    "Sandals": ("wear open footwear with straps", "pairon mein khuli straps pehenne"),
    "Sandwich Makers": ("grill filled bread slices", "stuffed bread grill karne"),
    "Sarees": ("drape six yards of fabric", "shaadi mein traditional kapda lapetne"),
    "School Bags": ("carry my school books", "school ki kitabe le jane"),
    "Shaker Bottles": ("mix protein powder", "protein gholne"),
    "Shampoo": ("wash my hair", "baal dhone"),
    "Shirts": ("wear with a collar and buttons at work", "office mein collar wala pehenne"),
    "Skipping Ropes": ("jump for a cardio workout", "exercise mein koodne"),
    "Sneakers": ("wear as casual footwear", "daily pairon mein pehenne"),
    "Soft Toys": ("cuddle at bedtime", "bacche ko gale lagane"),
    "Sticky Notes": ("stick reminders on my monitor", "reminder chipkane"),
    "Storage Containers": ("store leftover grains airtight", "anaaj rakhne"),
    "Sunscreen": ("protect skin from uv rays", "dhoop se skin bachane"),
    "T-Shirts": ("wear with a round neck", "round gale wala pehenne"),
    "Tawa": ("cook rotis", "roti sekne"),
    "Toasters": ("brown bread slices", "bread kurkura banane"),
    "Towels": ("dry my body after a bath", "nahane ke baad body ponchne"),
    "Track Pants": ("wear as workout bottoms", "gym mein lower pehenne"),
    "Trimmers": ("shape my beard", "daadhi set karne"),
    "Trolley Bags": ("roll luggage through the airport", "pahiye par samaan kheenchne"),
    "USB Cables": ("transfer files from phone to pc", "mobile se data transfer karne"),
    "Walking Shoes": ("support my feet on a morning walk", "tehalne ke liye pairon mein pehenne"),
    "Wallets": ("keep cash in my pocket", "jeb mein paise rakhne"),
    "Water Bottles": ("carry drinking water", "paani le jane"),
    "Wired Earphones": ("listen to music through a cable", "taar se gaane sunne"),
    "Wireless Earbuds": ("listen with tiny cordless devices in my ears", "kaan mein bluetooth laga kar sunne"),
    "Yoga Mats": ("practice asanas on the floor", "yoga karne"),
}


def check_purposes(cat):
    assert set(CASES) == set(cat.types.values())
    failures = []
    for category, (english, hindi) in CASES.items():
        for query, yes in (
            (f"I need something to {english}", "yes"),
            (f"What can I use to {english}?", "yes"),
            (f"Could you recommend something to {english} please?", "yes"),
            (f"Mujhe {hindi} ke liye kuch chahiye", "haan"),
            (f"Bhai {hindi} ke liye kya loon?", "haan"),
            (f"Mereko {hindi} ke liye koi cheez chaiye", "haan"),
        ):
            prompt, pending = respond(cat, query)
            if (prompt["action"] != "clarify" or prompt["cited_product_ids"]
                    or "suggestion" not in pending or category.lower() not in prompt["answer_text"]):
                failures.append((query, prompt["answer_text"][:70]))
                continue
            answer, _ = respond(cat, yes, pending)
            ids = answer["cited_product_ids"]
            if not (answer["action"] == "answer" and ids and verified(cat, answer)
                    and all(cat.products[sku]["sub_category"] == category for sku in ids)):
                failures.append((query, answer["answer_text"][:70]))
    assert not failures, failures
    print(f"Confirmed {6 * len(CASES)} unnamed searches across {len(CASES)} types. MiniLM enabled: {bool(cat.ranker)}")
