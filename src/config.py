import os
from pathlib import Path

# Load .env file from project root
try:
    from dotenv import load_dotenv
    # Find .env file (go up from src/ to project root)
    env_path = Path(__file__).parent.parent / ".env"
    if env_path.exists():
        load_dotenv(env_path)
except ImportError:
    # dotenv not installed, skip
    pass

# OpenAI model configuration - Single source of truth
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")  # Default model for simple tasks
OPENAI_PRO_MODEL = os.getenv("OPENAI_PRO_MODEL", "gpt-4o")  # Premium model for complex tasks

# Model fallback list for when primary models are overloaded
OPENAI_FALLBACK_MODELS = [
    OPENAI_MODEL,
    "gpt-4o-mini",
    "gpt-3.5-turbo",
]

# Rate limiting configuration (calls per minute)
OPENAI_RATE_LIMIT = int(os.getenv("OPENAI_RATE_LIMIT", "60"))  # 60 RPM for tier 1

def cfg():
    return {
        "PROJECT_ID": os.getenv("PROJECT_ID", ""),
        "APP_ID": os.getenv("GDR_APP_ID", ""),
        "DATA_STORE_ID": os.getenv("GDR_DATA_STORE_ID", ""),
        "LOCATION": os.getenv("GDR_LOCATION", "global"),
        "COLLECTION": os.getenv("GDR_COLLECTION", "default_collection"),
        "ASSISTANT": os.getenv("GDR_ASSISTANT", "default_assistant"),
        # Academic search APIs
        "SEMANTIC_SCHOLAR_API_KEY": os.getenv("SEMANTIC_SCHOLAR_API_KEY", ""),
        "OPENALEX_EMAIL": os.getenv("OPENALEX_EMAIL", ""),
        # UFE Academic Repository
        "UFE_REPOSITORY_EMAIL": os.getenv("UFE_REPOSITORY_EMAIL", ""),
        "UFE_REPOSITORY_PASSWORD": os.getenv("UFE_REPOSITORY_PASSWORD", ""),
        # OpenAI configuration
        "OPENAI_API_KEY": os.getenv("OPENAI_API_KEY", ""),
        "OPENAI_MODEL": OPENAI_MODEL,
        "OPENAI_PRO_MODEL": OPENAI_PRO_MODEL,
    }
