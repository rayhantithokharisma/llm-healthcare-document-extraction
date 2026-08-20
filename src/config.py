"""Configuration and client setup for the ClinicOS Data Import Agent."""
from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv
import instructor
from openai import OpenAI

# Load environment variables
load_dotenv()

# Project directory paths
WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
IMPORT_SPEC_DIR = WORKSPACE_ROOT / "assignment-brief" / "import-spec"
FIXTURES_DIR = WORKSPACE_ROOT / "assignment-brief" / "fixtures"

# Spec files
PATIENTS_SCHEMA_PATH = IMPORT_SPEC_DIR / "patients.schema.json"
APPOINTMENT_CATEGORIES_SCHEMA_PATH = IMPORT_SPEC_DIR / "appointment-categories.schema.json"
PRACTITIONERS_PATH = IMPORT_SPEC_DIR / "practitioners.json"
INSURANCE_PROVIDERS_PATH = IMPORT_SPEC_DIR / "insurance-providers.json"

# API & Model Configuration
OPENROUTER_API_KEY = os.getenv("OPEN_ROUTER_API_KEY") or os.getenv("OPENROUTER_API_KEY") or ""
OPENROUTER_BASE_URL = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")

# High-speed open-weight models on OpenRouter
DEFAULT_MODEL = os.getenv("DEFAULT_MODEL", "mistralai/mistral-small-24b-instruct-2501")
FALLBACK_MODEL = os.getenv("FALLBACK_MODEL", "qwen/qwen-2.5-72b-instruct")
VISION_MODEL = os.getenv("VISION_MODEL", "qwen/qwen2.5-vl-72b-instruct")
MAX_SELF_REPAIR_RETRIES = 3


def get_instructor_client(model: str = DEFAULT_MODEL) -> tuple[instructor.Instructor, str]:
    """Return an Instructor client configured with OpenRouter using MD_JSON mode."""
    if not OPENROUTER_API_KEY:
        raise ValueError(
            "OPEN_ROUTER_API_KEY is not set in environment or .env file. "
            "Please ensure your OpenRouter API key is configured."
        )

    raw_client = OpenAI(
        base_url=OPENROUTER_BASE_URL,
        api_key=OPENROUTER_API_KEY,
        max_retries=5,
        timeout=60.0,
        default_headers={
            "HTTP-Referer": "https://github.com/clinicos-takehome/import-agent",
            "X-Title": "ClinicOS Data Import Agent",
        },
    )

    client = instructor.from_openai(raw_client, mode=instructor.Mode.MD_JSON)
    return client, model
