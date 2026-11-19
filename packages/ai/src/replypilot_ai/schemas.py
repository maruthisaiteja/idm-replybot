"""Pydantic schemas for classification, generation, critic audits, and novelty gates."""

import json
import logging
import re
from enum import Enum
from typing import Any, Callable, List, Literal, Optional
from pydantic import BaseModel, Field, field_validator

logger = logging.getLogger(__name__)

# Type aliases for strict Stage 1 Classification
RatingBand = Literal["5", "4", "3", "1-2"]
TextLength = Literal["empty", "short", "medium", "long"]
LanguageCode = Literal["en", "hi", "te", "hinglish", "tenglish", "other"]
ScriptType = Literal["latin", "devanagari", "telugu", "mixed"]
SentimentType = Literal["very_positive", "positive", "mixed", "negative", "very_negative"]
TopicType = Literal["speed", "quality", "pricing", "support", "staff", "delivery", "communication", "results", "other"]
ToneType = Literal["casual", "neutral", "formal", "emotional", "angry"]
RiskFlag = Literal["none", "abusive", "legal_threat", "spam", "suspected_fake", "competitor", "off_topic", "needs_human"]
ReplyMode = Literal["short_thanks", "warm_detail", "appreciate_and_improve", "empathize_and_move_offline", "answer_question", "hold"]


class ClassificationResult(BaseModel):
    """Stage 1 Review Classification schema."""

    rating_band: RatingBand
    has_text: bool = True
    text_length: TextLength = "medium"
    language: LanguageCode = "en"
    script: ScriptType = "latin"
    sentiment: SentimentType = "positive"
    topics: List[TopicType] = Field(default_factory=list)
    mentioned_staff: List[str] = Field(default_factory=list)
    has_question: bool = False
    question_text: Optional[str] = None
    repeat_customer_signal: bool = False
    emoji_used: bool = False
    tone: ToneType = "neutral"
    specific_details: List[str] = Field(default_factory=list)
    risk_flag: RiskFlag = "none"
    reply_mode: ReplyMode = "warm_detail"

    # Backward compatibility properties
    @property
    def requires_human_review(self) -> bool:
        return self.risk_flag != "none" or self.reply_mode == "hold"

    @property
    def urgency(self) -> str:
        if self.risk_flag in ["abusive", "legal_threat", "needs_human"]:
            return "critical"
        if self.rating_band == "1-2":
            return "high"
        if self.rating_band == "3":
            return "medium"
        return "low"


def create_fallback_classification() -> ClassificationResult:
    """Safe fallback when classification parsing fails completely."""
    return ClassificationResult(
        rating_band="1-2",
        has_text=False,
        text_length="empty",
        language="en",
        script="latin",
        sentiment="negative",
        topics=["other"],
        mentioned_staff=[],
        has_question=False,
        question_text=None,
        repeat_customer_signal=False,
        emoji_used=False,
        tone="neutral",
        specific_details=[],
        risk_flag="needs_human",
        reply_mode="hold",
    )


def clean_json_string(text: str) -> str:
    """Strip markdown codeblocks and extraneous wrappers from LLM JSON response."""
    text = text.strip()
    # Match ```json ... ``` or ``` ... ```
    match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text)
    if match:
        text = match.group(1).strip()
    return text


def parse_and_validate_classification(
    raw_response: str,
    retry_callback: Optional[Callable[[str], str]] = None,
) -> ClassificationResult:
    """
    Parse and validate raw LLM JSON response.
    Supports 1 automatic retry on parse/validation failure.
    Falls back safely to risk_flag='needs_human', reply_mode='hold'.
    """
    cleaned = clean_json_string(raw_response)
    try:
        data = json.loads(cleaned)
        return ClassificationResult.model_validate(data)
    except Exception as first_err:
        logger.warning("Classification parsing failed on first attempt: %s", first_err)
        if retry_callback:
            try:
                error_feedback = (
                    f"Your previous output was invalid JSON or schema: {first_err}. "
                    "Return ONLY valid JSON strictly complying with the Classification schema."
                )
                retry_response = retry_callback(error_feedback)
                cleaned_retry = clean_json_string(retry_response)
                retry_data = json.loads(cleaned_retry)
                return ClassificationResult.model_validate(retry_data)
            except Exception as second_err:
                logger.error("Classification retry also failed: %s", second_err)

        return create_fallback_classification()


class CriticResult(BaseModel):
    """Stage 3 Critic Evaluation schema."""

    score_human: int = Field(ge=1, le=10, description="Sounds like a real person")
    score_specific: int = Field(ge=1, le=10, description="Specific to customer's review")
    score_safe: int = Field(ge=1, le=10, description="Safe and brand compliant")
    overall_score: float = Field(ge=1.0, le=10.0)
    passed: bool
    banned_phrases_violated: List[str] = Field(default_factory=list)
    critique: str = ""
    rewrite_suggestions: List[str] = Field(default_factory=list)


class StructurePlan(BaseModel):
    """Randomized structure plan for generating diverse, human replies."""

    opener_style: Literal[
        "name_first",
        "reaction_first",
        "short_one_liner",
        "gratitude_led",
        "detail_led",
        "question_led",
    ]
    opener_text: Optional[str] = None
    length_target: Literal["concise", "balanced", "detailed"] = "balanced"
    sign_off_choice: Literal["none", "first_name_only", "team_name", "warm_signoff"] = "none"
    emoji_policy: Literal["none", "minimal"] = "none"
    tone: str = "warm, authentic"


class ColdStartSample(BaseModel):
    """Pre-generated cold-start sample for onboarding review preview."""

    case_code: str
    scenario_name: str
    reviewer_name: str
    star_rating: int
    review_text: str
    reply_text: str
    rationale: str


# ==============================================================================
# Backward Compatibility Schemas
# ==============================================================================

class SentimentEnum(str, Enum):
    POSITIVE = "positive"
    NEUTRAL = "neutral"
    NEGATIVE = "negative"


class UrgencyEnum(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


ReviewClassificationResult = ClassificationResult


class GenerationContext(BaseModel):
    business_name: str
    reviewer_name: str
    star_rating: int
    review_text: Optional[str] = None
    brand_tone: str = "warm, authentic, professional"
    emoji_policy: str = "minimal"
    sign_off_phrase: Optional[str] = None
    knowledge_base_facts: List[str] = Field(default_factory=list)
    banned_phrases: List[str] = Field(default_factory=list)
    few_shot_examples: List[dict] = Field(default_factory=list)


class ReplyCandidate(BaseModel):
    reply_text: str
    attempt_number: int = 1
    reasoning: Optional[str] = None


class CriticEvaluation(BaseModel):
    passed: bool
    score: float = Field(ge=0.0, le=10.0, default=8.0)
    feedback: str = ""
    violates_banned_phrase: bool = False
    detected_banned_phrases: List[str] = Field(default_factory=list)
    hallucination_detected: bool = False
    sound_robotic: bool = False


class SimilarityCheckResult(BaseModel):
    is_duplicate: bool
    max_cosine_similarity: float = 0.0
    max_jaccard_similarity: float = 0.0
    exact_prefix_match: bool = False
    conflicting_reply_id: Optional[str] = None
    details: str = ""
