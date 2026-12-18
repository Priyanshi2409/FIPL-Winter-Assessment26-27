"""Central settings. Everything that may change between machines comes from environment variables."""
import os
from pathlib import Path


def _load_dotenv() -> None:
    """Tiny .env reader so we don't need python-dotenv. Real env vars win over the file."""
    env_file = Path(".env")
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv()

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
MODULES_DIR = DATA_DIR / "modules"
INDEX_DIR = Path(os.getenv("INDEX_DIR", ROOT / "index"))
CACHE_DIR = Path(os.getenv("CACHE_DIR", ROOT / ".cache"))

MODULES = ["finance", "inventory", "sales", "procurement", "hr_payroll"]

# LLM settings. LLM_PROVIDER: gemini | openai | none
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "gemini").strip().lower()
LLM_MODEL = os.getenv("LLM_MODEL", "gemini-2.5-flash").strip()
LLM_API_KEY = os.getenv("LLM_API_KEY", "").strip()
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "").strip()  # only for openai-compatible servers (Groq, Ollama, OpenAI)
LLM_TIMEOUT_S = float(os.getenv("LLM_TIMEOUT_S", "12"))
# USD per 1M tokens, used to compute cost_usd. Set to 0 for local / free models.
PRICE_IN_PER_M = float(os.getenv("LLM_PRICE_INPUT_PER_M", "0.30"))
PRICE_OUT_PER_M = float(os.getenv("LLM_PRICE_OUTPUT_PER_M", "2.50"))
USE_CACHE = os.getenv("LLM_CACHE", "1") == "1"

CANDIDATE_NAME = os.getenv("CANDIDATE_NAME", "Priyanshi Singh")

# Retrieval
TOP_K_TICKETS = 5
TOP_K_NOTES = 4
