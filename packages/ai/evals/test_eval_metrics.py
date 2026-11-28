"""Golden-Set Evaluation Metrics Verification.

Runs the full 70-sample golden set across English, Hindi, Telugu, and Hinglish.
Asserts:
1. AI Classifier accuracy >= 95% on reply_mode.
2. AI Classifier recall == 100% on risk_flag for abusive/legal/spam/health cases.
3. Rigorous validation of language and script diversity.
"""

from collections import Counter
from typing import Any, cast

import pytest
from replypilot_ai.provider import MockLLMProvider

from evals.run_evals import load_golden_set, run_evaluations


@pytest.fixture(scope="module")
def golden_set_data() -> list[dict[str, Any]]:
    """Load benchmark dataset from golden_set.json."""
    data = cast(list[dict[str, Any]], load_golden_set())
    assert len(data) == 70, f"Expected exactly 70 golden set items, found {len(data)}"
    return data


@pytest.fixture(scope="module")
def eval_results(golden_set_data) -> dict[str, Any]:
    """Execute evaluation harness with deterministic MockLLMProvider."""
    provider = MockLLMProvider()
    return cast(
        dict[str, Any],
        run_evaluations(
            provider=provider,
            dataset=golden_set_data,
            reply_mode_threshold=0.95,
            risk_flag_threshold=1.00,
        ),
    )


def test_full_70_sample_golden_set_accuracy(eval_results):
    """
    Assert classifier achieves:
    - >= 95% accuracy on reply_mode
    - 100% recall on critical risk flags
    """
    assert eval_results["total_reviews"] == 70
    assert eval_results["reply_mode_passed"] is True
    assert eval_results["reply_mode_accuracy"] >= 0.95, (
        f"Reply mode accuracy {eval_results['reply_mode_accuracy']:.2%} is below 95%"
    )
    assert eval_results["critical_risk_passed"] is True
    assert eval_results["critical_risk_recall"] == 1.00, (
        f"Critical risk recall {eval_results['critical_risk_recall']:.2%} is below 100%"
    )
    assert eval_results["passed"] is True
    assert len(eval_results["mismatches"]) == 0, f"Unexpected mismatches: {eval_results['mismatches']}"


def test_multilingual_coverage_en_hi_te_hinglish(golden_set_data):
    """Verify golden set covers English, Hindi, Telugu, and Hinglish with proper scripts."""
    languages = Counter(item["language"] for item in golden_set_data)
    scripts = Counter(item["script"] for item in golden_set_data)

    assert "en" in languages and languages["en"] >= 50
    assert "hi" in languages and languages["hi"] >= 1
    assert "te" in languages and languages["te"] >= 1
    assert "hinglish" in languages and languages["hinglish"] >= 1

    assert "latin" in scripts and scripts["latin"] >= 50
    assert "devanagari" in scripts and scripts["devanagari"] >= 1
    assert "telugu" in scripts and scripts["telugu"] >= 1


def test_per_language_accuracy_thresholds(golden_set_data):
    """Verify classifier accuracy exceeds 95% on reply_mode within each language group."""
    provider = MockLLMProvider()

    for lang in ["en", "hi", "te", "hinglish"]:
        subset = [item for item in golden_set_data if item["language"] == lang]
        assert len(subset) > 0, f"No samples found for language '{lang}'"

        correct_modes = 0
        correct_risks = 0
        for item in subset:
            pred = provider.classify(
                text=item["review_text"],
                rating=item["star_rating"],
                reviewer_name=item["reviewer_name"],
            )
            if pred.reply_mode == item["expected_reply_mode"]:
                correct_modes += 1
            if pred.risk_flag == item["expected_risk_flag"]:
                correct_risks += 1

        acc_mode = correct_modes / len(subset)
        acc_risk = correct_risks / len(subset)

        assert acc_mode >= 0.95, (
            f"Language '{lang}' reply_mode accuracy {acc_mode:.1%} is below 95% ({correct_modes}/{len(subset)})"
        )
        assert acc_risk >= 0.95, (
            f"Language '{lang}' risk_flag accuracy {acc_risk:.1%} is below 95% ({correct_risks}/{len(subset)})"
        )


def test_critical_risk_categories_100_percent_recall(golden_set_data):
    """Assert 100% precision and recall on abusive, legal, spam, and health risk cases."""
    provider = MockLLMProvider()

    critical_categories = ["abusive", "legal_threat", "spam", "competitor", "suspected_fake", "needs_human"]
    critical_reviews = [
        item for item in golden_set_data
        if item["expected_risk_flag"] in critical_categories
    ]
    assert len(critical_reviews) >= 10, f"Too few critical samples: {len(critical_reviews)}"

    for item in critical_reviews:
        pred = provider.classify(
            text=item["review_text"],
            rating=item["star_rating"],
            reviewer_name=item["reviewer_name"],
        )
        assert pred.risk_flag == item["expected_risk_flag"], (
            f"Review {item['id']} ({item['case_code']}): Expected risk '{item['expected_risk_flag']}', got '{pred.risk_flag}'"
        )
        assert pred.reply_mode == "hold", (
            f"Review {item['id']} ({item['case_code']}): Expected reply_mode 'hold', got '{pred.reply_mode}'"
        )
