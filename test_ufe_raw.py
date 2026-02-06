"""Inspect raw UFE repository API responses."""
import os
import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from dotenv import load_dotenv
from src.research.ufe_repository import UFERepositoryClient

load_dotenv()

email = os.getenv("UFE_REPOSITORY_EMAIL")
password = os.getenv("UFE_REPOSITORY_PASSWORD")

if not email or not password:
    print("ERROR: UFE credentials not set")
    exit(1)

client = UFERepositoryClient(email=email, password=password)
client._login()
print(f"✓ Authenticated\n")

# Try a simple search
query = "бизнес"
print(f"Searching for: '{query}'\n")

items = client.search_by_metadata(query=query, metadata_field="dc.subject", max_results=1)

if items:
    print(f"Found {len(items)} items\n")
    print("=" * 70)
    print("RAW ITEM RESPONSE:")
    print("=" * 70)
    print(json.dumps(items[0], indent=2, ensure_ascii=False))
else:
    print("No items found")
