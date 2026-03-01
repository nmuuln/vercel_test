"""Debug script to check literature review UFE integration."""
from dotenv import load_dotenv
load_dotenv()

import logging
import sys

# Set up detailed logging
logging.basicConfig(
    level=logging.INFO,
    format='%(name)s - %(levelname)s - %(message)s',
    stream=sys.stdout
)

from src.research.literature_review import run_literature_review
from src.llm.writer_agent import init_openai_client
from src.config import cfg

print("=" * 70)
print("LITERATURE REVIEW DEBUG TEST")
print("=" * 70)

# Load config
config = cfg()
print(f"\n1. Configuration Check:")
print(f"   ✓ OpenAI API Key: {'***' + config['OPENAI_API_KEY'][-4:] if config.get('OPENAI_API_KEY') else 'NOT SET'}")
print(f"   ✓ UFE Email: {config.get('UFE_REPOSITORY_EMAIL') or 'NOT SET'}")
print(f"   ✓ UFE Password: {'***' if config.get('UFE_REPOSITORY_PASSWORD') else 'NOT SET'}")
print(f"   ✓ Semantic Scholar Key: {'SET' if config.get('SEMANTIC_SCHOLAR_API_KEY') else 'NOT SET'}")
print(f"   ✓ OpenAlex Email: {config.get('OPENALEX_EMAIL') or 'NOT SET'}")

# Initialize OpenAI
print(f"\n2. Initializing OpenAI client...")
client = init_openai_client(config["OPENAI_API_KEY"])
print(f"   ✓ OpenAI client initialized")

# Test with Mongolian topic
topic = input("\n3. Enter research topic (try Mongolian like 'банк' or 'санхүү'): ").strip()
if not topic:
    topic = "банк"  # Default
    print(f"   Using default topic: {topic}")

print(f"\n4. Running literature review for: '{topic}'")
print("   (This may take 30-60 seconds...)\n")
print("-" * 70)

try:
    review = run_literature_review(
        topic=topic,
        domain_guard="Focus on finance and economics research.",
        client=client,
        semantic_scholar_key=config.get("SEMANTIC_SCHOLAR_API_KEY"),
        openalex_email=config.get("OPENALEX_EMAIL"),
        ufe_email=config.get("UFE_REPOSITORY_EMAIL"),
        ufe_password=config.get("UFE_REPOSITORY_PASSWORD"),
        max_papers_per_source=5,
        language="mn",
    )

    print("-" * 70)
    print(f"\n5. RESULTS:")
    print(f"   Total papers found: {len(review.papers)}")
    print(f"   English query used: {review.search_query}")

    # Count by source
    by_source = {}
    for paper in review.papers:
        source = paper.get("source", "unknown")
        if source not in by_source:
            by_source[source] = []
        by_source[source].append(paper)

    print(f"\n   Papers by source:")
    for source, papers_list in by_source.items():
        print(f"      - {source}: {len(papers_list)} papers")

    # Show UFE papers if any
    if "ufe_repository" in by_source:
        print(f"\n   ✅ SUCCESS: UFE contributed {len(by_source['ufe_repository'])} papers!")
        print(f"\n   UFE Papers:")
        for i, paper in enumerate(by_source["ufe_repository"], 1):
            print(f"      {i}. {paper.get('title', 'Untitled')[:60]}...")
    else:
        print(f"\n   ⚠️  WARNING: No papers from UFE Repository")
        print(f"   Check the logs above for error messages")

except Exception as e:
    print(f"\n❌ ERROR: {e}")
    import traceback
    traceback.print_exc()

print("\n" + "=" * 70)
