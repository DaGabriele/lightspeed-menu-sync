
from playwright.sync_api import sync_playwright
import os
import time

MENU_URL = "https://mylightspeed.app/FZGOMZJW/C-ordering/menu/"

os.makedirs("output", exist_ok=True)

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)

    page = browser.new_page(
        viewport={"width": 1440, "height": 1000}
    )

    print("Opening Lightspeed menu...")

    page.goto(
        MENU_URL,
        wait_until="domcontentloaded",
        timeout=60000
    )

    page.wait_for_timeout(5000)

    # Scroll gradually to load lazy-loaded menu items
    stable_count = 0
    previous_height = 0

    for i in range(40):
        height = page.evaluate(
            "() => document.body.scrollHeight"
        )

        page.evaluate(
            "() => window.scrollTo(0, document.body.scrollHeight)"
        )

        page.wait_for_timeout(1200)

        new_height = page.evaluate(
            "() => document.body.scrollHeight"
        )

        print(f"Scroll {i+1}: page height {new_height}")

        if new_height == previous_height:
            stable_count += 1
        else:
            stable_count = 0

        previous_height = new_height

        if stable_count >= 4:
            break

    # Save the fully rendered page
    html = page.content()

    with open(
        "output/menu.html",
        "w",
        encoding="utf-8"
    ) as f:
        f.write(html)

    # Save visible text separately
    text = page.locator("body").inner_text()

    with open(
        "output/menu.txt",
        "w",
        encoding="utf-8"
    ) as f:
        f.write(text)

    page.screenshot(
        path="output/menu.png",
        full_page=True
    )

    print("Page inspection completed.")
    print("HTML length:", len(html))
    print("Visible text length:", len(text))

    browser.close()
