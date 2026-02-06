"""Test Mongolian search queries on UFE repository."""
import os
import sys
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
print(f"✓ Authenticated (session: {client.session_id[:20]}...)\n")

# Try Mongolian search queries
test_queries = [
    "санхүү",  # finance
    "эдийн засаг",  # economics
    "банк",  # bank
    "мөнгөний бодлого",  # monetary policy
    "хөрөнгө оруулалт",  # investment
    "зах зээл",  # market
    "бизнес",  # business
]

for query in test_queries:
    try:
        print(f"Searching for: '{query}'")
        papers = client.search(query=query, max_results=3)
        print(f"  → Found {len(papers)} papers")
        if papers:
            for i, paper in enumerate(papers[:2], 1):
                print(f"     {i}. {paper.title[:80]}...")
                print(f"        Authors: {', '.join(paper.authors[:2])}")
        print()
    except Exception as e:
        print(f"  → Error: {e}\n")
