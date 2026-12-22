
import json
import os
import re
from urllib.parse import urlparse, parse_qs

from playwright.sync_api import sync_playwright

MENU_URL = "https://mylightspeed.app/FZGOMZJW/C-ordering/menu/"

OUTPUT_DIR = "output"
os.makedirs(OUTPUT_DIR, exist_ok=True)

categories = []
items_by_category = {}

def capture_response(response):
    url = response.url

    if "/api/oa/pos/v1/menu/categories" not in url:
        return

    try:
        if response.status != 200:
            print("Ignored response:", response.status, url)
            return

        data = response.json()
        path = urlparse(url).path

        # Categories response
        if path.rstrip("/").endswith("/categories"):
            if isinstance(data, list):
                categories.clear()
                categories.extend(data)
                print("Captured categories:", len(data))
            return

        # Items response
        match = re.search(
            r"/categories/(\d+)/items",
            path
        )

        if match and isinstance(data, list):
            category_id = match.group(1)

            items_by_category[category_id] = data

            print(
                f"Captured category {category_id}: "
                f"{len(data)} items"
            )

    except Exception as error:
        print("Could not process response:", error)


with sync_playwright() as p:

    browser = p.chromium.launch(headless=True)

    page = browser.new_page(
        viewport={"width": 1440, "height": 900}
    )

    page.on("response", capture_response)

    print("Opening menu...")

    page.goto(
        MENU_URL,
        wait_until="domcontentloaded",
        timeout=60000
    )

    page.wait_for_timeout(5000)

    # Scroll gradually to trigger lazy loading
    previous_position = -1
    stable_steps = 0

    for step in range(150):

        page.mouse.wheel(0, 650)
        page.wait_for_timeout(1200)

        position = page.evaluate(
            "() => window.scrollY"
        )

        height = page.evaluate(
            "() => document.documentElement.scrollHeight"
        )

        print(
            f"Scroll {step + 1}: "
            f"position={position}, height={height}, "
            f"categories={len(categories)}, "
            f"loaded={len(items_by_category)}"
        )

        if position == previous_position:
            stable_steps += 1
        else:
            stable_steps = 0

        previous_position = position

        # Allow several checks at the bottom
        if stable_steps >= 6:
            break

    page.wait_for_timeout(4000)

    # Build result
    result = {
        "categories": categories,
        "items_by_category": items_by_category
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

    # Save visible text for comparison
    with open(
        f"{OUTPUT_DIR}/menu.txt",
        "w",
        encoding="utf-8"
    ) as file:
        file.write(
            page.locator("body").inner_text()
        )

    print("\n--- RESULTS ---")
    print("Categories:", len(categories))

    total = 0

    for category in categories:
        category_id = str(category["id"])
        found = len(items_by_category.get(category_id, []))
        expected = category.get("itemsCount", "?")

        print(
            f'{category["name"]}: '
            f'{found}/{expected} items'
        )

        total += found

    print("Total captured items:", total)

    browser.close()
