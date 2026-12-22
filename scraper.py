
import json
import os
import re
import sys
import time
import tempfile
from datetime import datetime, timezone
from html import unescape

import requests


# ==========================================
# CONFIGURATION
# ==========================================

LOCATION_CODE = os.getenv(
    "LIGHTSPEED_LOCATION_CODE", "C-ordering"
)

BASE_URL = "https://mylightspeed.app/api/oa/pos/v1/menu"

SESSION_URL = "https://mylightspeed.app/api/oa/initialize-session"

RESTAURANT_NAME = "Restaurant Da Gabriële"

# Each merchant gets its own JSON output file.

MERCHANTS = [
    {
        "name": "Main menu",
        "code": "FNBVHVLC",
        "output": "menu_nl.json"
    },
    {
        "name": "Desserts",
        "code": "CWPSFSGJ",
        "output": "desserts_nl.json"
    },
    {
        "name": "Groups",
        "code": "BKSVBKPO",
        "output": "groups_nl.json"
    },
    {
        "name": "Wine",
        "code": "WQJPHGTU",
        "output": "wine_nl.json"
    }
]


# ==========================================
# HTTP SESSION
# ==========================================

def create_session(merchant_code):

    session = requests.Session()

    session.headers.update({
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json, text/plain, */*",
        "Referer": (
            f"https://mylightspeed.app/"
            f"{merchant_code}/{LOCATION_CODE}/menu"
        ),
        "Origin": "https://mylightspeed.app",
    })

    return session


# ==========================================
# HTTP HELPERS
# ==========================================

def get_json(session, url, params=None):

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

def initialize_session(session, merchant_code):

    print("\nInitializing Lightspeed session...")

    url = f"{SESSION_URL}"

    data = get_json(
        session,
        url,
        params={
            "merchantCode": merchant_code,
            "location": LOCATION_CODE
        }
    )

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

def get_categories(session):

    print("\nFetching categories...")

    data = get_json(
        session,
        f"{BASE_URL}/categories"
    )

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

    # Dutch first, English as fallback.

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

def get_category_items(session, category):

    category_id = category["id"]

    category_name = category.get(
        "name", "Unknown"
    )

    expected = category.get("itemsCount")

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
            session,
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

    if expected is not None and len(all_items) != expected:

        print(
            f"WARNING: {category_name}: "
            f"expected {expected}, "
            f"received {len(all_items)}"
        )

    return normalized


# ==========================================
# BUILD MENU FOR ONE MERCHANT
# ==========================================

def scrape_merchant(merchant):

    merchant_name = merchant["name"]
    merchant_code = merchant["code"]
    output_file = merchant["output"]

    print("\n" + "=" * 60)
    print(f"SCRAPING: {merchant_name}")
    print(f"MERCHANT CODE: {merchant_code}")
    print(f"OUTPUT: {output_file}")
    print("=" * 60)

    session = create_session(merchant_code)

    try:

        initialize_session(
            session,
            merchant_code
        )

        categories = get_categories(session)

        menu = {
            "restaurant": RESTAURANT_NAME,
            "currency": "EUR",
            "language": "nl",
            "last_updated": datetime.now(
                timezone.utc
            ).isoformat(),
            "categories": []
        }

        total_items = 0

        for category in categories:

            items = get_category_items(
                session,
                category
            )

            converted_category = {
                "id": category["id"],
                "name": category.get("name", ""),
                "items": items
            }

            menu["categories"].append(
                converted_category
            )

            total_items += len(items)

        if not categories:

            raise RuntimeError(
                "No categories returned by Lightspeed."
            )

        return menu, total_items

    finally:

        session.close()


# ==========================================
# SAFE JSON OUTPUT
# ==========================================

def save_json(menu, output_file):

    directory = os.path.dirname(
        os.path.abspath(output_file)
    )

    temp_path = None

    try:

        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=directory,
            suffix=".tmp",
            delete=False
        ) as file:

            temp_path = file.name

            json.dump(
                menu,
                file,
                ensure_ascii=False,
                indent=2
            )

        # Replace the old JSON only after
        # the new JSON has been written successfully.

        os.replace(
            temp_path,
            output_file
        )

    finally:

        if temp_path and os.path.exists(temp_path):

            os.remove(temp_path)


# ==========================================
# MAIN
# ==========================================

def main():

    print("=" * 60)
    print("LIGHTSPEED MULTI-MERCHANT SYNCHRONIZATION")
    print("=" * 60)

    successful = []
    failed = []

    for merchant in MERCHANTS:

        try:

            menu, total_items = scrape_merchant(
                merchant
            )

            save_json(
                menu,
                merchant["output"]
            )

            successful.append({
                "name": merchant["name"],
                "output": merchant["output"],
                "categories": len(menu["categories"]),
                "items": total_items
            })

            print(
                f"\nSUCCESS: {merchant['name']}"
            )

            print(
                f"Saved: {merchant['output']}"
            )

            print(
                f"Categories: {len(menu['categories'])}"
            )

            print(
                f"Items: {total_items}"
            )

        except Exception as error:

            print(
                f"\nERROR: {merchant['name']}: {error}"
            )

            failed.append({
                "name": merchant["name"],
                "error": str(error)
            })

    # ======================================
    # FINAL RESULTS
    # ======================================

    print("\n" + "=" * 60)
    print("SYNCHRONIZATION RESULTS")
    print("=" * 60)

    print("\nSuccessful:")

    for result in successful:

        print(
            f"  {result['name']}: "
            f"{result['items']} items -> "
            f"{result['output']}"
        )

    print("\nFailed:")

    if failed:

        for result in failed:

            print(
                f"  {result['name']}: "
                f"{result['error']}"
            )

    else:

        print("  None")

    print("\n" + "=" * 60)

    print(
        f"Successful merchants: {len(successful)}/4"
    )

    print(
        f"Failed merchants: {len(failed)}/4"
    )

    print("=" * 60)

    if failed:

        print(
            "\nWARNING: Synchronization incomplete."
        )

        sys.exit(1)

    print(
        "\nAll four menus synchronized successfully!"
    )


if __name__ == "__main__":

    try:

        main()

    except Exception as error:

        print("\nFATAL ERROR:", error)

        sys.exit(1)
