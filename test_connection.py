import requests

url = "https://mylightspeed.app/api/oa/pos/v1/menu/categories"

headers = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "application/json",
    "Referer": "https://mylightspeed.app/FZGOMZJW/C-ordering/menu",
}

response = requests.get(url, headers=headers, timeout=30)

print("Status:", response.status_code)
print("Response:", response.text[:3000])
