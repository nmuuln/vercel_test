"""Direct test of AcademicSearch with UFE."""
from dotenv import load_dotenv
load_dotenv()

import logging
logging.basicConfig(level=logging.INFO)

from src.research.scholar_search import AcademicSearch
from src.config import cfg

config = cfg()

print("Initializing AcademicSearch...")
search = AcademicSearch(
    ufe_email=config.get("UFE_REPOSITORY_EMAIL"),
    ufe_password=config.get("UFE_REPOSITORY_PASSWORD"),
    semantic_scholar_key=config.get("SEMANTIC_SCHOLAR_API_KEY"),
    openalex_email=config.get("OPENALEX_EMAIL"),
)

print(f"UFE client initialized: {search.ufe is not None}\n")

# Search with English query (what literature review translates to)
query = "banking"
print(f"Searching for: '{query}'")
print("=" * 70)

papers = search.search(query=query, max_per_source=2)

print(f"\nTotal papers found: {len(papers)}\n")

# Group by source
by_source = {}
for paper in papers:
    source = paper.source
    if source not in by_source:
        by_source[source] = []
    by_source[source].append(paper)

print("Papers by source:")
for source, papers_list in by_source.items():
    print(f"\n{source}: {len(papers_list)} papers")
    for i, paper in enumerate(papers_list, 1):
        print(f"  {i}. {paper.title[:60]}...")

if "ufe_repository" in by_source:
    print("\n✅ UFE Repository IS being searched")
else:
    print("\n⚠️ UFE Repository NOT in results")
