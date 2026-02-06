"""Get full item details with metadata from UFE repository."""
import os
import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from dotenv import load_dotenv
import requests

load_dotenv()

email = os.getenv("UFE_REPOSITORY_EMAIL")
password = os.getenv("UFE_REPOSITORY_PASSWORD")
BASE_URL = "https://repository.ufe.edu.mn/rest"

# Login
session = requests.Session()
resp = session.post(f"{BASE_URL}/login", data={"email": email, "password": password})
print(f"✓ Authenticated\n")

# Get an item UUID from the list
resp = session.get(f"{BASE_URL}/items", params={"limit": 1})
items = resp.json()

if items and len(items) > 0:
    item_uuid = items[0]['uuid']
    print(f"Fetching item: {item_uuid}")
    print(f"Name: {items[0]['name']}\n")

    # Get full item with metadata expanded
    resp = session.get(f"{BASE_URL}/items/{item_uuid}", params={"expand": "metadata"})
    full_item = resp.json()

    print("=" * 70)
    print("FULL ITEM WITH METADATA:")
    print("=" * 70)
    print(json.dumps(full_item, indent=2, ensure_ascii=False))
else:
    print("No items found")
