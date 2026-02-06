"""Test script to show LLM context and token usage."""

import logging
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')

from google import genai
from google.genai.types import Content, Part
from src.config import cfg
from src.utils.token_tracker import get_tracker, reset_tracker, log_usage

# Reset tracker for fresh stats
reset_tracker()

c = cfg()
client = genai.Client(api_key=c['GOOGLE_API_KEY'])
model = c['GEMINI_FLASH_MODEL']

print("=" * 70)
print("CONTEXT & TOKEN USAGE TEST")
print("=" * 70)


def test_call_with_tracking(prompt: str, label: str) -> dict:
    """Make a Gemini call and track usage."""
    print(f"\n--- {label} ---")
    print(f"Prompt length: {len(prompt):,} characters")
    print(f"Estimated tokens (prompt): ~{len(prompt) // 4:,}")

    # Show first 500 chars of prompt
    print(f"\nPrompt preview:\n{prompt[:500]}...")

    resp = client.models.generate_content(
        model=model,
        contents=[Content(role="user", parts=[Part.from_text(text=prompt)])],
    )

    # Log actual usage
    usage = log_usage(resp, model=model, function_name=label)

    if usage:
        print(f"\nActual token usage:")
        print(f"  Prompt tokens: {usage.prompt_tokens:,}")
        print(f"  Completion tokens: {usage.completion_tokens:,}")
        print(f"  Total tokens: {usage.total_tokens:,}")
    else:
        print("\n(No usage metadata available)")

    return {
        "response_length": len(resp.text or ""),
        "usage": usage,
    }


# Test 1: Simple query
test_call_with_tracking(
    "What is credit risk in banking? Answer in 2 sentences.",
    "simple_query"
)

# Test 2: Topic translation (simulating literature_review.py)
translation_prompt = """Translate the following research topic to Mongolian for searching a Mongolian academic repository.

Topic: Credit risk transmission from monetary tightening to SME default rates (2019–2025, emerging markets)

Requirements:
- Output ONLY the Mongolian translation, nothing else
- Use standard Mongolian academic/finance terminology
- Generate multiple relevant Mongolian keywords separated by spaces

Mongolian search query:"""

test_call_with_tracking(translation_prompt, "topic_translation")

# Test 3: Literature synthesis (larger context)
papers_json = """[
  {"title": "Climate-related risks in financial assets", "year": 2022, "authors": ["Smith", "Jones"], "abstract": "This paper examines climate risks..."},
  {"title": "SME Credit Risk Models", "year": 2021, "authors": ["Wang", "Li"], "abstract": "Small and medium enterprises face unique credit challenges..."},
  {"title": "Monetary Policy Transmission", "year": 2023, "authors": ["Brown"], "abstract": "Central bank policies affect credit markets through various channels..."},
  {"title": "Emerging Market Defaults", "year": 2020, "authors": ["Garcia", "Martinez"], "abstract": "Default rates in emerging markets show distinct patterns..."},
  {"title": "Bank Lending Behavior", "year": 2022, "authors": ["Kim", "Park"], "abstract": "Banks adjust lending standards based on monetary conditions..."}
]"""

synthesis_prompt = f"""You are an academic literature review specialist for finance research.

Given the following academic papers on the topic "Credit risk transmission from monetary tightening to SME default rates", synthesize a comprehensive literature review.

IMPORTANT: Write ALL output in Mongolian.

PAPERS (JSON):
{papers_json}

Your output must be valid JSON with these keys:
1. "summary": A markdown-formatted literature review (500-800 words) in Mongolian
2. "themes": A list of 3-5 key themes across the papers (in Mongolian)
3. "gaps": A list of 2-4 identified research gaps (in Mongolian)

Format your response as JSON only, no markdown fences."""

test_call_with_tracking(synthesis_prompt, "literature_synthesis")

# Print final summary
tracker = get_tracker()
tracker.print_summary()

# Additional context info
print("\n" + "=" * 70)
print("CONTEXT SIZE REFERENCE")
print("=" * 70)
print("""
Gemini Flash model limits:
- Input context: 1,048,576 tokens (~4MB text)
- Output limit: 8,192 tokens

Your current usage per literature review:
- Topic translation: ~100-200 tokens
- UFE search: ~200-500 tokens
- Literature synthesis: ~2,000-5,000 tokens
- Total per review: ~3,000-6,000 tokens

Cost estimate (Gemini Flash):
- Input: $0.075 per 1M tokens
- Output: $0.30 per 1M tokens
- Per literature review: ~$0.0005-0.002
""")
