
import json
import os
import re
import sys
import time
from datetime import datetime, timezone

import requests
from html import unescape

# ==========================================
# CONFIGURATION
# ==========================================

MERCHANT_CODE = os.getenv(
    "LIGHTSPEED_MERCHANT_CODE", "FNBVHVLC"
)

LOCATION_CODE = os.getenv(
    "LIGHTSPEED_LOCATION_CODE", "C-ordering"
)

BASE_URL = "https://mylightspeed.app/api/oa/pos/v1/menu"
SESSION_URL = "https://mylightspeed.app/api/oa/initialize-session"

OUTPUT_FILE = "menu_nl.json"

session = requests.Session()

session.headers.update({
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Referer": (
        f"https://mylightspeed.app/"
        f"{MERCHANT_CODE}/{LOCATION_CODE}/menu"
    ),
    "Origin": "https://mylightspeed.app",
})


# ==========================================
# HTTP HELPERS
# ==========================================

def get_json(url, params=None):
    response = session.get(
        url,
        params=params,
        timeout=30
    )

    print(f"GET {response.status_code}: {response.url}")

    response.raise_for_status()

    return response.json()


# ==========================================
# SESSION INITIALIZATION
# ==========================================

def initialize_session():
    print("\nInitializing Lightspeed session...")

    url = (
        f"{SESSION_URL}"
        f"?merchantCode={MERCHANT_CODE}"
        f"&location={LOCATION_CODE}"
    )

    data = get_json(url)

    session_data = data.get("session", {})

    if not session_data.get("merchantId"):
        raise RuntimeError(
            "Lightspeed did not return a valid merchant session."
        )

    print(
        "Restaurant:",
        data.get("merchantConfig", {}).get("businessName")
    )

    print(
        "Merchant ID:",
        session_data.get("merchantId")
    )

    return data


# ==========================================
# CATEGORY EXTRACTION
# ==========================================

def get_categories():
    print("\nFetching categories...")

    data = get_json(f"{BASE_URL}/categories")

    if not isinstance(data, list):
        raise RuntimeError(
            "Unexpected categories response format."
        )

    categories = [
        category for category in data
        if category.get("id") is not None
    ]

    print(f"Found {len(categories)} categories.")

    for category in categories:
        print(
            f"  {category.get('name')}: "
            f"{category.get('itemsCount')} items"
        )

    return categories


# ==========================================
# TEXT EXTRACTION
# ==========================================

def clean_html(value):
    if not value:
        return ""

    value = re.sub(
        r"<br\s*/?>",
        "\n",
        value,
        flags=re.I
    )

    value = re.sub(
        r"</p\s*>",
        "\n",
        value,
        flags=re.I
    )

    value = re.sub(
        r"<[^>]+>",
        "",
        value
    )

    value = unescape(value)

    return re.sub(
        r"\s+",
        " ",
        value
    ).strip()


def get_localized_text(texts):
    if not isinstance(texts, list):
        return {
            "name": "",
            "description": ""
        }

    # Dutch first, English as fallback
    for language in ("nl", "en"):

        for text_item in texts:

            if text_item.get("locale") == language:

                name = (
                    text_item.get("friendlyDisplayName")
                    or ""
                )

                description = clean_html(
                    text_item.get("description", "")
                )

                if name or description:
                    return {
                        "name": name.strip(),
                        "description": description
                    }

    return {
        "name": "",
        "description": ""
    }


# ==========================================
# ITEM EXTRACTION
# ==========================================

def normalize_item(item):

    localized = get_localized_text(
        item.get("texts", [])
    )

    name = (
        localized["name"]
        or item.get("name", "")
    )

    return {
        "sku": item.get("sku"),

        "name": name,

        "description": localized["description"],

        "price": (
            item.get("unitPriceCents", 0) / 100
            if item.get("unitPriceCents") is not None
            else None
        ),

        "allergens": item.get(
            "allergenCodes", []
        ),

        "unknown_allergens": item.get(
            "unknown_allergens", []
        ),

        "contains_alcohol": item.get(
            "containsAlcohol"
        ),

        "alcohol_percentage": item.get(
            "alcoholPercentage"
        )
    }


# ==========================================
# FETCH CATEGORY ITEMS
# ==========================================

def get_category_items(category):

    category_id = category["id"]

    category_name = category.get(
        "name", "Unknown"
    )

    expected = category.get(
        "itemsCount", 0
    )

    print(
        f"\nFetching {category_name} "
        f"(expected: {expected})"
    )

    all_items = []

    page = 0

    while True:

        url = (
            f"{BASE_URL}/categories/"
            f"{category_id}/items"
        )

        response = get_json(
            url,
            params={"page": page}
        )

        items = response.get("data", [])

        if not isinstance(items, list):
            raise RuntimeError(
                f"Invalid item data for {category_name}"
            )

        if not items:
            break

        all_items.extend(items)

        metadata = response.get(
            "metadata", {}
        )

        next_page = metadata.get("next")

        print(
            f"  Page {page}: "
            f"{len(items)} items "
            f"(total: {len(all_items)})"
        )

        if next_page is None:
            break

        page += 1

        time.sleep(0.2)

    normalized = [
        normalize_item(item)
        for item in all_items
        if item.get("type") == "menuItem"
    ]

    if len(all_items) != expected:
        print(
            f"WARNING: {category_name}: "
            f"expected {expected}, "
            f"received {len(all_items)}"
        )

    return normalized


# ==========================================
# MAIN
# ==========================================

def main():

    print("=" * 50)
    print("LIGHTSPEED MENU SYNCHRONIZATION")
    print("=" * 50)

    initialize_session()

    categories = get_categories()

    menu = {
        "restaurant": "Restaurant Da Gabriële",
        "currency": "EUR",
        "language": "nl",
        "last_updated": datetime.now(
            timezone.utc
        ).isoformat(),
        "categories": []
    }

    total_items = 0
    failed_categories = []

    for category in categories:

        try:

            items = get_category_items(category)

            converted_category = {
                "id": category["id"],
                "name": category.get("name", ""),
                "items": items
            }

            menu["categories"].append(
                converted_category
            )

            total_items += len(items)

        except Exception as error:

            print(
                f"ERROR in category "
                f"{category.get('name')}: {error}"
            )

            failed_categories.append(
                category.get("name")
            )

    # Do not overwrite the existing menu
    # when one or more categories failed.
    if failed_categories:
        print("\nWARNING: Synchronization incomplete.")
        print("Failed categories:", failed_categories)
        sys.exit(1)

    with open(
        OUTPUT_FILE,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            menu,
            file,
            ensure_ascii=False,
            indent=2
        )

    print("\n" + "=" * 50)
    print("SYNCHRONIZATION RESULTS")
    print("=" * 50)

    print("Categories:", len(categories))
    print("Total items:", total_items)
    print("Output:", OUTPUT_FILE)

    print("\nSynchronization completed!")


if __name__ == "__main__":

    try:
        main()

    except Exception as error:

        print("\nFATAL ERROR:", error)
        sys.exit(1)
