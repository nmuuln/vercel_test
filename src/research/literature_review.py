"""Literature review orchestration with academic database search and OpenAI synthesis."""
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
import json
import logging

from openai import OpenAI

from .scholar_search import AcademicSearch, AcademicPaper
from src.utils.retry import retry_openai_call
from src.config import OPENAI_MODEL, OPENAI_PRO_MODEL

logger = logging.getLogger(__name__)


@dataclass
class LiteratureReview:
    """Complete literature review output."""
    papers: List[Dict[str, Any]]  # List of paper dicts
    summary: str                   # Synthesized markdown summary
    themes: List[str]              # Key themes identified
    gaps: List[str]                # Research gaps identified
    approved: bool = False         # User approval status
    search_query: str = ""         # English query used for search

    def to_dict(self) -> Dict[str, Any]:
        return {
            "papers": self.papers,
            "summary": self.summary,
            "themes": self.themes,
            "gaps": self.gaps,
            "approved": self.approved,
            "search_query": self.search_query,
        }


TOPIC_TRANSLATION_PROMPT = """Translate the following research topic to English for academic database search.

Topic: {TOPIC}

Requirements:
- Output ONLY the English translation, nothing else
- Use standard academic/finance terminology
- Keep it concise (suitable for database search query)
- If already in English, return as-is with minor improvements for search

English search query:"""


TOPIC_TO_MONGOLIAN_PROMPT = """Translate the following research topic to Mongolian for searching a Mongolian academic repository.

Topic: {TOPIC}

CRITICAL TERMINOLOGY REQUIREMENTS:
{TERMINOLOGY}

Translation rules:
- Output ONLY the Mongolian translation with relevant keywords separated by spaces
- Use EXACT terminology from the list above - do NOT create alternative translations
- Generate multiple relevant Mongolian keywords for better search coverage
- If already in Mongolian, verify terminology correctness and add related keywords
- Maintain proper Cyrillic script throughout

Mongolian search query:"""


LITERATURE_SYNTHESIS_PROMPT = """{DOMAIN_GUARD}

You are an academic literature review specialist for finance research.

Given the following academic papers on the topic "{TOPIC}", synthesize a comprehensive literature review.

IMPORTANT: Write ALL output in {LANGUAGE_NAME} ({LANGUAGE_CODE}).

CRITICAL TERMINOLOGY REQUIREMENTS (for {LANGUAGE_NAME} output):
{TERMINOLOGY}

PAPERS (JSON):
{PAPERS_JSON}

Your output must be valid JSON with these keys:
1. "summary": A markdown-formatted literature review (500-800 words) in {LANGUAGE_NAME} that:
   - Organizes papers by theme/methodology
   - Highlights consensus findings
   - Notes contradictions or debates
   - Uses inline citations like (Author et al., Year)
   - Uses EXACT terminology from the list above

2. "themes": A list of 3-5 key themes across the papers (in {LANGUAGE_NAME})

3. "gaps": A list of 2-4 identified research gaps or under-explored areas (in {LANGUAGE_NAME})

Format your response as JSON only, no markdown fences.
"""

# Language mappings for display
LANGUAGE_LABELS = {
    "mn": {
        "name": "Mongolian",
        "literature_review": "Уран зохиолын тойм",
        "search_query": "Хайлтын түлхүүр үг",
        "papers_found": "Олдсон эрдэм шинжилгээний өгүүлэл",
        "papers": "өгүүлэл",
        "authors": "Зохиогчид",
        "year": "Он",
        "citations": "Эшлэл",
        "source": "Эх сурвалж",
        "venue": "Хэвлэл",
        "abstract": "Хураангуй",
        "synthesis": "Нэгтгэл",
        "key_themes": "Гол сэдвүүд",
        "research_gaps": "Судалгааны цоорхой",
    },
    "en": {
        "name": "English",
        "literature_review": "Literature Review",
        "search_query": "Search query",
        "papers_found": "Academic Papers Found",
        "papers": "papers",
        "authors": "Authors",
        "year": "Year",
        "citations": "Citations",
        "source": "Source",
        "venue": "Venue",
        "abstract": "Abstract",
        "synthesis": "Synthesis",
        "key_themes": "Key Themes",
        "research_gaps": "Research Gaps",
    },
}


