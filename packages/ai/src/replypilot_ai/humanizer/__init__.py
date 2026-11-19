"""Human-Likeness Engine package."""

from replypilot_ai.humanizer.banned_phrases import (
    CANONICAL_BANNED_PHRASES,
    BannedPhraseCheckResult,
    count_emojis,
    validate_banned_phrases,
)
from replypilot_ai.humanizer.structure_randomizer import (
    OPENER_STYLES,
    sample_structure_plan,
)
from replypilot_ai.humanizer.similarity_gate import (
    SimilarityGate,
    compute_text_cosine_similarity,
)
from replypilot_ai.humanizer.critic import (
    evaluate_critic_heuristics,
)
from replypilot_ai.humanizer.pipeline import (
    GenerationPipelineResult,
    run_human_likeness_pipeline,
)

__all__ = [
    "CANONICAL_BANNED_PHRASES",
    "BannedPhraseCheckResult",
    "count_emojis",
    "validate_banned_phrases",
    "OPENER_STYLES",
    "sample_structure_plan",
    "SimilarityGate",
    "compute_text_cosine_similarity",
    "evaluate_critic_heuristics",
    "GenerationPipelineResult",
    "run_human_likeness_pipeline",
]
