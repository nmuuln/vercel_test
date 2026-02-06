from typing import List
from openai import OpenAI
from src.utils.retry import retry_openai_call
from src.config import OPENAI_PRO_MODEL


def init_openai_client(api_key: str | None) -> OpenAI:
    return OpenAI(api_key=api_key or "")


def _language_directive(language: str) -> str:
    lang = (language or "").strip().lower()
    if lang.startswith("en"):
        return (
            "Primary output language: English. Maintain formal academic tone. "
            "If references contain Mongolian names/terms, keep original spelling."
        )
    if lang.startswith("mn"):
        return (
            "Primary output language: Mongolian (Монгол хэлээр). "
            "Use formal academic tone suitable for finance research. "
            "Translate technical terms where appropriate and provide transliteration "
            "in parentheses if the English term is essential."
        )
    if not lang:
        return (
            "Default to Mongolian (Монгол хэлээр). Switch languages only if explicitly requested."
        )
    return (
        f"Primary output language: {language}. Maintain formal academic tone and stay consistent."
    )


@retry_openai_call
def draft_finance_report(
    client: OpenAI,
    domain_guard: str,
    tone: str,
    structure: str,
    research_question: str,
    brief: str,
    references: List[str],
    model: str = OPENAI_PRO_MODEL,
    language: str = "mn",
) -> str:
    # Load terminology
    from pathlib import Path
    terminology_path = Path(__file__).parent.parent / "prompts" / "terminology.txt"
    terminology = ""
    if terminology_path.exists():
        terminology = terminology_path.read_text(encoding="utf-8")

    sources_block = "\n".join(f"[{i+1}] {u}" for i, u in enumerate(references))

    terminology_section = ""
    if terminology:
        terminology_section = f"""
CRITICAL TERMINOLOGY REQUIREMENTS:
{terminology}

IMPORTANT: Use EXACT terminology from the list above. Do NOT create alternative translations.
"""

    prompt = f"""{domain_guard}

{tone}

{structure}

Language directive:
{_language_directive(language)}
{terminology_section}
Research Question:
{research_question}

Deep Research Brief (verbatim):
{brief}

References (use numbered inline citations [1], [2], ... mapped to this list; do NOT invent new sources):
{sources_block}

Write the final report now.
"""
    resp = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
    )
    return resp.choices[0].message.content or ""