def _coerce_json(text: str) -> Dict:
    """Attempt to deserialize model output that may include fences or prose."""
    if not text:
        return {}

    candidate = text.strip()
    if candidate.startswith("```"):
        lines = candidate.splitlines()
        lines = [ln for ln in lines if not ln.strip().startswith("```")]
        candidate = "\n".join(lines).strip()

    # Keep substring between first '{' and last '}'
    start = candidate.find("{")
    end = candidate.rfind("}")
    if start != -1 and end != -1 and end > start:
        candidate = candidate[start : end + 1]

    try:
        return json.loads(candidate)
    except Exception:
        return {}


@retry_openai_call
def translate_topic_for_search(
    client: OpenAI,
    topic: str,
    model: str = OPENAI_MODEL,
) -> str:
    """
    Translate topic to English for academic database search.

    Args:
        client: OpenAI client
        topic: Original topic (may be in Mongolian or other language)
        model: OpenAI model to use

    Returns:
        English search query
    """
    prompt = TOPIC_TRANSLATION_PROMPT.format(TOPIC=topic)

    resp = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.3,
    )

    translated = (resp.choices[0].message.content or topic).strip()
    # Clean up any quotes or extra formatting
    translated = translated.strip('"\'')

    logger.info(f"Translated topic for search: '{topic}' -> '{translated}'")
    return translated


@retry_openai_call
def translate_topic_to_mongolian(
    client: OpenAI,
    topic: str,
    model: str = OPENAI_MODEL,
) -> str:
    """
    Translate topic to Mongolian for UFE repository search.

    Args:
        client: OpenAI client
        topic: Original topic (may be in English or other language)
        model: OpenAI model to use

    Returns:
        Mongolian search query with relevant keywords
    """
    # Load terminology
    from pathlib import Path
    terminology_path = Path(__file__).parent.parent / "prompts" / "terminology.txt"
    terminology = terminology_path.read_text(encoding="utf-8") if terminology_path.exists() else ""

    prompt = TOPIC_TO_MONGOLIAN_PROMPT.format(TOPIC=topic, TERMINOLOGY=terminology)

    resp = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.3,
    )

    translated = (resp.choices[0].message.content or topic).strip()
    # Clean up any quotes or extra formatting
    translated = translated.strip('"\'')

    logger.info(f"Translated topic to Mongolian: '{topic}' -> '{translated}'")
    return translated


@retry_openai_call
def synthesize_literature(
    client: OpenAI,
    domain_guard: str,
    topic: str,
    papers: List[AcademicPaper],
    model: str = OPENAI_PRO_MODEL,
    language: str = "mn",
) -> Dict[str, Any]:
    """
    Use OpenAI to synthesize papers into a literature review.

    Returns:
        Dict with keys: summary, themes, gaps
    """
    # Get language name
    lang_info = LANGUAGE_LABELS.get(language, LANGUAGE_LABELS["en"])
    language_name = lang_info["name"]

    # Load terminology
    from pathlib import Path
    terminology_path = Path(__file__).parent.parent / "prompts" / "terminology.txt"
    terminology = terminology_path.read_text(encoding="utf-8") if terminology_path.exists() else ""

    # Convert papers to JSON
    papers_data = [p.to_dict() for p in papers]
    papers_json = json.dumps(papers_data, indent=2, ensure_ascii=False)

    # Truncate if too long
    if len(papers_json) > 15000:
        papers_json = papers_json[:15000] + "\n... [truncated]"

    prompt = LITERATURE_SYNTHESIS_PROMPT.format(
        DOMAIN_GUARD=domain_guard,
        TOPIC=topic,
        PAPERS_JSON=papers_json,
        LANGUAGE_NAME=language_name,
        LANGUAGE_CODE=language,
        TERMINOLOGY=terminology,
    )

    logger.info(f"Synthesizing literature review for {len(papers)} papers")

    resp = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.5,
    )

    # Parse JSON response
    data = _coerce_json(resp.choices[0].message.content or "{}")

    # Ensure required keys exist
    if not data.get("summary"):
        data["summary"] = resp.choices[0].message.content or "Unable to synthesize literature review."
    if not data.get("themes"):
        data["themes"] = []
    if not data.get("gaps"):
        data["gaps"] = []

    return data


