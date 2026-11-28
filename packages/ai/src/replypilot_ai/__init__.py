"""ReplyPilot AI package: Classification, Generation, Humanizer, and Evaluation."""

from replypilot_ai.case_matrix import (
    CASE_MATRIX,
    CaseCode,
    CaseDefinition,
    get_case_prompt_instructions,
    resolve_case,
)
from replypilot_ai.cold_start import (
    generate_cold_start_samples,
)
from replypilot_ai.eval_harness import (
    MockLLMEngine,
)
from replypilot_ai.humanizer import (
    CANONICAL_BANNED_PHRASES,
    BannedPhraseCheckResult,
    GenerationPipelineResult,
    SimilarityGate,
    compute_text_cosine_similarity,
    count_emojis,
    evaluate_critic_heuristics,
    run_human_likeness_pipeline,
    sample_structure_plan,
    validate_banned_phrases,
)
from replypilot_ai.prompts import (
    CLASSIFIER_PROMPT_V1,
    CRITIC_PROMPT_V1,
    GENERATOR_PROMPT_V1,
    QA_PROMPT_V1,
    load_prompt,
)
from replypilot_ai.provider import (
    AnthropicClaudeProvider,
    LLMProvider,
    MockLLMProvider,
    get_llm_provider,
)
from replypilot_ai.schemas import (
    ClassificationResult,
    ColdStartSample,
    CriticEvaluation,
    CriticResult,
    GenerationContext,
    ReplyCandidate,
    ReplyMode,
    ReviewClassificationResult,
    RiskFlag,
    SentimentEnum,
    SimilarityCheckResult,
    StructurePlan,
    UrgencyEnum,
    clean_json_string,
    create_fallback_classification,
    parse_and_validate_classification,
)
from replypilot_ai.security_guardrail import (
    LEGAL_FAULT_PATTERNS,
    MONETARY_PROMISE_PATTERNS,
    PROMPT_INJECTION_PATTERNS,
    SYSTEM_PROMPT_LEAK_PATTERNS,
    ReplySecurityAudit,
    audit_reply_security,
    detect_prompt_injection,
    neutralize_legal_fault,
    neutralize_monetary_promises,
    neutralize_prompt_leakage,
    sanitize_reply,
    strip_unauthorized_contacts,
)
from replypilot_ai.similarity import (
    calculate_cosine_similarity,
    calculate_jaccard_similarity,
    evaluate_reply_similarity,
    has_identical_prefix,
    tokenize_words,
)

__all__ = [
    # Providers
    "LLMProvider",
    "AnthropicClaudeProvider",
    "MockLLMProvider",
    "get_llm_provider",
    # Schemas
    "ClassificationResult",
    "ReviewClassificationResult",
    "CriticResult",
    "StructurePlan",
    "ColdStartSample",
    "ReplyMode",
    "RiskFlag",
    "clean_json_string",
    "create_fallback_classification",
    "parse_and_validate_classification",
    # Backward compatibility schemas
    "SentimentEnum",
    "UrgencyEnum",
    "GenerationContext",
    "ReplyCandidate",
    "CriticEvaluation",
    "SimilarityCheckResult",
    # Case Matrix
    "CaseCode",
    "CaseDefinition",
    "CASE_MATRIX",
    "resolve_case",
    "get_case_prompt_instructions",
    # Prompts
    "load_prompt",
    "CLASSIFIER_PROMPT_V1",
    "GENERATOR_PROMPT_V1",
    "CRITIC_PROMPT_V1",
    "QA_PROMPT_V1",
    # Humanizer
    "validate_banned_phrases",
    "CANONICAL_BANNED_PHRASES",
    "BannedPhraseCheckResult",
    "count_emojis",
    "sample_structure_plan",
    "SimilarityGate",
    "compute_text_cosine_similarity",
    "evaluate_critic_heuristics",
    "run_human_likeness_pipeline",
    "GenerationPipelineResult",
    # Cold-Start
    "generate_cold_start_samples",
    # Security Guardrails
    "LEGAL_FAULT_PATTERNS",
    "MONETARY_PROMISE_PATTERNS",
    "PROMPT_INJECTION_PATTERNS",
    "SYSTEM_PROMPT_LEAK_PATTERNS",
    "ReplySecurityAudit",
    "audit_reply_security",
    "detect_prompt_injection",
    "neutralize_legal_fault",
    "neutralize_monetary_promises",
    "neutralize_prompt_leakage",
    "sanitize_reply",
    "strip_unauthorized_contacts",
    # Similarity primitives
    "evaluate_reply_similarity",
    "calculate_cosine_similarity",
    "calculate_jaccard_similarity",
    "has_identical_prefix",
    "tokenize_words",
    # Mock LLM Engine
    "MockLLMEngine",
]
