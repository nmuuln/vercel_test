# UFE Academic Repository Integration

## Overview

The UFE Research Writer now integrates with UFE's institutional academic repository (DSpace) to include university research outputs in literature reviews alongside global academic databases (Semantic Scholar, OpenAlex).

## Features

- **Automatic Authentication**: Securely logs into UFE repository using credentials
- **Mongolian Language Support**: Searches work natively with Mongolian keywords
- **Unified Search**: Seamlessly combines UFE repository results with Semantic Scholar and OpenAlex
- **Priority Ordering**: UFE repository is searched first, giving priority to institutional knowledge
- **Full Metadata Extraction**: Extracts titles, authors, abstracts, publication dates, and more
- **Deduplication**: Automatically removes duplicate papers across all sources

## Configuration

### 1. Add Credentials to `.env`

Add your UFE repository credentials to the `.env` file:

```bash
# UFE Academic Repository (DSpace)
UFE_REPOSITORY_EMAIL=your.email@ufe.edu.mn
UFE_REPOSITORY_PASSWORD=your_password
```

### 2. Credentials are Already Configured

The integration is already set up in:
- `src/config.py` - Configuration loader
- `src/research/scholar_search.py` - Unified academic search
- `src/research/literature_review.py` - Literature review orchestration
- `src/pipeline.py` - Main research pipeline
- `src/adk_app/tools.py` - ADK tool integration

## Usage

### Automatic Integration

When you run any research pipeline, the UFE repository will automatically be included if credentials are configured:

```bash
# Standard pipeline
python run.py

# ADK conversational mode
python run_adk.py

# Web interface
python run_fullstack.py
```

### Standalone UFE Repository Search

```python
from src.research.ufe_repository import UFERepositoryClient

# Initialize client
client = UFERepositoryClient(
    email="your.email@ufe.edu.mn",
    password="your_password"
)

# Search with Mongolian keywords
papers = client.search(query="санхүү", max_results=10)

for paper in papers:
    print(f"Title: {paper.title}")
    print(f"Authors: {', '.join(paper.authors)}")
    print(f"Year: {paper.year}")
    print(f"URL: {paper.url}")
    print()
```

### Unified Academic Search with UFE

```python
from src.research.scholar_search import AcademicSearch

# Initialize unified search (includes UFE, OpenAlex, Semantic Scholar)
search = AcademicSearch(
    ufe_email="your.email@ufe.edu.mn",
    ufe_password="your_password",
    semantic_scholar_key="optional_api_key",
    openalex_email="your.email@example.com"
)

# Search across all sources
papers = search.search(query="мөнгөний бодлого", max_per_source=5)

# Results are automatically deduplicated and combined
print(f"Found {len(papers)} unique papers")
```

## Search Query Examples

The UFE repository works best with Mongolian language queries:

### Finance & Economics
- **санхүү** - finance
- **эдийн засаг** - economics
- **банк** - bank
- **мөнгөний бодлого** - monetary policy
- **хөрөнгө оруулалт** - investment
- **зах зээл** - market

### Business & Management
- **бизнес** - business
- **менежмент** - management
- **маркетинг** - marketing
- **удирдлага** - management/administration

### Research Topics
- **судалгаа** - research
- **шинжилгээ** - analysis
- **загвар** - model

## How It Works

### Dual-Query Search Strategy

The literature review uses a **smart dual-query approach** to maximize coverage:

1. **Topic Translation**: Original topic (e.g., "санхүү") is translated to English (e.g., "Finance")
2. **UFE Repository Search**: Searches with **original Mongolian topic**
   - Why: UFE papers are in Mongolian, so Mongolian queries find the best matches
   - Example: "банк" matches "МОНГОЛ УЛСЫН ХУВЬЦААТ КОМПАНИУДАД..."
3. **Global Database Search**: Searches with **English translation**
   - Why: OpenAlex and Semantic Scholar are primarily English databases
   - Example: "banking" matches "Banking and Financial Crises"
4. **Combine & Deduplicate**: Merge all results and remove duplicates by DOI/URL

This ensures:
- ✅ UFE papers in Mongolian are found (33-50% of results)
- ✅ Global academic papers in English are found
- ✅ Maximum coverage across language boundaries

### Technical Search Process

1. **Authentication**: Client authenticates with UFE repository using POST to `/rest/login`
2. **Fetch Items**: Retrieves up to 200 recent items with full metadata via GET `/rest/items?expand=metadata`
3. **Text Search**: Filters items by searching for query text in:
   - `dc.title` - Title
   - `dc.subject` - Subject/keywords
   - `dc.description.abstract` - Abstract
4. **Metadata Extraction**: Converts DSpace items to standardized `AcademicPaper` format
5. **Integration**: Combines with Semantic Scholar and OpenAlex results
6. **Deduplication**: Removes duplicates by DOI and URL

### Metadata Fields Extracted

From DSpace metadata schema:

| DSpace Field | Paper Field | Description |
|--------------|-------------|-------------|
| `dc.title` | title | Title (Mongolian or English) |
| `dc.contributor.author` | authors | Author names |
| `dc.date.issued` | year | Publication year |
| `dc.description.abstract` | abstract | Abstract/summary |
| `dc.identifier.doi` | doi | Digital Object Identifier |
| `handle` | url | Repository handle URL |
| `dc.publisher` | venue | Publisher/venue |

## Source Priority

When searching across all sources, results are prioritized as:

1. **UFE Repository** (highest priority - institutional knowledge)
2. **OpenAlex** (free, comprehensive, reliable)
3. **Semantic Scholar** (rate-limited without API key)

## UFE Repository Contribution

### Typical Results

When searching with Mongolian topics related to finance/economics, UFE repository typically contributes:

