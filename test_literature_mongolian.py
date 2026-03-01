"""Test literature review with Mongolian topic."""
from dotenv import load_dotenv
load_dotenv()

import logging
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')

from src.research.literature_review import run_literature_review
from src.llm.writer_agent import init_openai_client
from src.config import cfg

# Initialize
config = cfg()
client = init_openai_client(config["OPENAI_API_KEY"])
domain_guard = "Focus on finance and economics research."

# Test with Mongolian topic
topic = "санхүү"  # finance in Mongolian
print(f"Testing literature review with Mongolian topic: '{topic}'")
print("=" * 70)

review = run_literature_review(
    topic=topic,
    domain_guard=domain_guard,
    client=client,
    semantic_scholar_key=config.get("SEMANTIC_SCHOLAR_API_KEY"),
    openalex_email=config.get("OPENALEX_EMAIL"),
    ufe_email=config.get("UFE_REPOSITORY_EMAIL"),
    ufe_password=config.get("UFE_REPOSITORY_PASSWORD"),
    max_papers_per_source=3,
    language="mn",
)

print(f"\nTotal papers found: {len(review.papers)}")
print(f"English search query used for global DBs: {review.search_query}\n")

# Group by source
by_source = {}
for paper in review.papers:
    source = paper.get("source", "unknown")
    if source not in by_source:
        by_source[source] = []
    by_source[source].append(paper)

print("Papers by source:")
print("-" * 70)
for source, papers_list in by_source.items():
    print(f"\n{source.upper()}: {len(papers_list)} papers")
    for i, paper in enumerate(papers_list, 1):
        title = paper.get("title", "Untitled")
        authors = paper.get("authors", [])
        author_str = ", ".join(authors[:2]) if authors else "Unknown"
        print(f"  {i}. {title[:60]}...")
        print(f"     Authors: {author_str}")

# Check UFE contribution
if "ufe_repository" in by_source:
    ufe_count = len(by_source["ufe_repository"])
    total_count = len(review.papers)
    percentage = (ufe_count / total_count * 100) if total_count > 0 else 0
    print("\n" + "=" * 70)
    print(f"✅ UFE Repository contributed {ufe_count} papers ({percentage:.1f}% of total)")
    print("=" * 70)
else:
    print("\n" + "=" * 70)
    print("⚠️  No papers from UFE Repository")
    print("=" * 70)
