
import json
from pathlib import Path

INPUT_FILE = Path("menu.json")
OUTPUT_FILE = Path("menu_nl.json")

ALLERGEN_TRANSLATIONS = {
    "eggs": "Ei",
    "mustard": "Mosterd",
    "milk": "Melk",
    "cereals": "Glutenbevattende granen",
    "soybeans": "Soja",
    "fish": "Vis",
    "crustaceans": "Schaaldieren",
    "molluscs": "Weekdieren",
    "celery": "Selderij",
    "nuts": "Noten",
    "walnuts": "Walnoten",
    "hazelnuts": "Hazelnoten",
    "pistachios": "Pistachenoten",
    "peanuts": "Pinda's",
    "sesame": "Sesamzaad",
    "lupin": "Lupine",
    "sulphites": "Sulfieten"
}


def translate_allergens(allergens):
    translated = []
    unknown = []

    for allergen in allergens or []:
        key = allergen.lower().strip()

        if key in ALLERGEN_TRANSLATIONS:
            value = ALLERGEN_TRANSLATIONS[key]
            if value not in translated:
                translated.append(value)
        else:
            unknown.append(allergen)

    return translated, unknown


def main():
    if not INPUT_FILE.exists():
        raise FileNotFoundError("menu.json niet gevonden")

    with INPUT_FILE.open("r", encoding="utf-8") as file:
        source = json.load(file)

    output = {
        "restaurant": "Restaurant Da Gabriële",
        "currency": "EUR",
        "language": "nl",
        "last_updated": source.get("last_updated"),
        "categories": []
    }

    unknown_allergens = []

    for category in source.get("categories", []):
        new_category = {
            "id": category.get("id"),
            "name": category.get("name", "").strip(),
            "items": []
        }

        for item in category.get("items", []):
            allergens, unknown = translate_allergens(
                item.get("allergens")
            )

            for allergen in unknown:
                unknown_allergens.append({
                    "product": item.get("name"),
                    "allergen": allergen
                })

            new_item = {
                "sku": item.get("sku"),
                "name": item.get("name"),
                "description": item.get("description", ""),
                "price": item.get("price"),
                "allergens": allergens,
                "unknown_allergens": unknown,
                "contains_alcohol": item.get("contains_alcohol"),
                "alcohol_percentage": item.get(
                    "alcohol_percentage"
                )
            }

            new_category["items"].append(new_item)

        output["categories"].append(new_category)

    OUTPUT_FILE.write_text(
        json.dumps(output, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    total = sum(
        len(category["items"])
        for category in output["categories"]
    )

    print("MENU CONVERSION COMPLETED")
    print(f"Categories: {len(output['categories'])}")
    print(f"Products: {total}")
    print(f"Unknown allergens: {len(unknown_allergens)}")
    print(f"Output: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
