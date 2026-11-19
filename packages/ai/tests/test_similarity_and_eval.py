import pytest
from replypilot_ai import (
    evaluate_reply_similarity,
    calculate_cosine_similarity,
    calculate_jaccard_similarity,
    has_identical_prefix,
    MockLLMEngine,
    GenerationContext,
    SentimentEnum,
    UrgencyEnum,
)

def test_has_identical_prefix():
    text1 = "Thank you so much for your visit today!"
    text2 = "Thank you so much for coming by yesterday."
    text3 = "We appreciate you stopping by today."

    assert has_identical_prefix(text1, text2, word_count=4) is True
    assert has_identical_prefix(text1, text3, word_count=4) is False

def test_jaccard_and_cosine():
    text1 = "Delicious coffee and great friendly barista service"
    text2 = "Delicious coffee and great friendly barista staff"
    sim = calculate_jaccard_similarity(text1, text2, n=3)
    assert sim > 0.4

    vec_a = [1.0, 0.0, 0.0]
    vec_b = [1.0, 0.0, 0.0]
    vec_c = [0.0, 1.0, 0.0]
    assert calculate_cosine_similarity(vec_a, vec_b) == pytest.approx(1.0)
    assert calculate_cosine_similarity(vec_a, vec_c) == pytest.approx(0.0)

def test_evaluate_reply_similarity():
    past = ["Thank you so much for choosing our dental practice!"]
    new_dup = "Thank you so much for visiting our clinic!"
    res_dup = evaluate_reply_similarity(new_dup, past)
    assert res_dup.is_duplicate is True
    assert res_dup.exact_prefix_match is True

    new_unique = "We loved meeting your family today, see you next month!"
    res_unique = evaluate_reply_similarity(new_unique, past)
    assert res_unique.is_duplicate is False

def test_mock_llm_engine():
    engine = MockLLMEngine()
    
    # Positive review classification
    c1 = engine.classify_review(
        reviewer_name="Sarah",
        star_rating=5,
        review_text="Best pizza in town!",
    )
    assert c1.sentiment == SentimentEnum.POSITIVE
    assert c1.urgency == UrgencyEnum.LOW
    assert c1.requires_human_review is False

    # Negative hazard review classification
    c7 = engine.classify_review(
        reviewer_name="Anthony",
        star_rating=1,
        review_text="Food poisoning and hospital visit! Calling my lawyer.",
    )
    assert c7.sentiment == SentimentEnum.NEGATIVE
    assert c7.urgency == UrgencyEnum.CRITICAL
    assert c7.requires_human_review is True

    # Generation
    ctx = GenerationContext(
        business_name="Austin Pizza Co",
        reviewer_name="Sarah Jenkins",
        star_rating=5,
    )
    reply = engine.generate_reply(ctx)
    assert "Austin Pizza Co" in reply.reply_text
    assert "Sarah" in reply.reply_text

    # Critic
    critic_fail = engine.critic_reply("Sorry for your loss", banned_phrases=["sorry for your loss"])
    assert critic_fail.passed is False
    assert critic_fail.violates_banned_phrase is True

    critic_pass = engine.critic_reply("We are thrilled you enjoyed it!", banned_phrases=["refund", "sorry"])
    assert critic_pass.passed is True
