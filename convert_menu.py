
import json
import os
from datetime import datetime, timezone

INPUT_FILE = "menu_raw.json"
OUTPUT_FILE = "menu.json"

def convert_menu():
    if not os.path.exists(INPUT_FILE):
        raise FileNotFoundError(
            f"Bronbestand {INPUT_FILE} niet gevonden."
        )

    with open(INPUT_FILE, "r", encoding="utf-8") as file:
        raw_menu = json.load(file)

    converted_menu = {
        "restaurant": raw_menu.get(
            "restaurant", "Restaurant Da Gabriële"
        ),
        "currency": raw_menu.get("currency", "EUR"),
        "language": "nl",
        "last_updated": datetime.now(timezone.utc).isoformat(),
        "categories": []
    }

    for category in raw_menu.get("categories", []):
        converted_category = {
            "id": category.get("id"),
            "name": category.get("name", ""),
            "items": []
        }

        for item in category.get("items", []):
            converted_item = {
                "sku": item.get("sku"),
                "name": item.get("name", ""),
                "description": item.get("description", ""),
                "price": item.get("price"),
                "allergens": item.get("allergens", []),
                "unknown_allergens": item.get(
                    "unknown_allergens", []
                ),
                "contains_alcohol": item.get(
                    "contains_alcohol"
                ),
                "alcohol_percentage": item.get(
                    "alcohol_percentage"
                )
            }

            converted_category["items"].append(
                converted_item
            )

        converted_menu["categories"].append(
            converted_category
        )

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        json.dump(
            converted_menu,
            file,
            ensure_ascii=False,
            indent=2
        )

    print(
        f"Menukaart succesvol opgeslagen als {OUTPUT_FILE}"
    )


if __name__ == "__main__":
    convert_menu()
