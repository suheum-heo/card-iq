"""Shared purchase evidence. A merchant hint never establishes a booking channel."""

import json
import re
import unicodedata
from pathlib import Path

MCC = {
    "5812": "Dining",
    "5814": "Dining",
    "5411": "Groceries",
    "5541": "Gas",
    "5542": "Gas",
    "7011": "Travel",
    "4511": "Travel",
    "6513": "Rent",
    "5912": "Drugstores",
    "5300": "Other",
    "5310": "Other",
    "5311": "Other",
}
with Path(__file__).with_name("cards.json").open() as f:
    labels = {
        r["category"].casefold(): r["category"]
        for card in json.load(f)
        for r in card["rules"]
    }
labels.update({v.casefold(): v for v in MCC.values()})
labels.update(
    {
        "food & drink": "Dining",
        "restaurants": "Dining",
        "food & dining": "Dining",
        "grocery": "Groceries",
        "gas stations": "Gas",
    }
)


def normalize(value):
    value = (
        unicodedata.normalize("NFKC", value)
        .casefold()
        .replace("’", "")
        .replace("'", "")
    )
    return " ".join(re.sub("[^a-z0-9]+", " ", value).split())


# Require a complete name or a store number before a free-form location.
brands = [
    (re.compile("(?:" + pattern + r")(?: (?:store )?\d+\b.*)?$"), brand, category)
    for pattern, brand, category in [
        (
            "wal ?mart(?: com| supercenter)?|wm supercenter|wm superctr|wm super center|wmt supercenter",
            "Walmart",
            "Other",
        ),
        ("target(?: com| t)?", "Target", "Other"),
        ("costco gas(?:oline)?", "Costco", "Gas"),
        ("costco(?: whse| wholesale| com)?", "Costco", "Other"),
        ("sams club(?: gas)?|samsclub com", "Sam's Club", "Other"),
        ("bjs(?: wholesale club| wholesale)?", "BJ's", "Other"),
        ("whole foods(?: market)?|trader joes|kroger|safeway|aldi", "", "Groceries"),
        ("starbucks(?: store)?|chipotle|mcdonalds", "", "Dining"),
        ("cvs pharmacy|walgreens", "", "Drugstores"),
        ("shell(?: oil)?|chevron", "", "Gas"),
    ]
]


def identify(merchant):
    name = normalize(merchant)
    for pattern, brand, category in brands:
        if pattern.fullmatch(name):
            return normalize(brand) or name, category
    return name, None


def excluded(merchant, exclusions):
    return bool(exclusions) and identify(merchant)[0] in {
        normalize(x) for x in exclusions
    }


def classify(raw, code, merchant):
    label = labels.get(raw.strip().casefold())
    mapped = MCC.get(code)
    if label:
        return label, (
            f"MCC suggests {mapped}. Category column takes priority"
            if mapped and mapped != label
            else "Entered category"
        )
    if mapped:
        return mapped, f"MCC {code}"
    if code:
        return "Other", "Unrecognized MCC, using Other"
    hint = identify(merchant)[1]
    if hint:
        return hint, "Merchant estimate, verify category"
    return "Other", "Unclassified, using Other"
