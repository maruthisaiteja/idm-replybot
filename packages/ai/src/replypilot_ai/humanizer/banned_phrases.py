"""Banned phrase and formatting constraint enforcement engine."""

import re
from dataclasses import dataclass, field
from typing import List, Optional

# The 11 canonical corporate/robotic banned phrases
CANONICAL_BANNED_PHRASES: List[str] = [
    "valued customer",
    "we sincerely appreciate",
    "thank you for taking the time",
    "your feedback is important",
    "rest assured",
    "we strive",
    "do not hesitate to",
    "at the end of the day",
    "i hope this message finds you well",
    "we are delighted to",
    "it was a pleasure serving you",
]

# Regex pattern for emojis across Unicode planes
EMOJI_PATTERN = re.compile(
    r"[\U0001F600-\U0001F64F]"   # emoticons
    r"|[\U0001F300-\U0001F5FF]"  # symbols & pictographs
    r"|[\U0001F680-\U0001F6FF]"  # transport & map
    r"|[\U0001F1E0-\U0001F1FF]"  # flags
    r"|[\U0001F900-\U0001F9FF]"  # supplemental symbols
    r"|[\U0001FA70-\U0001FAFF]"  # symbols and pictographs extended-a
    r"|[\u2600-\u26FF]"          # misc symbols
    r"|[\u2700-\u27BF]"          # dingbats
)

# Pattern for em dashes (Unicode \u2014 and ASCII double hyphen)
EM_DASH_PATTERN = re.compile(r"—|\u2014|--")


@dataclass
class BannedPhraseCheckResult:
    """Result of banned phrase and formatting constraint audit."""

    is_valid: bool
    violations: List[str] = field(default_factory=list)
    banned_phrases_found: List[str] = field(default_factory=list)
    has_em_dash: bool = False
    exclamation_count: int = 0
    emoji_count: int = 0


def count_emojis(text: str) -> int:
    """Count total individual emoji symbols in text."""
    return len(EMOJI_PATTERN.findall(text))


def validate_banned_phrases(
    text: str,
    custom_banned_phrases: Optional[List[str]] = None,
) -> BannedPhraseCheckResult:
    """
    Audit reply text against corporate cliches and human-likeness hard constraints:
    1. Zero occurrences of any canonical banned phrases (case-insensitive)
    2. Zero occurrences of any tenant-specific custom banned phrases
    3. Zero em dashes (—)
    4. Maximum 1 exclamation mark (!)
    5. Maximum 1 emoji
    """
    violations: List[str] = []
    banned_found: List[str] = []
    text_lower = text.lower()

    # Check canonical banned phrases
    for phrase in CANONICAL_BANNED_PHRASES:
        pattern = re.compile(r"\b" + re.escape(phrase) + r"\b", re.IGNORECASE)
        if pattern.search(text_lower):
            violations.append(f"Contains prohibited corporate phrase: '{phrase}'")
            banned_found.append(phrase)

    # Check custom tenant banned phrases
    if custom_banned_phrases:
        for phrase in custom_banned_phrases:
            phrase_clean = phrase.strip().lower()
            if not phrase_clean:
                continue
            pattern = re.compile(r"\b" + re.escape(phrase_clean) + r"\b", re.IGNORECASE)
            if pattern.search(text_lower):
                violations.append(f"Contains custom banned phrase: '{phrase}'")
                banned_found.append(phrase)

    # Check for em dashes
    has_em_dash = bool(EM_DASH_PATTERN.search(text))
    if has_em_dash:
        violations.append("Contains prohibited em dash (—)")

    # Check exclamation marks (max 1 allowed)
    exclamation_count = text.count("!")
    if exclamation_count > 1:
        violations.append(f"Exceeded exclamation mark limit: found {exclamation_count} (max 1)")

    # Check emoji count (max 1 allowed)
    emoji_count = count_emojis(text)
    if emoji_count > 1:
        violations.append(f"Exceeded emoji limit: found {emoji_count} (max 1)")

    is_valid = len(violations) == 0

    return BannedPhraseCheckResult(
        is_valid=is_valid,
        violations=violations,
        banned_phrases_found=banned_found,
        has_em_dash=has_em_dash,
        exclamation_count=exclamation_count,
        emoji_count=emoji_count,
    )
