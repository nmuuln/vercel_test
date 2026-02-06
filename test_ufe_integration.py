"""Test script for UFE repository integration."""
import os
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from dotenv import load_dotenv
from src.research.ufe_repository import UFERepositoryClient
from src.research.scholar_search import AcademicSearch

# Load environment variables
load_dotenv()


def test_ufe_direct():
    """Test UFE repository client directly."""
    print("\n=== Testing UFE Repository Direct Access ===\n")

    email = os.getenv("UFE_REPOSITORY_EMAIL")
    password = os.getenv("UFE_REPOSITORY_PASSWORD")

    if not email or not password:
        print("ERROR: UFE_REPOSITORY_EMAIL and UFE_REPOSITORY_PASSWORD must be set in .env")
        return False

    try:
        # Initialize client
        client = UFERepositoryClient(email=email, password=password)
        print(f"✓ UFE client initialized")

        # Test authentication
        client._login()
        print(f"✓ Authentication successful (session: {client.session_id[:20]}...)")

        # Test search
        query = "finance"
        print(f"\nSearching for: '{query}'")
        papers = client.search(query=query, max_results=3)

        print(f"\n✓ Found {len(papers)} papers:\n")
        for i, paper in enumerate(papers, 1):
            print(f"{i}. {paper.title}")
            print(f"   Authors: {', '.join(paper.authors[:3])}")
            print(f"   Year: {paper.year}")
            print(f"   Source: {paper.source}")
            print(f"   URL: {paper.url}")
            if paper.abstract:
                print(f"   Abstract: {paper.abstract[:150]}...")
            print()

        return True

    except Exception as e:
        print(f"✗ Error: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_unified_search():
    """Test UFE integration with unified AcademicSearch."""
    print("\n=== Testing Unified Academic Search ===\n")

    email = os.getenv("UFE_REPOSITORY_EMAIL")
    password = os.getenv("UFE_REPOSITORY_PASSWORD")

    if not email or not password:
        print("WARNING: UFE credentials not set, testing with other sources only")

    try:
        # Initialize unified search
        search = AcademicSearch(
            semantic_scholar_key=os.getenv("SEMANTIC_SCHOLAR_API_KEY"),
            openalex_email=os.getenv("OPENALEX_EMAIL"),
            ufe_email=email,
            ufe_password=password,
        )

        query = "monetary policy"
        print(f"Searching for: '{query}' across all sources")
        papers = search.search(query=query, max_per_source=2)

        print(f"\n✓ Found {len(papers)} total papers:\n")

        # Group by source
        by_source = {}
        for paper in papers:
            source = paper.source
            if source not in by_source:
                by_source[source] = []
            by_source[source].append(paper)

        for source, source_papers in by_source.items():
            print(f"\n{source.upper()} ({len(source_papers)} papers):")
            for paper in source_papers:
                print(f"  - {paper.title}")
                print(f"    {', '.join(paper.authors[:2])} ({paper.year})")

        return True

    except Exception as e:
        print(f"✗ Error: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    print("=" * 70)
    print("UFE REPOSITORY INTEGRATION TEST")
    print("=" * 70)

    # Run tests
    test1 = test_ufe_direct()
    test2 = test_unified_search()

    print("\n" + "=" * 70)
    print("TEST SUMMARY")
    print("=" * 70)
    print(f"Direct UFE Access: {'✓ PASSED' if test1 else '✗ FAILED'}")
    print(f"Unified Search:    {'✓ PASSED' if test2 else '✗ FAILED'}")
    print("=" * 70 + "\n")
