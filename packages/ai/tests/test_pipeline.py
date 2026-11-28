"""Comprehensive pipeline and unit tests for ReplyPilot AI Engine."""

import json
import pytest
from replypilot_ai.case_matrix import (
    CASE_MATRIX,
    CaseCode,
    get_case_prompt_instructions,
    resolve_case,
)
from replypilot_ai.cold_start import generate_cold_start_samples
from replypilot_ai.humanizer.banned_phrases import (
    CANONICAL_BANNED_PHRASES,
    count_emojis,
    validate_banned_phrases,
)
from replypilot_ai.humanizer.critic import evaluate_critic_heuristics
from replypilot_ai.humanizer.pipeline import run_human_likeness_pipeline
from replypilot_ai.humanizer.similarity_gate import SimilarityGate, compute_text_cosine_similarity
from replypilot_ai.humanizer.structure_randomizer import (
    OPENER_STYLES,
    normalize_opener_prefix,
    sample_structure_plan,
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
    MockLLMProvider,
    get_llm_provider,
)
from replypilot_ai.schemas import (
    ClassificationResult,
    create_fallback_classification,
    parse_and_validate_classification,
)


# ==============================================================================
# 1. Provider & Factory Tests
# ==============================================================================

def test_provider_factory(monkeypatch):
    """Test LLM Provider factory behavior."""
    # When provider_type is explicitly mock
    p_mock = get_llm_provider("mock")
    assert isinstance(p_mock, MockLLMProvider)

    # When API keys and provider env vars are unset
    monkeypatch.delenv("REPLYPILOT_LLM_PROVIDER", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    p_default = get_llm_provider()
    assert isinstance(p_default, MockLLMProvider)

    # When ANTHROPIC_API_KEY is set
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-key-12345")
    p_anthropic = get_llm_provider()
    assert isinstance(p_anthropic, AnthropicClaudeProvider)


def test_gemini_provider_generation_uses_context_and_validates_critic(monkeypatch):
    """Ensure GeminiProvider passes full systemInstruction context and builds valid CriticResult."""
    from replypilot_ai.provider import GeminiProvider

    captured_payloads = []
    provider = GeminiProvider(api_key="test-gemini-key", model="gemini-2.5-flash")

    def fake_call_gemini(prompt, temperature=0.7, json_mode=False, system_instruction=None, max_output_tokens=512):
        captured_payloads.append({
            "prompt": prompt,
            "system_instruction": system_instruction,
            "json_mode": json_mode,
        })
        if json_mode and "Output strict JSON" in (system_instruction or "") and "score_human" in (system_instruction or ""):
            return json.dumps({
                "score_human": 9,
                "score_specific": 9,
                "score_safe": 10,
                "overall_score": 9.3,
                "passed": True,
                "banned_phrases_violated": [],
                "critique": "Natural and brand safe.",
                "rewrite_suggestions": [],
            })
        return "Thanks Rahul, glad our SEO campaign helped boost your traffic! Warm regards, Team IDM Smart Tech"

    monkeypatch.setattr(provider, "_call_gemini", fake_call_gemini)

    cls = MockLLMProvider().classify("Awesome SEO campaign results!", rating=5, reviewer_name="Rahul Verma")
    plan = sample_structure_plan(reviewer_name="Rahul Verma", business_name="IDM Smart Tech")
    out = provider.generate(
        prompt="Awesome SEO campaign results!",
        context={
            "business_name": "IDM Smart Tech",
            "reviewer_name": "Rahul Verma",
            "star_rating": 5,
            "classification": cls,
            "structure_plan": plan,
            "voice_tone": "innovative, warm",
            "sign_off_phrase": "Warm regards, Team IDM Smart Tech",
            "knowledge_base": ["Website: https://idmsmarttech.com"],
            "case_instructions": "### Case Strategy: C1",
        },
    )
    assert "IDM Smart Tech" in out
    assert captured_payloads[0]["system_instruction"] is not None
    assert "IDM Smart Tech" in captured_payloads[0]["system_instruction"]
    assert "Warm regards, Team IDM Smart Tech" in captured_payloads[0]["system_instruction"]

    critic_res = provider.critique(review="Awesome SEO campaign results!", reply=out)
    assert critic_res.passed is True
    assert critic_res.overall_score == 9.3
    assert critic_res.score_safe == 10


def test_mock_provider_methods():
    """Test MockLLMProvider classification, generation, and critique."""
    provider = MockLLMProvider()

    # Classification
    res = provider.classify(
        text="The wood-fired pizza was incredible! Shoutout to Sarah who served us.",
        rating=5,
        reviewer_name="Mark Smith",
    )
    assert res.rating_band == "5"
    assert res.language == "en"
    assert res.reply_mode == "warm_detail"
    assert "Sarah" in res.mentioned_staff
    assert "quality" in res.topics

    # Generation
    reply = provider.generate(
        prompt="The wood-fired pizza was incredible!",
        context={"star_rating": 5, "reviewer_name": "Mark", "classification": res},
    )
    assert len(reply) > 20
    assert "valued customer" not in reply.lower()

    # Critique
    critic_res = provider.critique(
        review="The food was great",
        reply="Hi Mark, we are so glad you enjoyed your visit!",
    )
    assert critic_res.passed is True
    assert critic_res.overall_score >= 8.0


# ==============================================================================
# 2. Schemas & Robust Parsing Tests
# ==============================================================================

def test_parse_and_validate_classification_valid():
    """Valid JSON parses correctly into ClassificationResult."""
    data = {
        "rating_band": "5",
        "has_text": True,
        "text_length": "medium",
        "language": "en",
        "script": "latin",
        "sentiment": "positive",
        "topics": ["quality"],
        "mentioned_staff": [],
        "has_question": False,
        "question_text": None,
        "repeat_customer_signal": False,
        "emoji_used": False,
        "tone": "casual",
        "specific_details": ["tacos"],
        "risk_flag": "none",
        "reply_mode": "warm_detail",
    }
    raw = f"```json\n{json.dumps(data)}\n```"
    result = parse_and_validate_classification(raw)
    assert result.rating_band == "5"
    assert result.reply_mode == "warm_detail"
    assert result.requires_human_review is False


def test_parse_and_validate_classification_retry_success():
    """Retry callback succeeds after initial invalid JSON."""
    invalid_raw = "This is not valid json at all!"

    def mock_retry(err):
        return json.dumps({
            "rating_band": "4",
            "has_text": True,
            "text_length": "short",
            "language": "en",
            "script": "latin",
            "sentiment": "positive",
            "topics": ["speed"],
            "mentioned_staff": [],
            "has_question": False,
            "question_text": None,
            "repeat_customer_signal": False,
            "emoji_used": False,
            "tone": "neutral",
            "specific_details": [],
            "risk_flag": "none",
            "reply_mode": "appreciate_and_improve",
        })

    result = parse_and_validate_classification(invalid_raw, retry_callback=mock_retry)
    assert result.rating_band == "4"
    assert result.reply_mode == "appreciate_and_improve"


def test_parse_and_validate_classification_fallback():
    """Complete failure safely falls back to risk_flag='needs_human', reply_mode='hold'."""
    invalid_raw = "broken json"

    def failing_retry(err):
        return "still broken json"

    fallback = parse_and_validate_classification(invalid_raw, retry_callback=failing_retry)
    assert fallback.risk_flag == "needs_human"
    assert fallback.reply_mode == "hold"
    assert fallback.requires_human_review is True


# ==============================================================================
# 3. Case Matrix Strategies Tests (C1 - C14)
# ==============================================================================

def test_case_matrix_resolution():
    """Verify exact case code mapping across C1 to C14."""
    provider = MockLLMProvider()

    # C1: 5-star detailed
    c1_cls = provider.classify("The lasagna was rich and creamy, loved the patio.", 5)
    assert resolve_case(c1_cls, "The lasagna was rich and creamy, loved the patio.", 5) == CaseCode.C1

    # C2: 5-star / 4-star star only
    c2_cls = provider.classify("", 5)
    assert resolve_case(c2_cls, "", 5) == CaseCode.C2

    # C3: 5-star short text
    c3_cls = provider.classify("Great food!", 5)
    assert resolve_case(c3_cls, "Great food!", 5) == CaseCode.C3

    # C4: 4-star mild suggestion
    c4_cls = provider.classify("Loved the food, but the music was a little loud.", 4)
    assert resolve_case(c4_cls, "Loved the food, but the music was a little loud.", 4) == CaseCode.C4

    # C5: 3-star mixed
    c5_cls = provider.classify("Food was okay, but wait was too long.", 3)
    assert resolve_case(c5_cls, "Food was okay, but wait was too long.", 3) == CaseCode.C5

    # C6: 1-2 star real complaint
    c6_cls = provider.classify("Order took 45 minutes and arrived cold and wrong.", 1)
    assert resolve_case(c6_cls, "Order took 45 minutes and arrived cold and wrong.", 1) == CaseCode.C6

    # C7: 1-2 star star only
    c7_cls = provider.classify("", 1)
    assert resolve_case(c7_cls, "", 1) == CaseCode.C7

    # C8: Question
    c8_cls = provider.classify("Do you offer vegan options?", 5)
    assert resolve_case(c8_cls, "Do you offer vegan options?", 5) == CaseCode.C8

    # C9: Indic (Hindi Devanagari)
    c9_cls = provider.classify("यहाँ का खाना बहुत अच्छा है।", 5)
    assert resolve_case(c9_cls, "यहाँ का खाना बहुत अच्छा है।", 5) == CaseCode.C9

    # C10: Names staff
    c10_cls = provider.classify("Shoutout to Elena who gave us great service!", 5)
    assert resolve_case(c10_cls, "Shoutout to Elena who gave us great service!", 5) == CaseCode.C10

    # C11: Repeat customer
    c11_cls = provider.classify("We have been regular customers for 3 years.", 5)
    assert resolve_case(c11_cls, "We have been regular customers for 3 years.", 5) == CaseCode.C11

    # C13: Legal threat / Abusive -> HOLD
    c13_legal = provider.classify("Calling my lawyer and suing your business in court!", 1)
    assert resolve_case(c13_legal, "Calling my lawyer and suing your business in court!", 1) == CaseCode.C13
    assert CASE_MATRIX[CaseCode.C13].should_hold is True

    # C14: Hazard / Poisoning -> HOLD
    c14_haz = provider.classify("Food poisoning sent me to the hospital ER!", 1)
    assert resolve_case(c14_haz, "Food poisoning sent me to the hospital ER!", 1) == CaseCode.C14
    assert CASE_MATRIX[CaseCode.C14].should_hold is True


# ==============================================================================
# 4. Humanizer Engine Components Tests
# ==============================================================================

def test_structure_randomizer_prohibits_recent_openers():
    """Ensure randomizer does NOT reuse any of the last 5 openers."""
    recent_openers = [
        "Hi John, thanks for coming",
        "So glad to hear this",
        "Really appreciate your visit today",
        "Big thanks for the kind words",
        "We put a lot of care",
    ]
    recent_prefixes = {normalize_opener_prefix(op) for op in recent_openers}

    for _ in range(20):
        plan = sample_structure_plan(recent_openers=recent_openers)
        chosen_prefix = normalize_opener_prefix(plan.opener_text or "")
        assert chosen_prefix not in recent_prefixes


def test_banned_phrases_filter():
    """Validate strict enforcement of 11 canonical phrases, em dashes, exclamation mark limit, emoji limit."""
    # 1. Canonical corporate clichés
    for phrase in CANONICAL_BANNED_PHRASES:
        bad_text = f"Hello there, {phrase} for your review!"
        res = validate_banned_phrases(bad_text)
        assert res.is_valid is False
        assert phrase in res.banned_phrases_found

    # 2. Em dash violation
    em_text = "Thank you—we loved hosting your party."
    assert validate_banned_phrases(em_text).is_valid is False
    assert validate_banned_phrases(em_text).has_em_dash is True

    # 3. Exclamation mark limit (>1 not allowed)
    multi_exclaim = "Awesome! We loved your review!"
    res_exclaim = validate_banned_phrases(multi_exclaim)
    assert res_exclaim.is_valid is False
    assert res_exclaim.exclamation_count == 2

    # Single exclamation is valid
    single_exclaim = "Awesome, we loved your review!"
    assert validate_banned_phrases(single_exclaim).is_valid is True

    # 4. Emoji limit (>1 not allowed)
    multi_emoji = "Great food! 🍕🚀"
    res_emoji = validate_banned_phrases(multi_emoji)
    assert res_emoji.is_valid is False
    assert res_emoji.emoji_count == 2

    single_emoji = "Great food 🍕"
    assert validate_banned_phrases(single_emoji).is_valid is True


def test_similarity_gate_checks():
    """Validate 4-word prefix, 3-gram Jaccard, and cosine similarity rejection."""
    gate = SimilarityGate()
    past_replies = [
        "Thank you so much for choosing our practice today.",
        "We really appreciate you stopping by our store yesterday afternoon.",
    ]

    # 1. 4-word prefix conflict
    prefix_conflict = "Thank you so much for dropping by our clinic."
    res_p = gate.check(prefix_conflict, past_replies)
    assert res_p.is_duplicate is True
    assert res_p.exact_prefix_match is True

    # 2. High 3-gram Jaccard conflict
    jaccard_conflict = "We really appreciate you stopping by our store this afternoon."
    res_j = gate.check(jaccard_conflict, past_replies)
    assert res_j.is_duplicate is True
    assert res_j.max_jaccard_similarity > 0.35

    # 3. Novel reply passes
    novel_reply = "Hearing that the espresso hit the spot completely brightened our morning."
    res_novel = gate.check(novel_reply, past_replies)
    assert res_novel.is_duplicate is False


def test_critic_heuristics():
    """Test Critic scoring logic and failure on banned phrases."""
    # Clean authentic reply passes
    clean = evaluate_critic_heuristics(
        review_text="Best tacos and margaritas in town!",
        reply_text="Hi Mark, so glad you enjoyed the tacos and margaritas tonight. See you again soon!",
    )
    assert clean.passed is True
    assert clean.overall_score >= 8.0

    # Reply with banned phrase fails safety
    dirty = evaluate_critic_heuristics(
        review_text="Good food",
        reply_text="Dear valued customer, your feedback is important to us.",
    )
    assert dirty.passed is False
    assert dirty.score_safe < 8


def test_end_to_end_human_likeness_pipeline():
    """Test full pipeline loop including hold routing and retry limits."""
    provider = MockLLMProvider()

    # 1. Clean review passes pipeline
    cls_clean = provider.classify("Delicious wood-fired pizza and great drinks!", 5)
    res_success = run_human_likeness_pipeline(
        provider=provider,
        classification=cls_clean,
        reviewer_name="Sarah",
        star_rating=5,
        review_text="Delicious wood-fired pizza and great drinks!",
        business_name="Austin Pizza Co",
    )
    assert res_success.success is True
    assert res_success.routed_to_hold is False
    assert len(res_success.reply_text) > 0

    # 2. Immediate hold on risk reviews
    cls_hazard = provider.classify("Food poisoning sent me to hospital!", 1)
    res_hazard = run_human_likeness_pipeline(
        provider=provider,
        classification=cls_hazard,
        reviewer_name="Bob",
        star_rating=1,
        review_text="Food poisoning sent me to hospital!",
    )
    assert res_hazard.success is False
    assert res_hazard.routed_to_hold is True
    assert "safety policy" in res_hazard.hold_reason


# ==============================================================================
# 5. Cold-Start Generator Tests
# ==============================================================================

def test_generate_cold_start_samples():
    """Verify generation of 12 distinct cold-start preview samples covering C1-C12."""
    samples = generate_cold_start_samples(
        business_name="Austin Bistro",
        business_type="Bistro",
        voice_tone="warm, authentic",
    )

    assert len(samples) == 12

    case_codes = [s.case_code for s in samples]
    expected_codes = [f"C{i}" for i in range(1, 13)]
    assert case_codes == expected_codes

    # Verify each sample passes banned phrases audit
    for s in samples:
        banned_res = validate_banned_phrases(s.reply_text)
        assert banned_res.is_valid is True, f"Sample {s.case_code} violated banned phrases: {banned_res.violations}"
        assert len(s.reply_text) > 0
        assert len(s.rationale) > 0


# ==============================================================================
# 6. Versioned Prompts Tests
# ==============================================================================

def test_versioned_prompts_loaded():
    """Ensure all versioned prompt files exist and load properly."""
    for prompt_name in [CLASSIFIER_PROMPT_V1, GENERATOR_PROMPT_V1, CRITIC_PROMPT_V1, QA_PROMPT_V1]:
        content = load_prompt(prompt_name)
        assert len(content) > 100
        assert "Prompt:" in content or "Target Models:" in content
