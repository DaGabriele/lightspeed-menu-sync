
import json
import os
import re
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

MENU_URL = "https://mylightspeed.app/FZGOMZJW/C-ordering/menu/"

OUTPUT_DIR = "output"
os.makedirs(OUTPUT_DIR, exist_ok=True)

categories = []
items_by_category = {}

requests_log = []
responses_log = []


# --------------------------------------------------
# NETWORK REQUEST LISTENER
# --------------------------------------------------

def capture_request(request):

    url = request.url

    if "/api/oa/" not in url:
        return

    entry = {
        "method": request.method,
        "url": url,
        "resource_type": request.resource_type
    }

    requests_log.append(entry)

    print(
        "MENU REQUEST:",
        request.method,
        url
    )


# --------------------------------------------------
# NETWORK RESPONSE LISTENER
# --------------------------------------------------

def capture_response(response):

    url = response.url

    if "/api/oa/" not in url:
        return

    print(
        "MENU RESPONSE:",
        response.status,
        url
    )

    entry = {
        "status": response.status,
        "url": url
    }

    try:
        if response.status != 200:
            responses_log.append(entry)
            return

        data = response.json()

        entry["data_type"] = type(data).__name__

        path = urlparse(url).path

        # Capture category list
        if path.rstrip("/").endswith("/categories"):

            if isinstance(data, list):

                categories.clear()
                categories.extend(data)

                entry["captured_categories"] = len(data)

                print(
                    "CAPTURED CATEGORIES:",
                    len(data)
                )

        # Capture category items
        match = re.search(
            r"/categories/(\d+)/items",
            path
        )

        if match and isinstance(data, list):

            category_id = match.group(1)

            items_by_category[category_id] = data

            entry["category_id"] = category_id
            entry["captured_items"] = len(data)

            print(
                f"CAPTURED ITEMS: "
                f"{category_id} = {len(data)}"
            )

        entry["data"] = data

    except Exception as error:

        entry["error"] = str(error)

        print(
            "RESPONSE ERROR:",
            error
        )

    responses_log.append(entry)


# --------------------------------------------------
# MAIN
# --------------------------------------------------

with sync_playwright() as p:

    browser = p.chromium.launch(
        headless=True
    )

    page = browser.new_page(
        viewport={
            "width": 1440,
            "height": 900
        }
    )

    # Register listeners BEFORE opening the page
    page.on("request", capture_request)
    page.on("response", capture_response)

    print("\nOpening Lightspeed menu...\n")

    page.goto(
        MENU_URL,
        wait_until="domcontentloaded",
        timeout=60000
    )

    page.wait_for_timeout(5000)

    # --------------------------------------------------
    # CLICK EACH CATEGORY
    # --------------------------------------------------

    category_names = [
        "Voorgerechten",
        "Pasta",
        "Pizze",
        "Vlees",
        "Vis / overige",
        "Bijgerechten / extra's",
        "Desserts"
    ]

    print("\n--- CLICKING CATEGORIES ---\n")

    for name in category_names:

        try:

            locator = page.get_by_text(
                name,
                exact=True
            ).first

            locator.click(
                timeout=5000
            )

            print("Clicked category:", name)

            page.wait_for_timeout(3000)

        except Exception as error:

            print(
                "Could not click:",
                name,
                str(error)[:200]
            )

    # --------------------------------------------------
    # SCROLL THROUGH PAGE
    # --------------------------------------------------

    print("\n--- SCROLLING PAGE ---\n")

    previous_position = -1
    stable_steps = 0

    for step in range(100):

        page.mouse.wheel(
            0,
            650
        )

        page.wait_for_timeout(1200)

        position = page.evaluate(
            "() => window.scrollY"
        )

        print(
            f"Scroll {step + 1}: "
            f"position={position}"
        )

        if position == previous_position:
            stable_steps += 1
        else:
            stable_steps = 0

        previous_position = position

        if stable_steps >= 6:
            break

    page.wait_for_timeout(4000)

    # --------------------------------------------------
    # SAVE RESULTS
    # --------------------------------------------------

    result = {
        "categories": categories,
        "items_by_category": items_by_category,
        "requests": requests_log,
        "responses": responses_log
    }

    with open(
        f"{OUTPUT_DIR}/captured_menu.json",
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            result,
            file,
            ensure_ascii=False,
            indent=2
        )

    with open(
        f"{OUTPUT_DIR}/requests.json",
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            requests_log,
            file,
            ensure_ascii=False,
            indent=2
        )

    # --------------------------------------------------
    # SUMMARY
    # --------------------------------------------------

    print("\n================================")
    print("INSPECTION RESULTS")
    print("================================")

    print(
        "Categories found:",
        len(categories)
    )

    print(
        "API requests:",
        len(requests_log)
    )

    print(
        "API responses:",
        len(responses_log)
    )

    total_items = 0

    for category in categories:

        category_id = str(category["id"])

        found = len(
            items_by_category.get(
                category_id,
                []
            )
        )

        expected = category.get(
            "itemsCount",
            "?"
        )

        print(
            f'{category["name"]}: '
            f'{found}/{expected}'
        )

        total_items += found

    print("--------------------------------")
    print(
        "Total captured items:",
        total_items
    )
    print("================================")

    browser.close()
