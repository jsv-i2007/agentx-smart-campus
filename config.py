"""
Central configuration. All secrets are read from environment variables (.env).
No API keys are hardcoded anywhere in this codebase.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

DATA_DIR = BASE_DIR / "data"
DOCS_DIR = DATA_DIR / "docs"

# --- LLM provider ---
# Groq offers a free tier and is OpenAI-compatible.
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
GROQ_BASE_URL = "https://api.groq.com/openai/v1"

# --- Embeddings (local, free, no API key needed) ---
EMBEDDING_MODEL_NAME = os.getenv("EMBEDDING_MODEL_NAME", "all-MiniLM-L6-v2")

# --- App ---
MAX_AGENT_LOOP_ITERATIONS = 6
