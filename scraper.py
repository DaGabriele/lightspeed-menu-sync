
import json
import os
import requests

from datetime import datetime, timezone

# --------------------------------------------------
# CONFIGURATIE
# --------------------------------------------------

MENU_CODE = "FZGOMZJW"

MENU_URL = (
    f"https://mylightspeed.app/{MENU_CODE}/C-ordering/menu"
)

BASE_URL = "https://mylightspeed.app/api/oa/pos/v1/menu"

HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "application/json",
    "Referer": MENU_URL,
}

OUTPUT_FILE = "data/menu.json"


# --------------------------------------------------
# HTTP REQUESTS
# --------------------------------------------------

session = requests.Session()
session.headers.update(HEADERS)


def get_json(url):
    response = session.get(url, timeout=30)
    response.raise_for_status()
    return response.json()


# --------------------------------------------------
# MENU VERWERKEN
# --------------------------------------------------

def get_dutch_text(item):
    texts = item.get("texts", [])

    for text in texts:
        if text.get("locale") == "nl":
            return {
                "name": (
                    text.get("friendlyDisplayName")
                    or item.get("name", "")
                ),
                "description": text.get("description", "")
            }

    return {
        "name": item.get("name", ""),
        "description": ""
    }


def process_item(item):
    dutch = get_dutch_text(item)

    price_cents = item.get("unitPriceCents")

    return {
        "name": dutch["name"],
        "description": dutch["description"],
        "price_cents": price_cents,
        "price": (
            round(price_cents / 100, 2)
            if price_cents is not None
            else None
        ),
        "sku": item.get("sku"),
        "allergens": item.get("allergenCodes", []),
        "contains_alcohol": item.get("containsAlcohol"),
        "alcohol_percentage": item.get("alcoholPercentage"),
        "image": (
            item.get("squareImageUrl")
            or item.get("rawImageUrl")
            or item.get("previewImageUrl")
        ),
    }


# --------------------------------------------------
# SYNCHRONISATIE
# --------------------------------------------------

def main():

    print("Starting Lightspeed menu synchronization...")

    # Haal categorieën op van jouw menu
    categories = get_json(f"{BASE_URL}/categories")

    if not isinstance(categories, list) or not categories:
        raise ValueError("No categories returned by Lightspeed")

    print(f"Found {len(categories)} categories")

    menu = {
        "menu_code": MENU_CODE,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "categories": []
    }

    total_items = 0

    for category in categories:

        category_id = category["id"]
        category_name = category["name"].strip()
        expected_count = category.get("itemsCount")

        print(f"Fetching: {category_name}")

        url = (
            f"{BASE_URL}/categories/"
            f"{category_id}/items?page=0"
        )

        raw_items = get_json(url)

        if not isinstance(raw_items, list):
            raise ValueError(
                f"Unexpected response for {category_name}"
            )

        if expected_count is not None and len(raw_items) != expected_count:
            raise ValueError(
                f"{category_name}: expected {expected_count} items, "
                f"received {len(raw_items)}"
            )

        items = [
            process_item(item)
            for item in raw_items
        ]

        menu["categories"].append({
            "id": category_id,
            "name": category_name,
            "items_count": len(items),
            "items": items
        })

        total_items += len(items)

        print(f"  {len(items)} items received")

    # Alleen opslaan als alles succesvol is opgehaald
    os.makedirs("data", exist_ok=True)

    temporary_file = OUTPUT_FILE + ".tmp"

    with open(temporary_file, "w", encoding="utf-8") as file:
        json.dump(menu, file, ensure_ascii=False, indent=2)

    os.replace(temporary_file, OUTPUT_FILE)

    print("--------------------------------")
    print("Synchronization successful!")
    print(f"Categories: {len(categories)}")
    print(f"Total items: {total_items}")
    print(f"Saved to: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
