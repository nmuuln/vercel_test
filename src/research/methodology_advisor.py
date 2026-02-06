"""Statistical methodology advisor for finance research."""

from typing import Dict, Any, List, Optional
from openai import OpenAI
from src.utils.retry import retry_openai_call
from src.config import OPENAI_PRO_MODEL
import logging

logger = logging.getLogger(__name__)


METHODOLOGY_ADVISOR_PROMPT = """You are an expert statistical methodology consultant for finance and economics research.

Given the research context below, recommend the most appropriate statistical methods and explain why.

RESEARCH CONTEXT:
Topic: {TOPIC}
Research Question: {RESEARCH_QUESTION}
Data Type: {DATA_TYPE}
Sample Size: {SAMPLE_SIZE}
Variables: {VARIABLES}
Research Goal: {GOAL}

AVAILABLE METHODS (consider these and others):
1. DEA (Data Envelopment Analysis) - Efficiency analysis, benchmarking
2. SFA (Stochastic Frontier Analysis) - Production efficiency with noise
3. CBA (Cost-Benefit Analysis) - Economic evaluation of interventions
4. Regression Analysis - Relationship modeling (OLS, Panel, Time series)
5. ANOVA - Comparing means across groups
6. Correlation Analysis - Measuring relationships
7. Factor Analysis/PCA - Dimensionality reduction
8. Cluster Analysis - Grouping observations
9. Survival Analysis - Time-to-event modeling
10. Propensity Score Matching - Causal inference
11. Difference-in-Differences - Policy impact evaluation
12. Event Study - Market reaction to events
13. VAR/VECM - Multivariate time series
14. GARCH - Volatility modeling
15. Granger Causality - Testing causal relationships

LANGUAGE: {LANGUAGE}

Your response must be valid JSON with these keys:
{{
  "recommended_methods": [
    {{
      "name": "Method name",
      "reason": "Why this method is suitable (2-3 sentences)",
      "requirements": ["Data requirement 1", "Data requirement 2"],
      "advantages": ["Advantage 1", "Advantage 2"],
      "limitations": ["Limitation 1", "Limitation 2"]
    }}
  ],
  "primary_method": "The main recommended method",
  "alternative_methods": ["Alternative 1", "Alternative 2"],
  "data_preparation_steps": ["Step 1", "Step 2", "Step 3"],
  "software_recommendations": ["Software 1 (reason)", "Software 2 (reason)"],
  "considerations": ["Important consideration 1", "Important consideration 2"]
}}

IMPORTANT: Write all explanations in {LANGUAGE_NAME} ({LANGUAGE}).
Use technical terminology correctly (регресс, корреляци, дисперс гэх мэт).
"""


@retry_openai_call
def recommend_methodology(
    client: OpenAI,
    topic: str,
    research_question: str = "",
    data_type: str = "unknown",
    sample_size: str = "unknown",
    variables: str = "",
    goal: str = "",
    model: str = OPENAI_PRO_MODEL,
    language: str = "mn",
) -> Dict[str, Any]:
    """
    Recommend statistical methodology for research.

    Args:
        client: OpenAI client
        topic: Research topic
        research_question: Specific research question
        data_type: Type of data (panel, time series, cross-sectional, etc.)
        sample_size: Approximate sample size
        variables: Description of variables
        goal: Research goal (causal inference, prediction, description, etc.)
        model: OpenAI model to use
        language: Output language

    Returns:
        Dict with methodology recommendations
    """
    language_name = "Mongolian" if language == "mn" else "English"

    # Build context
    context = {
        "TOPIC": topic,
        "RESEARCH_QUESTION": research_question or topic,
        "DATA_TYPE": data_type,
        "SAMPLE_SIZE": sample_size,
        "VARIABLES": variables or "Not specified",
        "GOAL": goal or "General analysis",
        "LANGUAGE": language,
        "LANGUAGE_NAME": language_name,
    }

    prompt = METHODOLOGY_ADVISOR_PROMPT.format(**context)

    logger.info(f"Requesting methodology recommendations for: {topic}")

    resp = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
    )

    # Parse JSON response
    import json
    response_text = resp.choices[0].message.content or "{}"

    # Clean markdown fences if present
    if response_text.strip().startswith("```"):
        lines = response_text.strip().splitlines()
        lines = [ln for ln in lines if not ln.strip().startswith("```")]
        response_text = "\n".join(lines).strip()

    # Extract JSON
    start = response_text.find("{")
    end = response_text.rfind("}")
    if start != -1 and end != -1:
        response_text = response_text[start : end + 1]

    try:
        data = json.loads(response_text)
    except json.JSONDecodeError:
        logger.error(f"Failed to parse methodology recommendation JSON")
        data = {
            "recommended_methods": [],
            "primary_method": "Unable to parse recommendations",
            "alternative_methods": [],
            "data_preparation_steps": [],
            "software_recommendations": [],
            "considerations": []
        }

    return data