def run_literature_review(
    topic: str,
    domain_guard: str,
    client: OpenAI,
    semantic_scholar_key: Optional[str] = None,
    openalex_email: Optional[str] = None,
    ufe_email: Optional[str] = None,
    ufe_password: Optional[str] = None,
    max_papers_per_source: int = 5,
    model: str = OPENAI_MODEL,
    language: str = "mn",
) -> LiteratureReview:
    """
    Execute the complete literature review phase.

    Args:
        topic: Research topic
        domain_guard: Domain restriction prompt
        client: OpenAI client
        semantic_scholar_key: Optional API key for higher rate limits
        openalex_email: Optional email for polite pool
        ufe_email: UFE repository login email
        ufe_password: UFE repository login password
        max_papers_per_source: Papers per academic source (default 5)
        model: OpenAI model to use
        language: Output language code (default "mn" for Mongolian)

    Returns:
        LiteratureReview object (not yet approved)
    """
    # 1. Translate topic to English for global academic search
    search_query = translate_topic_for_search(
        client=client,
        topic=topic,
        model=model,
    )

    # 2. Search academic databases
    search = AcademicSearch(
        semantic_scholar_key=semantic_scholar_key,
        openalex_email=openalex_email,
        ufe_email=ufe_email,
        ufe_password=ufe_password,
    )

    # Search UFE with Mongolian query, others with English query
    all_papers = []

    # UFE Repository: Translate to Mongolian for better search results
    if search.ufe:
        try:
            # Translate topic to Mongolian for UFE search
            mongolian_query = translate_topic_to_mongolian(
                client=client,
                topic=topic,
                model=model,
            )
            logger.info(f"🔍 Searching UFE repository with Mongolian query: '{mongolian_query}'")
            ufe_papers = search.ufe.search(
                query=mongolian_query,
                max_results=max_papers_per_source,
            )
            all_papers.extend(ufe_papers)
            logger.info(f"✅ UFE returned {len(ufe_papers)} papers")
            for i, paper in enumerate(ufe_papers, 1):
                logger.info(f"   {i}. {paper.title[:60]}...")
        except Exception as e:
            logger.error(f"❌ UFE search failed: {e}", exc_info=True)
    else:
        logger.warning("⚠️  UFE client is not initialized - no UFE credentials?")
        logger.warning(f"   ufe_email={ufe_email}, ufe_password={'***' if ufe_password else 'None'}")

    # Other databases: Use English-translated query
    logger.info(f"Searching global databases with English query: {search_query}")
    global_papers = search.search(
        query=search_query,
        max_per_source=max_papers_per_source,
        sources=["openalex", "semantic_scholar"],  # Exclude UFE (already searched)
    )
    all_papers.extend(global_papers)

    # Deduplicate by DOI and URL
    seen_dois = set()
    seen_urls = set()
    papers = []
    for paper in all_papers:
        # Check DOI first
        doi = paper.doi if hasattr(paper, 'doi') else paper.get('doi')
        if doi:
            if doi not in seen_dois:
                seen_dois.add(doi)
                papers.append(paper)
                continue

        # Check URL
        url = paper.url if hasattr(paper, 'url') else paper.get('url')
        if url:
            if url not in seen_urls:
                seen_urls.add(url)
                papers.append(paper)
                continue

        # Keep papers without DOI or URL
        papers.append(paper)

    if not papers:
        logger.warning(f"No academic papers found for search query: {search_query}")
        return LiteratureReview(
            papers=[],
            summary=f"No academic papers were found for this topic (searched: '{search_query}'). The research will proceed with web sources only.",
            themes=[],
            gaps=["Unable to identify gaps - no academic papers found"],
            approved=False,
            search_query=search_query,
        )

    # Log papers by source
    by_source = {}
    for paper in papers:
        source = paper.source if hasattr(paper, 'source') else paper.get('source', 'unknown')
        by_source[source] = by_source.get(source, 0) + 1

    logger.info(f"📊 Final paper count by source: {dict(by_source)}")
    logger.info(f"   Total papers after deduplication: {len(papers)}")

    # 3. Synthesize with OpenAI
    synthesis = synthesize_literature(
        client=client,
        domain_guard=domain_guard,
        topic=topic,
        papers=papers,
        model=OPENAI_PRO_MODEL,  # Use premium model for synthesis
        language=language,
    )

    return LiteratureReview(
        papers=[p.to_dict() for p in papers],
        summary=synthesis.get("summary", ""),
        themes=synthesis.get("themes", []),
        gaps=synthesis.get("gaps", []),
        approved=False,
        search_query=search_query,
    )


