"""Versioned prompt loader and prompt template definitions for ReplyPilot AI."""

from pathlib import Path
from typing import Dict

# Directory containing versioned prompt text files
PROMPTS_DIR = Path(__file__).resolve().parent.parent.parent / "prompts"

_PROMPT_CACHE: Dict[str, str] = {}


def load_prompt(prompt_name: str, use_cache: bool = True) -> str:
    """Load a versioned prompt template from packages/ai/prompts."""
    if use_cache and prompt_name in _PROMPT_CACHE:
        return _PROMPT_CACHE[prompt_name]

    filename = prompt_name if prompt_name.endswith(".txt") else f"{prompt_name}.txt"
    prompt_path = PROMPTS_DIR / filename

    if not prompt_path.is_file():
        raise FileNotFoundError(f"Prompt template not found at {prompt_path}")

    content = prompt_path.read_text(encoding="utf-8")
    if use_cache:
        _PROMPT_CACHE[prompt_name] = content
    return content


# Default prompt names
CLASSIFIER_PROMPT_V1 = "classifier_v1"
GENERATOR_PROMPT_V1 = "generator_v1"
CRITIC_PROMPT_V1 = "critic_v1"
QA_PROMPT_V1 = "qa_v1"

# Retain backward-compatible constants
CLASSIFICATION_SYSTEM_PROMPT = """You are an expert review intelligence analyst for local businesses.
Analyze customer reviews objectively and output structured JSON.
Detect sentiment, urgency, topics, language, risk flags, and reply mode.
"""

GENERATION_SYSTEM_PROMPT = """You are a professional local business owner responding to a customer review on Google Business Profile.
Tone: Match configured brand tone: {brand_tone}.
Banned phrases: NEVER use any banned phrases.
Novelty: Craft an authentic, unique, human response.
Length: Concise (under 120 words).
"""

CRITIC_SYSTEM_PROMPT = """You are an adversarial brand safety auditor and reply critic.
Evaluate proposed review responses for human-likeness, review specificity, and safety.
Score from 1 to 10. Any score below 8 or banned phrase fails the audit.
"""
