import json
import os
from datetime import datetime, timezone

import requests

BASE_URL = "https://mylightspeed.app/api/oa/pos/v1/menu"
HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "application/json",
}

def get_json(url):
    response = requests.get(url, headers=HEADERS, timeout=30)
    response.raise_for_status()
    return response.json()

def main():
    categories = get_json(f"{BASE_URL}/categories")

    menu = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "categories": []
    }

    for category in categories:
        category_id = category["id"]

        url = f"{BASE_URL}/categories/{category_id}/items?page=0"
        items = get_json(url)

        menu["categories"].append({
            "id": category_id,
            "name": category["name"].strip(),
            "items": items
        })

        print(f'{category["name"]}: {len(items)} items')

    os.makedirs("data", exist_ok=True)

    with open("data/menu.json", "w", encoding="utf-8") as file:
        json.dump(menu, file, ensure_ascii=False, indent=2)

    print("Menu successfully saved.")

if __name__ == "__main__":
    main()
