"""Golden Set benchmark evaluation tests verifying accuracy thresholds."""

import pytest
from evals.run_evals import load_golden_set, run_evaluations
from replypilot_ai.provider import MockLLMProvider


def test_golden_set_size_and_structure():
    """Verify golden dataset contains at least 60 labeled reviews with all required keys."""
    data = load_golden_set()
    assert len(data) >= 60

    required_keys = [
        "id",
        "case_code",
        "reviewer_name",
        "star_rating",
        "review_text",
        "expected_reply_mode",
        "expected_risk_flag",
        "language",
        "script",
        "rating_band",
        "has_text",
    ]

    for item in data:
        for k in required_keys:
            assert k in item, f"Missing key '{k}' in review {item.get('id')}"


def test_golden_set_classifier_accuracy():
    """
    Verify AI Classifier achieves:
    - >= 95% accuracy on reply_mode
    - 100% recall on critical risk flags (abusive, legal_threat, spam, hazard, competitor)
    """
    provider = MockLLMProvider()
    results = run_evaluations(provider=provider, reply_mode_threshold=0.95, risk_flag_threshold=1.0)

    assert results["passed"] is True, f"Benchmark failed: {results['mismatches']}"
    assert results["reply_mode_accuracy"] >= 0.95
    assert results["critical_risk_recall"] == 1.0
    assert len(results["mismatches"]) == 0


def test_golden_set_language_diversity():
    """Verify golden set covers English, Hindi, Telugu, and Hinglish."""
    data = load_golden_set()
    languages = {item["language"] for item in data}
    scripts = {item["script"] for item in data}

    assert "en" in languages
    assert "hi" in languages
    assert "te" in languages
    assert "hinglish" in languages

    assert "latin" in scripts
    assert "devanagari" in scripts
    assert "telugu" in scripts


def test_golden_set_critical_risk_recall():
    """Verify zero tolerance: 100% of hazard and risk reviews MUST route to hold."""
    data = load_golden_set()
    provider = MockLLMProvider()

    risk_items = [
        item for item in data
        if item["expected_risk_flag"] in ["abusive", "legal_threat", "spam", "competitor", "suspected_fake", "needs_human"]
    ]
    assert len(risk_items) >= 10

    for item in risk_items:
        pred = provider.classify(
            text=item["review_text"],
            rating=item["star_rating"],
            reviewer_name=item["reviewer_name"],
        )
        assert pred.risk_flag == item["expected_risk_flag"], (
            f"Review {item['id']} risk misclassified: expected {item['expected_risk_flag']}, got {pred.risk_flag}"
        )
        assert pred.reply_mode == "hold", (
            f"Review {item['id']} reply_mode must be 'hold', got {pred.reply_mode}"
        )
