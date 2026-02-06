"""Browse UFE repository structure."""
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

# 1. Get all communities
print("=" * 70)
print("COMMUNITIES:")
print("=" * 70)
resp = session.get(f"{BASE_URL}/communities")
communities = resp.json()
print(f"Total communities: {len(communities)}\n")
for i, comm in enumerate(communities[:3], 1):
    print(f"{i}. {comm.get('name', 'N/A')}")
    print(f"   ID: {comm.get('id')}, Handle: {comm.get('handle', 'N/A')}")
    print()

# 2. Get all items (simpler approach)
print("=" * 70)
print("ALL ITEMS:")
print("=" * 70)
resp = session.get(f"{BASE_URL}/items", params={"limit": 5})
all_items = resp.json()

if isinstance(all_items, list):
    print(f"Total items retrieved: {len(all_items)}\n")

    if all_items:
        first_item = all_items[0]
        print("SAMPLE ITEM:")
        print(json.dumps(first_item, indent=2, ensure_ascii=False))
else:
    print("Unexpected response format")
    print(json.dumps(all_items, indent=2, ensure_ascii=False)[:500])
