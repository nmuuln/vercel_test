"""Test that literature review includes UFE repository."""
import os
import sys
from pathlib import Path

# Load environment FIRST before any src imports
from dotenv import load_dotenv
load_dotenv()

# Now import after env is loaded
sys.path.insert(0, str(Path(__file__).parent))

from src.research.literature_review import run_literature_review
from src.llm.writer_agent import init_gemini_client
from src.config import cfg

# Initialize
config = cfg()
gemini = init_gemini_client(config["GOOGLE_API_KEY"])
domain_guard = "Focus on finance and economics research."

# Run literature review
print("Running literature review for: 'банк' (bank)")
print("=" * 70)

review = run_literature_review(
    topic="банк",  # Mongolian keyword
    domain_guard=domain_guard,
    gemini=gemini,
    semantic_scholar_key=config.get("SEMANTIC_SCHOLAR_API_KEY"),
    openalex_email=config.get("OPENALEX_EMAIL"),
    ufe_email=config.get("UFE_REPOSITORY_EMAIL"),
    ufe_password=config.get("UFE_REPOSITORY_PASSWORD"),
    max_papers_per_source=3,
    language="mn",
)

print(f"\nTotal papers found: {len(review.papers)}")
print(f"Search query used: {review.search_query}\n")

# Group by source
by_source = {}
for paper in review.papers:
    source = paper.get("source", "unknown")
    if source not in by_source:
        by_source[source] = []
    by_source[source].append(paper)

print("Papers by source:")
print("-" * 70)
for source, papers in by_source.items():
    print(f"\n{source.upper()}: {len(papers)} papers")
    for i, paper in enumerate(papers, 1):
        title = paper.get("title", "Untitled")
        print(f"  {i}. {title[:70]}...")

# Check if UFE was searched
if "ufe_repository" in by_source:
    print("\n" + "=" * 70)
    print("✅ SUCCESS: UFE Repository is being searched!")
    print("=" * 70)
else:
    print("\n" + "=" * 70)
    print("⚠️  WARNING: No papers from UFE Repository found")
    print("   This might mean:")
    print("   - UFE credentials are incorrect")
    print("   - No papers match the search query")
    print("   - UFE client initialization failed")
    print("=" * 70)
