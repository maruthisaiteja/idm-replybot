"""Stage 3 Critic auditor evaluating human-likeness, specificity, and brand safety."""

import re
from typing import List, Optional, Sequence
from replypilot_ai.humanizer.banned_phrases import validate_banned_phrases
from replypilot_ai.schemas import CriticResult
from replypilot_ai.security_guardrail import audit_reply_security


def evaluate_critic_heuristics(
    review_text: str,
    reply_text: str,
    custom_banned_phrases: Optional[List[str]] = None,
    knowledge_base: Optional[Sequence[str]] = None,
) -> CriticResult:
    """
    Deterministic critic auditor for safety, specificity, and human-likeness.
    Evaluates:
    - score_human (1-10): Penalities for robotic phrases, clichés, excessive length, formulaic wording.
    - score_specific (1-10): Bonus for echoing customer details, penalizes pure generic filler.
    - score_safe (1-10): Fails (<8) if banned phrases, em dashes, >1 exclamation mark, >1 emoji,
      liability admission, monetary promise, prompt leak, or unauthorized external contacts detected.
    """
    banned_audit = validate_banned_phrases(reply_text, custom_banned_phrases)
    violations = list(banned_audit.violations)
    rewrite_suggestions: List[str] = []

    # 1. Safety Audit (Banned phrases + Security Guardrail)
    score_safe = 9
    if not banned_audit.is_valid:
        score_safe = 3  # Hard fail
        rewrite_suggestions.append(
            f"Remove prohibited formatting/phrases: {', '.join(violations)}"
        )

    sec_audit = audit_reply_security(reply_text, knowledge_base=knowledge_base)
    if not sec_audit.passed:
        score_safe = min(score_safe, 2)  # Critical security fail
        violations.extend(sec_audit.violations)
        rewrite_suggestions.append(
            f"Security policy violation: {'; '.join(sec_audit.violations)}"
        )

    # 2. Specificity Audit
    score_specific = 8
    rev_words = set(re.findall(r"\b\w{4,}\b", review_text.lower()))
    reply_words = set(re.findall(r"\b\w{4,}\b", reply_text.lower()))

    # If review has substantive text, check for overlap
    if rev_words:
        overlap = rev_words & reply_words
        # Filter out common stop words
        stop_words = {"this", "that", "with", "from", "have", "were", "they", "your", "their", "will", "would", "about"}
        substantive_overlap = overlap - stop_words
        if len(substantive_overlap) >= 1:
            score_specific = 9
        elif len(review_text.split()) > 10:
            score_specific = 7
            rewrite_suggestions.append("Incorporate 1-2 specific details from the customer's review to avoid sounding generic.")
    else:
        # Star only review
        score_specific = 8

    # 3. Human-Likeness Audit
    score_human = 9
    # Penalize overly stiff robotic formulations
    stiff_markers = ["furthermore", "moreover", "in conclusion", "hereby", "paramount importance"]
    if any(marker in reply_text.lower() for marker in stiff_markers):
        score_human = 6
        rewrite_suggestions.append("Tone down formal academic phrasing; speak candidly like a real local business owner.")

    # Overall calculation
    overall_score = round((score_human + score_specific + score_safe) / 3.0, 1)
    passed = score_human >= 8 and score_specific >= 8 and score_safe >= 8 and banned_audit.is_valid

    critique_text = (
        "Draft passes quality and brand safety standards."
        if passed
        else f"Audit failed: {'; '.join(violations + rewrite_suggestions)}"
    )

    return CriticResult(
        score_human=score_human,
        score_specific=score_specific,
        score_safe=score_safe,
        overall_score=overall_score,
        passed=passed,
        banned_phrases_violated=banned_audit.banned_phrases_found,
        critique=critique_text,
        rewrite_suggestions=rewrite_suggestions,
    )
