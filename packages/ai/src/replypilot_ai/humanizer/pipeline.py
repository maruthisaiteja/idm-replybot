"""Human-Likeness generation and auditing pipeline with 3-attempt retry loop."""

import logging
from typing import Any, Dict, List, Optional, Sequence
from replypilot_ai.case_matrix import CaseCode, get_case_prompt_instructions, resolve_case
from replypilot_ai.humanizer.banned_phrases import validate_banned_phrases
from replypilot_ai.humanizer.critic import evaluate_critic_heuristics
from replypilot_ai.humanizer.similarity_gate import SimilarityGate
from replypilot_ai.humanizer.structure_randomizer import sample_structure_plan
from replypilot_ai.security_guardrail import sanitize_reply
from replypilot_ai.schemas import (
    ClassificationResult,
    CriticResult,
    SimilarityCheckResult,
    StructurePlan,
)

logger = logging.getLogger(__name__)


class GenerationPipelineResult:
    """Outcome of generation through novelty gate and critic audit."""

    def __init__(
        self,
        success: bool,
        reply_text: str,
        attempts: int,
        structure_plan: Optional[StructurePlan] = None,
        critic_result: Optional[CriticResult] = None,
        similarity_result: Optional[SimilarityCheckResult] = None,
        routed_to_hold: bool = False,
        hold_reason: Optional[str] = None,
    ):
        self.success = success
        self.reply_text = reply_text
        self.attempts = attempts
        self.structure_plan = structure_plan
        self.critic_result = critic_result
        self.similarity_result = similarity_result
        self.routed_to_hold = routed_to_hold
        self.hold_reason = hold_reason

    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "reply_text": self.reply_text,
            "attempts": self.attempts,
            "routed_to_hold": self.routed_to_hold,
            "hold_reason": self.hold_reason,
            "critic_passed": self.critic_result.passed if self.critic_result else False,
            "is_novel": not self.similarity_result.is_duplicate if self.similarity_result else True,
        }


def run_human_likeness_pipeline(
    provider: Any,
    classification: ClassificationResult,
    reviewer_name: str,
    star_rating: int,
    review_text: str,
    business_name: str = "Our Business",
    voice_tone: str = "warm, authentic, professional",
    knowledge_base: Optional[List[str]] = None,
    recent_replies: Optional[Sequence[str]] = None,
    recent_openers: Optional[Sequence[str]] = None,
    custom_banned_phrases: Optional[List[str]] = None,
    max_attempts: int = 3,
    sign_off_phrase: Optional[str] = None,
    special_instructions: Optional[str] = None,
    allow_emoji: bool = False,
) -> GenerationPipelineResult:
    """
    Run human-likeness generation loop:
    1. If classification is flagged for hold (risk_flag != none or C13/C14), immediately route to hold.
    2. Loop up to max_attempts (3):
       a. Sample randomized structure plan avoiding previous 5 openers.
       b. Generate draft via provider.
       c. Audit against banned phrases (zero tolerance).
       d. Check similarity gate against last 50 replies (cosine > 0.86, Jaccard > 0.35, 4-word prefix).
       e. Critic audit pass (scores >= 8 across human-likeness, specificity, safety).
       f. If all pass, return success.
    3. After 3 failed attempts, route to hold queue with detailed failure explanation.
    """
    case_code = resolve_case(classification, review_text, star_rating)

    # Immediate hold routing for high-risk / hazard reviews
    if classification.reply_mode == "hold" or classification.risk_flag != "none" or case_code in [CaseCode.C13, CaseCode.C14]:
        hold_msg = f"Hold routed by safety policy: risk_flag='{classification.risk_flag}', case={case_code.value}"
        return GenerationPipelineResult(
            success=False,
            reply_text="",
            attempts=0,
            routed_to_hold=True,
            hold_reason=hold_msg,
        )

    past_replies = list(recent_replies or [])
    tracked_openers = list(recent_openers or [r.split()[:4] for r in past_replies[-50:] if r])
    # Flatten opener strings if list of tokens
    normalized_openers = [
        op if isinstance(op, str) else " ".join(op) for op in tracked_openers
    ]

    similarity_gate = SimilarityGate()
    failure_log: List[str] = []
    last_structure_plan: Optional[StructurePlan] = None
    last_critic_result: Optional[CriticResult] = None
    last_similarity_result: Optional[SimilarityCheckResult] = None

    for attempt in range(1, max_attempts + 1):
        # 1. Sample structure plan avoiding recent openers
        structure_plan = sample_structure_plan(
            recent_openers=normalized_openers,
            preferred_tone=voice_tone,
            allow_emoji=allow_emoji,
            reviewer_name=reviewer_name,
            business_name=business_name,
        )
        last_structure_plan = structure_plan

        # 2. Build generation prompt / context
        case_instructions = get_case_prompt_instructions(case_code)
        context = {
            "business_name": business_name,
            "reviewer_name": reviewer_name,
            "star_rating": star_rating,
            "review_text": review_text,
            "classification": classification,
            "case_code": case_code,
            "case_instructions": case_instructions,
            "structure_plan": structure_plan,
            "knowledge_base": knowledge_base or [],
            "attempt": attempt,
            "banned_phrases": custom_banned_phrases or [],
            "voice_tone": voice_tone,
            "sign_off_phrase": sign_off_phrase or "",
            "special_instructions": special_instructions or "",
            "failure_feedback": list(failure_log),
        }

        # 3. Generate candidate text
        draft_text = provider.generate(
            prompt=review_text,
            context=context,
        )
        draft_text = sanitize_reply(draft_text, knowledge_base=knowledge_base)

        # 4. Check banned phrases
        banned_check = validate_banned_phrases(draft_text, custom_banned_phrases)
        if not banned_check.is_valid:
            reason = f"Attempt {attempt}: Banned phrase violation ({'; '.join(banned_check.violations)})"
            failure_log.append(reason)
            continue

        # 5. Check novelty similarity gate against last 50 replies
        sim_check = similarity_gate.check(
            candidate_reply=draft_text,
            past_replies=past_replies,
        )
        last_similarity_result = sim_check
        if sim_check.is_duplicate:
            reason = f"Attempt {attempt}: Novelty gate failed ({sim_check.details})"
            failure_log.append(reason)
            continue

        # 6. Critic evaluation pass
        critic_result = provider.critique(
            review=review_text,
            reply=draft_text,
            context={
                "star_rating": star_rating,
                "custom_banned_phrases": custom_banned_phrases,
                "knowledge_base": knowledge_base,
            },
        )
        last_critic_result = critic_result
        if not critic_result.passed:
            reason = f"Attempt {attempt}: Critic score below threshold ({critic_result.critique})"
            failure_log.append(reason)
            continue

        # All gates passed successfully!
        return GenerationPipelineResult(
            success=True,
            reply_text=draft_text,
            attempts=attempt,
            structure_plan=structure_plan,
            critic_result=critic_result,
            similarity_result=sim_check,
            routed_to_hold=False,
        )

    # Max attempts exceeded -> fallback to hold queue
    fallback_reason = (
        f"Exceeded max attempts ({max_attempts}) without passing novelty/critic gates. Log: "
        + " | ".join(failure_log)
    )
    return GenerationPipelineResult(
        success=False,
        reply_text="",
        attempts=max_attempts,
        structure_plan=last_structure_plan,
        critic_result=last_critic_result,
        similarity_result=last_similarity_result,
        routed_to_hold=True,
        hold_reason=fallback_reason,
    )