def format_methodology_recommendation(recommendation: Dict[str, Any], language: str = "mn") -> str:
    """
    Format methodology recommendation for display.

    Args:
        recommendation: Dict from recommend_methodology
        language: Output language

    Returns:
        Formatted markdown string
    """
    labels = {
        "mn": {
            "title": "Статистик Аргын Зөвлөмж",
            "primary": "Үндсэн Санал",
            "alternatives": "Өөр Сонголтууд",
            "methods": "Санал Болгож Буй Аргууд",
            "reason": "Шалтгаан",
            "requirements": "Шаардлагууд",
            "advantages": "Давуу тал",
            "limitations": "Хязгаарлалт",
            "preparation": "Өгөгдөл Бэлтгэх Алхамууд",
            "software": "Програм Хангамжийн Зөвлөмж",
            "considerations": "Анхаарах Зүйлс",
        },
        "en": {
            "title": "Statistical Methodology Recommendation",
            "primary": "Primary Recommendation",
            "alternatives": "Alternative Methods",
            "methods": "Recommended Methods",
            "reason": "Reason",
            "requirements": "Requirements",
            "advantages": "Advantages",
            "limitations": "Limitations",
            "preparation": "Data Preparation Steps",
            "software": "Software Recommendations",
            "considerations": "Important Considerations",
        }
    }

    L = labels.get(language, labels["en"])
    lines = [f"## {L['title']}\n"]

    # Primary method
    primary = recommendation.get("primary_method", "")
    if primary:
        lines.append(f"### {L['primary']}\n")
        lines.append(f"**{primary}**\n")

    # Alternative methods
    alternatives = recommendation.get("alternative_methods", [])
    if alternatives:
        lines.append(f"### {L['alternatives']}\n")
        for alt in alternatives:
            lines.append(f"- {alt}")
        lines.append("")

    # Detailed method recommendations
    methods = recommendation.get("recommended_methods", [])
    if methods:
        lines.append(f"### {L['methods']}\n")
        for i, method in enumerate(methods, 1):
            name = method.get("name", "Unknown")
            reason = method.get("reason", "")
            requirements = method.get("requirements", [])
            advantages = method.get("advantages", [])
            limitations = method.get("limitations", [])

            lines.append(f"#### {i}. {name}\n")

            if reason:
                lines.append(f"**{L['reason']}:** {reason}\n")

            if requirements:
                lines.append(f"**{L['requirements']}:**")
                for req in requirements:
                    lines.append(f"- {req}")
                lines.append("")

            if advantages:
                lines.append(f"**{L['advantages']}:**")
                for adv in advantages:
                    lines.append(f"- {adv}")
                lines.append("")

            if limitations:
                lines.append(f"**{L['limitations']}:**")
                for lim in limitations:
                    lines.append(f"- {lim}")
                lines.append("")

    # Data preparation
    prep_steps = recommendation.get("data_preparation_steps", [])
    if prep_steps:
        lines.append(f"### {L['preparation']}\n")
        for i, step in enumerate(prep_steps, 1):
            lines.append(f"{i}. {step}")
        lines.append("")

    # Software recommendations
    software = recommendation.get("software_recommendations", [])
    if software:
        lines.append(f"### {L['software']}\n")
        for sw in software:
            lines.append(f"- {sw}")
        lines.append("")

    # Considerations
    considerations = recommendation.get("considerations", [])
    if considerations:
        lines.append(f"### {L['considerations']}\n")
        for cons in considerations:
            lines.append(f"- {cons}")
        lines.append("")

    return "\n".join(lines)