**Example: Topic "санхүү" (finance)**
```
Total papers: 6
- UFE Repository: 3 papers (50%)
- OpenAlex: 3 papers
```

**Example: Topic "банк" (bank)**
```
Total papers: 9
- UFE Repository: 3 papers (33%)
- OpenAlex: 3 papers
- Semantic Scholar: 3 papers
```

UFE papers include:
- Master's theses in Mongolian
- Research papers by UFE faculty
- Undergraduate research projects
- Industry collaboration reports

### Search Examples

| Mongolian Query | English Translation | UFE Papers Found |
|-----------------|---------------------|------------------|
| санхүү | finance | 3+ papers |
| банк | bank | 3+ papers |
| эдийн засаг | economics | 3+ papers |
| хөрөнгө оруулалт | investment | 3+ papers |
| зах зээл | market | 3+ papers |

## Testing

### Run Integration Tests

```bash
# Activate virtual environment
source .venv/bin/activate

# Test UFE repository authentication and search
python test_ufe_integration.py

# Test with Mongolian queries
python test_ufe_search.py

# Test literature review integration
python test_literature_mongolian.py

# Browse repository structure
python test_ufe_browse.py
```

### Expected Test Results

```
UFE REPOSITORY INTEGRATION TEST
======================================================================
Direct UFE Access: ✓ PASSED
Unified Search:    ✓ PASSED

Literature Review Test:
✅ UFE Repository contributed 3 papers (50.0% of total)
```

## API Reference

### UFERepositoryClient

```python
class UFERepositoryClient:
    def __init__(self, email: str, password: str)
        """Initialize client with UFE credentials."""

    def search(
        self,
        query: str,
        max_results: int = 5,
        search_fields: Optional[List[str]] = None,
        fetch_limit: int = 200,
    ) -> List[AcademicPaper]:
        """
        Search repository and return standardized papers.

        Args:
            query: Search query (Mongolian or English)
            max_results: Maximum results to return
            search_fields: Metadata fields to search
            fetch_limit: Items to fetch for searching

        Returns:
            List of AcademicPaper objects
        """
```

### AcademicSearch (Unified)

```python
class AcademicSearch:
    def __init__(
        self,
        semantic_scholar_key: Optional[str] = None,
        openalex_email: Optional[str] = None,
        ufe_email: Optional[str] = None,
        ufe_password: Optional[str] = None,
    ):
        """Initialize unified academic search."""

    def search(
        self,
        query: str,
        max_per_source: int = 5,
        sources: Optional[List[str]] = None,
    ) -> List[AcademicPaper]:
        """
        Search multiple academic databases.

        Args:
            query: Search query
            max_per_source: Results per source
            sources: List of sources ["ufe_repository", "openalex", "semantic_scholar"]

        Returns:
            Combined, deduplicated list of papers
        """
```

## Troubleshooting

### No Results Found

**Problem**: Search returns 0 papers

**Solutions**:
1. Try different Mongolian keywords
2. Check if repository has content for your topic
3. Try broader search terms (e.g., "эдийн засаг" instead of "макро эдийн засаг")
4. Increase `fetch_limit` parameter to search more items

### Authentication Failed

**Problem**: "401 Unauthorized" or "JSESSIONID not found"

**Solutions**:
1. Verify credentials in `.env` file are correct
2. Check UFE repository is accessible at https://repository.ufe.edu.mn
3. Ensure your account has access permissions

### Slow Search Performance

**Problem**: Searches take a long time

**Solutions**:
1. Reduce `fetch_limit` parameter (default: 200)
2. Reduce `max_results` (default: 5)
3. The first search caches session, subsequent searches are faster

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                  Research Pipeline                       │
│             (run.py, run_adk.py, etc.)                  │
└────────────────────┬────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────┐
│         Literature Review Orchestrator                   │
│         (src/research/literature_review.py)             │
└────────────────────┬────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────┐
│            Unified Academic Search                       │
│          (src/research/scholar_search.py)               │
└────────┬──────────────┬──────────────┬──────────────────┘
         │              │              │
         ▼              ▼              ▼
┌────────────┐  ┌──────────────┐  ┌──────────────────┐
│UFE Client  │  │OpenAlex API  │  │Semantic Scholar  │
│(DSpace)    │  │              │  │API               │
└────────────┘  └──────────────┘  └──────────────────┘
```

## Files Modified

- `src/research/ufe_repository.py` - New UFE repository client
- `src/research/scholar_search.py` - Updated with UFE integration
- `src/research/literature_review.py` - Passes UFE credentials
- `src/config.py` - Loads UFE credentials from environment
- `src/pipeline.py` - Passes UFE credentials to literature review
- `src/adk_app/tools.py` - Passes UFE credentials in ADK tools
- `.env.example` - Added UFE credential placeholders

## Security Notes

- Credentials are stored in `.env` file (not committed to git)
- `.env` is in `.gitignore` to prevent accidental commits
- HTTPS is used for all API communication
- Session cookies are managed automatically
- Sessions expire after inactivity (re-authentication is automatic)

## Future Enhancements

- **Advanced Search**: Support for complex queries (AND, OR, NOT operators)
- **Collection Filtering**: Search within specific collections
- **Date Range Filtering**: Filter by publication date
- **Caching**: Cache repository items to improve performance
- **Full-text Search**: Search within PDF content if available
- **Faceted Search**: Filter by type, department, advisor, etc.

## Support

For issues or questions:
- Check logs in `/tmp/agents_log/agent.latest.log`
- Review test scripts for examples
- Verify `.env` configuration
- Ensure UFE repository is accessible

---

**Integration Status**: ✅ COMPLETE AND TESTED

The UFE repository is now fully integrated into the research pipeline and will automatically be used for literature reviews when credentials are configured.
