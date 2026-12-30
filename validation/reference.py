"""Hand-entered public expectations. Never populate this table from cards.json.

Amounts below are native earnings for a $100 eligible purchase on 2026-10-12.
Offers are the spend component only, taken from observed public pages.
"""

from dataclasses import dataclass

CHASE = "https://creditcards.chase.com/"
CAP = "https://www.capitalone.com/credit-cards/compare/"
BILT = "https://support.biltrewards.com/hc/en-us/articles/42897766682381-Bilt-Card-2-0-Program-Overview"
REI = "https://www.capitalone.com/credit-cards/rei/"
USB = "https://www.usbank.com/credit-cards/altitude-connect-visa-signature-credit-card.html"
CASH = "https://www.capitalone.com/learn-grow/money-management/how-do-cash-back-credit-cards-work/"
TIER = "https://www.capitalone.com/learn-grow/money-management/how-do-you-redeem-credit-card-rewards-and-points/"


@dataclass(frozen=True)
class Reference:
    name: str
    source: str
    fee: int
    unit: str
    expected: dict
    offer: tuple | None


cards = []


def register(name, source, fee, unit, other, rates, offer=None):
    if not source.startswith("https:"):
        source = CHASE + "travel-credit-cards/" + source
    cards.append(Reference(name, source, fee, unit, {"Other": other, **rates}, offer))


register(
    "Chase Sapphire Preferred",
    CHASE + "rewards-credit-cards/sapphire/preferred",
    95,
    "points",
    100,
    {
        "Dining": 300,
        "Gas": 300,
        "Travel": 200,
        "Chase Travel": 500,
        "Chase hotel": 0,
        "Streaming": 300,
        "Online groceries": 300,
    },
    (5000, 75000),
)
register(
    "Chase Freedom Unlimited",
    CHASE + "cash-back-credit-cards/freedom/unlimited",
    0,
    "USD",
    1.5,
    {"Dining": 3, "Drugstores": 3, "Chase Travel": 5, "Chase hotel": 5},
    (500, 200),
)
register(
    "U.S. Bank Altitude Connect",
    USB,
    0,
    "points",
    100,
    {
        "Dining": 200,
        "Groceries": 200,
        "Online groceries": 200,
        "Streaming": 200,
        "Gas": 400,
        "Travel": 400,
        "US Bank prepaid": 500,
    },
    (1000, 20000),
)
register("Bilt Blue", BILT, 0, "points", 100, {})
portal = {"Capital One hotel/car": 500, "Capital One vacation rental": 500}
register(
    "Capital One Venture X",
    CAP,
    395,
    "miles",
    200,
    {**portal, "Capital One hotel/car": 1000, "Capital One flight": 500},
    (4000, 75000),
)
register("Capital One Venture", CAP, 95, "miles", 200, portal, (4000, 75000))
register("Capital One VentureOne", CAP, 0, "miles", 125, portal, (500, 20000))
cash_portal = {"Capital One hotel/car": 5, "Capital One vacation rental": 5}
for suffix, fee, offer in [
    ("", 0, (500, 200)),
    ("One", 39, None),
    (" Student", 0, (300, 100)),
    (" Secured", 0, None),
]:
    register(
        "Capital One Quicksilver" + suffix, CAP, fee, "USD", 1.5, cash_portal, offer
    )
for suffix, fee, offer in [
    ("", 0, (500, 200)),
    ("One", 39, None),
    (" Student", 0, (300, 100)),
]:
    register(
        "Capital One Savor" + suffix,
        CAP,
        fee,
        "USD",
        1,
        {
            **cash_portal,
            "Dining": 3,
            "Groceries": 3,
            "Online groceries": 3,
            "Entertainment": 3,
            "Streaming": 3,
            "Capital One Entertainment": 8,
        },
        offer,
    )
register("REI Co-op Mastercard", REI, 0, "REI reward dollars", 1.5, {"REI": 5})
register("Bilt Obsidian", BILT, 95, "points", 100, {"Dining": 300, "Travel": 200})
register("Bilt Palladium", BILT, 495, "points", 200, {})
register(
    "United Explorer",
    "united/united-explorer",
    150,
    "miles",
    100,
    {"United Airlines": 300, "Dining": 200, "Direct hotel": 200},
    (3000, 70000),
)
register(
    "United Quest",
    "united/united-quest?iCELL=61FY",
    350,
    "miles",
    100,
    {"United Airlines": 400, "Dining": 200, "Travel": 200, "Streaming": 200},
    (4000, 80000),
)
register(
    "United Club",
    "united/club-infinite",
    695,
    "miles",
    100,
    {"United Airlines": 500, "Dining": 200, "Travel": 200},
    (5000, 90000),
)
register(
    "Southwest Rapid Rewards Premier",
    "southwest/premier?iCELL=61FY",
    149,
    "points",
    100,
    {"Southwest": 300, "Dining": 200, "Groceries": 200},
    (1500, 55000),
)
register(
    "Southwest Rapid Rewards Priority",
    "southwest/priority",
    229,
    "points",
    100,
    {"Southwest": 400, "Gas": 200, "Dining": 200},
    (2000, 60000),
)
register(
    "IHG One Rewards Premier Select",
    "ihg-rewards-club/premier-select",
    350,
    "points",
    300,
    {"IHG": 1200, "Dining": 600, "Travel": 600},
    (4000, 150000),
)
register(
    "IHG One Rewards",
    "ihg-rewards-club/one-rewards",
    0,
    "points",
    200,
    {"IHG": 500, "Dining": 300, "Groceries": 300, "Gas": 300},
    (2000, 80000),
)
register(
    "Marriott Bonvoy Bountiful",
    "marriott-bonvoy/bountiful",
    250,
    "points",
    200,
    {"Marriott": 600, "Dining": 400, "Groceries": 400},
    (4000, 85000),
)
register(
    "Marriott Bonvoy Bold",
    "marriott-bonvoy/bold",
    0,
    "points",
    100,
    {"Marriott": 300, "Groceries": 200, "Streaming": 200},
    (1000, 45000),
)
for name, path in [
    ("British Airways", "british-airways"),
    ("Aer Lingus", "aer-lingus"),
    ("Iberia", "iberia"),
]:
    register(
        name + " Visa Signature",
        path,
        95,
        "Avios",
        100,
        {"Avios flight": 300, "Direct hotel": 200},
        (5000, 75000),
    )
register(
    "Aeroplan Card",
    "aircanada/aeroplan",
    195,
    "points",
    100,
    {"Air Canada": 300, "Travel": 300, "Dining": 300, "Groceries": 300, "Gas": 200},
    (3000, 60000),
)

# Inputs used in U.S. Bank's public calculator, annual earnings before the conditional welcome offer.
US_BANK_RUNS = [
    ((100, 200, 500, 300, 400), 45600),
    ((0, 0, 300, 0, 0), 14400),
    ((0, 0, 400, 0, 0), 16800),
    ((0, 0, 0, 0, 100), 1200),
]