def format_literature_review_for_display(review: LiteratureReview, language: str = "mn") -> str:
    """
    Format literature review for user presentation.

    Args:
        review: LiteratureReview object
        language: Output language code (default "mn" for Mongolian)

    Returns:
        Markdown string for display
    """
    # Get language labels
    labels = LANGUAGE_LABELS.get(language, LANGUAGE_LABELS["en"])

    lines = [f"## {labels['literature_review']}\n"]

    # Show search query if different from original (translated)
    if review.search_query:
        lines.append(f"**{labels['search_query']}:** {review.search_query}\n")

    # Papers with full details
    lines.append(f"### {labels['papers_found']} ({len(review.papers)} {labels['papers']})\n")

    for i, paper in enumerate(review.papers, 1):
        title = paper.get("title", "Untitled")
        year = paper.get("year", "N/A")
        citations = paper.get("citation_count", 0)
        source = paper.get("source", "")
        url = paper.get("url", "")
        doi = paper.get("doi", "")
        venue = paper.get("venue", "")
        abstract = paper.get("abstract", "")

        # Format authors
        authors = paper.get("authors", [])
        if len(authors) > 3:
            authors_str = ", ".join(authors[:3]) + " et al."
        else:
            authors_str = ", ".join(authors) if authors else "Unknown"

        lines.append(f"#### {i}. {title}\n")
        lines.append(f"- **{labels['authors']}:** {authors_str}")
        lines.append(f"- **{labels['year']}:** {year} | **{labels['citations']}:** {citations} | **{labels['source']}:** {source}")
        if venue:
            lines.append(f"- **{labels['venue']}:** {venue}")
        if doi:
            lines.append(f"- **DOI:** [{doi}](https://doi.org/{doi})")
        elif url:
            lines.append(f"- **URL:** {url}")

        if abstract:
            # Truncate abstract if too long
            if len(abstract) > 400:
                abstract = abstract[:400] + "..."
            lines.append(f"- **{labels['abstract']}:** {abstract}")
        lines.append("")

    # Synthesis
    lines.append("---\n")
    lines.append(f"### {labels['synthesis']}\n")
    lines.append(review.summary)
    lines.append("")

    # Themes
    if review.themes:
        lines.append(f"### {labels['key_themes']}\n")
        for theme in review.themes:
            lines.append(f"- {theme}")
        lines.append("")

    # Gaps
    if review.gaps:
        lines.append(f"### {labels['research_gaps']}\n")
        for gap in review.gaps:
            lines.append(f"- {gap}")
        lines.append("")

    return "\n".join(lines)
