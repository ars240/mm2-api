import logging
import re
import time

import requests
from bs4 import BeautifulSoup

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BASE_URL = "https://mm2values.com/"

CATEGORIES = {
    "godly": "?p=godly",
    "chroma": "?p=chroma",
    "ancient": "?p=ancient",
    "unique": "?p=unique",
    "vintage": "?p=vintage",
    "legendary": "?p=legend",
    "rare": "?p=rare",
    "uncommon": "?p=uncommon",
    "common": "?p=common",
    "pets": "?p=pets",
    "misc": "?p=misc",
}

TRIES = 3
# a page that suddenly has far fewer items than last time is treated as broken
MIN_KEEP = 0.8

cached_data = {cat: [] for cat in CATEGORIES}

# the site's own calculator: stackValue(i80.value,'.44','80') -> worth 0.44, item id 80
CALC = re.compile(r"stackValue\([^,]*,\s*'([^']*)'\s*,\s*'(\d+)'")


def to_number(text):
    """'4,400' -> 4400, '.44' -> 0.44, anything else -> None"""
    text = (text or "").replace(",", "").strip()
    if not re.fullmatch(r"\d+(\.\d*)?|\.\d+", text):
        return None
    number = float(text)
    return int(number) if number.is_integer() else number


def field(text, name):
    match = re.search(name + r":\s*(.*?)\s*(?= - Rarity:|\n|$)", text, re.I)
    return match.group(1).strip() if match and match.group(1).strip() else "N/A"


def parse_item(stack, category):
    name_tag = stack.find("b")
    name = " ".join(name_tag.text.split()) if name_tag else ""
    if not name:
        return None

    text = stack.get_text(separator="\n")
    value = field(text, "Value")
    calc = CALC.search(str(stack))
    worth = to_number(calc.group(1)) if calc else None
    if worth is None:
        worth = to_number(value)

    image = ""
    img = stack.find("img")
    if img and img.get("src"):
        image = img["src"] if img["src"].startswith("http") else BASE_URL + img["src"]

    return {
        "id": int(calc.group(2)) if calc else None,
        "name": name,
        "value": value,    # the text shown on the site, e.g. "4 X (T1) Legend"
        "worth": worth,    # the same value as a plain number, e.g. 0.44
        "range": field(text, "Range"),
        "demand": field(text, "Demand"),
        "rarity": field(text, "Rarity"),
        "stability": field(text, "Stability"),
        "image": image,
        "category": category,
    }


def parse_page(html, category):
    items = []
    for stack in BeautifulSoup(html, "html.parser").find_all("div", class_="stackable"):
        try:
            item = parse_item(stack, category)
        except Exception as e:
            logger.warning(f"Error parsing an item in {category}: {e}")
            continue
        if item:
            items.append(item)
    return items


def scrape_category(category, suffix):
    for attempt in range(1, TRIES + 1):
        try:
            response = requests.get(BASE_URL + suffix, timeout=20)
            response.raise_for_status()
            items = parse_page(response.text, category)
            if items:
                return items
            logger.warning(f"{category}: page had no items (try {attempt}/{TRIES})")
        except requests.RequestException as e:
            logger.warning(f"{category}: {e} (try {attempt}/{TRIES})")
        time.sleep(3 * attempt)
    return []


def update_all_data():
    """Refreshes every category. A broken one keeps its old items. Returns the names of the broken ones."""
    failed = []
    for category, suffix in CATEGORIES.items():
        items, old = scrape_category(category, suffix), cached_data[category]
        if not items or len(items) < len(old) * MIN_KEEP:
            logger.error(f"{category}: got {len(items)} items, had {len(old)} - keeping the old ones")
            failed.append(category)
        else:
            logger.info(f"{category}: {len(items)} items")
            cached_data[category] = items
        time.sleep(1)
    return failed


def get_updated():
    """When the site itself last changed its values, e.g. '12/15/2026 02:04:49pm EST' (None if not found)"""
    try:
        html = requests.get(BASE_URL + "?p=home", timeout=20).text
    except requests.RequestException as e:
        logger.warning(f"home page: {e}")
        return None
    text = " ".join(BeautifulSoup(html, "html.parser").get_text(" ").split())
    match = re.search(r"VALUES UPDATED:\s*(\d+/\d+/\d{4} [\d:]+\s*[ap]m \w+)", text, re.I)
    return match.group(1) if match else None


def get_all_items():
    return [item for items in cached_data.values() for item in items]


def get_category(category):
    return cached_data.get(category, [])
