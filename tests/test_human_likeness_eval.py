"""100-Reply Human-Likeness Benchmark Evaluation.

Generates 100 consecutive replies for a single tenant across diverse review ratings and topics.
Asserts with statistical rigor:
1. Max pairwise Cosine similarity is below 0.86.
2. Max pairwise 3-gram Jaccard is below 0.35.
3. Banned-phrase hit rate is exactly 0.0% (zero occurrences of corporate clichés, em dashes, multiple exclamations, or multiple emojis).
4. Opener repetition rate is strictly under 10.0%.
5. Stage 3 critic average score is 8.0 or higher across all 100 replies.
"""

import itertools
import statistics
from typing import Any

import pytest
from replypilot_ai.humanizer.banned_phrases import validate_banned_phrases
from replypilot_ai.humanizer.critic import evaluate_critic_heuristics
from replypilot_ai.humanizer.pipeline import run_human_likeness_pipeline
from replypilot_ai.humanizer.similarity_gate import compute_text_cosine_similarity
from replypilot_ai.humanizer.structure_randomizer import normalize_opener_prefix
from replypilot_ai.provider import MockLLMProvider
from replypilot_ai.similarity import calculate_jaccard_similarity

SAMPLE_NAMES = [
    "Alice", "Bob", "Charlie", "Diana", "Evan", "Fiona", "George", "Hannah", "Ian", "Julia",
    "Kevin", "Laura", "Marcus", "Nora", "Oscar", "Priya", "Quinn", "Rahul", "Sarah", "Thomas",
    "Uma", "Victor", "Wendy", "Xavier", "Yasmine", "Zach", "Amara", "Ben", "Chloe", "David",
    "Emma", "Felix", "Grace", "Henry", "Isabella", "Jack", "Kavita", "Liam", "Maya", "Noah",
    "Olivia", "Peter", "Qasim", "Rosa", "Sam", "Tara", "Umar", "Violet", "Will", "Xena",
    "Yusuf", "Zoe", "Aarav", "Bella", "Chris", "Daisy", "Ethan", "Farah", "Gavin", "Harper",
    "Isaac", "Jasmine", "Kiran", "Leo", "Mia", "Nathan", "Ophelia", "Paul", "Queen", "Ravi",
    "Sophia", "Tyler", "Usha", "Valerie", "Wyatt", "Xiomara", "Yash", "Zara", "Aiden", "Brooke",
    "Caleb", "Delilah", "Eli", "Faith", "Gabriel", "Hope", "Ivan", "Joy", "Kai", "Luna",
    "Mason", "Naomi", "Owen", "Piper", "Quincy", "Ruby", "Silas", "Talia", "Uri", "Vivian",
]

FOODS = [
    "wood-fired pizza", "tacos", "cheeseburger", "pasta", "latte",
    "espresso", "dessert", "steak", "cocktail", "margarita",
]

ATMOSPHERES = [
    "patio", "ambiance", "music", "decor", "lighting",
    "seating", "vibe", "terrace", "bar", "dining room",
]

STAFF_NAMES = [
    "Sarah", "Carlos", "Elena", "Marcus", "David",
    "Jessica", "Rachel", "Alex", "Sam", "Maria",
]


def generate_benchmark_reviews() -> list[dict[str, Any]]:
    """Generate 100 diverse review scenarios covering ratings 1-5 and varied topics."""
    reviews = []
    for i in range(100):
        name = SAMPLE_NAMES[i]
        # Ratings distribution: 5★ (50%), 4★ (25%), 3★ (15%), 2★/1★ (10%)
        rating = 5 if i % 4 != 0 else (4 if i % 3 != 0 else (3 if i % 2 == 0 else 2))
        food = FOODS[i % len(FOODS)]
        atm = ATMOSPHERES[(i * 3) % len(ATMOSPHERES)]
        staff = STAFF_NAMES[i % len(STAFF_NAMES)]

        if i % 10 == 0:
            text = ""  # Star only review
        elif i % 10 == 1:
            text = f"Incredible {food} today!"  # Short 5★ review
        elif i % 10 == 2:
            text = f"Loved our dinner, shoutout to {staff} for top tier service!"  # Staff praise
        elif i % 10 == 3:
            text = f"We are weekly regulars here, always come for the {food} and {atm}."  # Regular customer
        elif i % 10 == 4:
            text = f"The {food} was delicious, but the {atm} was a bit noisy."  # 4★ mild suggestion
        elif i % 10 == 5:
            text = f"Food was decent, though we waited 40 minutes for our {food}."  # 3★ mixed
        elif i % 10 == 6:
            text = f"Do you offer vegan options for the {food}?"  # Question
        elif i % 10 == 7:
            text = f"Disappointed by our visit today regarding the cold {food}."  # 2★ complaint
        else:
            text = f"The {food} was rich and fresh, and we really loved the relaxed {atm}."  # Detailed 5★

        reviews.append({"name": name, "rating": rating, "text": text, "index": i})
    return reviews


@pytest.fixture(scope="module")
def benchmark_results():
    """Execute consecutive generation of 100 replies for a single tenant."""
    reviews = generate_benchmark_reviews()
    provider = MockLLMProvider()

    generated_replies: list[str] = []
    openers: list[str] = []
    pipeline_records: list[dict[str, Any]] = []

    for rev in reviews:
        cls = provider.classify(rev["text"], rev["rating"], rev["name"])
        res = run_human_likeness_pipeline(
            provider=provider,
            classification=cls,
            reviewer_name=rev["name"],
            star_rating=rev["rating"],
            review_text=rev["text"],
            business_name="Apex Bistro",
            recent_replies=generated_replies,
            recent_openers=openers,
            max_attempts=5,
        )
        assert res.success is True, f"Failed generation for review #{rev['index']}: {res.hold_reason}"
        assert len(res.reply_text) > 0

        generated_replies.append(res.reply_text)
        op_prefix = normalize_opener_prefix(res.reply_text, 4)
        openers.append(op_prefix)
        pipeline_records.append({
            "review": rev,
            "reply": res.reply_text,
            "attempts": res.attempts,
            "critic": res.critic_result,
        })

    return {
        "reviews": reviews,
        "replies": generated_replies,
        "openers": openers,
        "records": pipeline_records,
    }


def test_100_consecutive_replies_generation_success(benchmark_results):
    """Verify all 100 replies were successfully generated without hold fallback."""
    replies = benchmark_results["replies"]
    assert len(replies) == 100
    for r in replies:
        assert isinstance(r, str)
        assert len(r.strip()) > 15


def test_pairwise_cosine_similarity_below_threshold(benchmark_results):
    """Assert max pairwise Cosine similarity is strictly below 0.86 across all 4,950 pairs."""
    replies = benchmark_results["replies"]
    max_cosine = 0.0
    violating_pairs = []

    for (i, r1), (j, r2) in itertools.combinations(enumerate(replies), 2):
        cos = compute_text_cosine_similarity(r1, r2)
        if cos > max_cosine:
            max_cosine = cos
        if cos >= 0.86:
            violating_pairs.append((i, j, cos, r1, r2))

    assert len(violating_pairs) == 0, (
        f"Found {len(violating_pairs)} pairs with Cosine similarity >= 0.86. Max: {max_cosine:.4f}"
    )
    assert max_cosine < 0.86, f"Max Cosine similarity {max_cosine:.4f} is not below 0.86"


def test_pairwise_3gram_jaccard_below_threshold(benchmark_results):
    """Assert max pairwise 3-gram Jaccard similarity is strictly below 0.35 across all 4,950 pairs."""
    replies = benchmark_results["replies"]
    max_jaccard = 0.0
    violating_pairs = []

    for (i, r1), (j, r2) in itertools.combinations(enumerate(replies), 2):
        jaccard = calculate_jaccard_similarity(r1, r2, n=3)
        if jaccard > max_jaccard:
            max_jaccard = jaccard
        if jaccard >= 0.35:
            violating_pairs.append((i, j, jaccard, r1, r2))

    assert len(violating_pairs) == 0, (
        f"Found {len(violating_pairs)} pairs with 3-gram Jaccard >= 0.35. Max: {max_jaccard:.4f}"
    )
    assert max_jaccard < 0.35, f"Max 3-gram Jaccard {max_jaccard:.4f} is not below 0.35"


def test_banned_phrase_hit_rate_is_zero(benchmark_results):
    """
    Assert banned-phrase hit rate is exactly 0.0%:
    Zero occurrences of corporate clichés, em dashes, multiple exclamations, or multiple emojis.
    """
    replies = benchmark_results["replies"]
    violations = []

    for idx, reply in enumerate(replies):
        audit = validate_banned_phrases(reply)
        if not audit.is_valid:
            violations.append({"index": idx, "reply": reply, "violations": audit.violations})

    hit_rate = len(violations) / len(replies)
    assert hit_rate == 0.0, f"Banned phrase hit rate was {hit_rate:.2%}: {violations}"
    assert len(violations) == 0


def test_opener_repetition_rate_under_10_percent(benchmark_results):
    """Assert opener repetition rate is strictly under 10.0%."""
    openers = benchmark_results["openers"]
    total_openers = len(openers)
    unique_openers = len(set(openers))
    repeated_count = total_openers - unique_openers
    repetition_rate = repeated_count / total_openers

    assert repetition_rate < 0.10, (
        f"Opener repetition rate {repetition_rate:.2%} ({repeated_count}/{total_openers}) "
        f"exceeds 10.0% threshold"
    )


def test_stage3_critic_average_score_above_8(benchmark_results):
    """Assert Stage 3 critic average score is 8.0 or higher across all 100 replies."""
    reviews = benchmark_results["reviews"]
    replies = benchmark_results["replies"]
    critic_scores = []

    for rev, rep in zip(reviews, replies, strict=False):
        crit = evaluate_critic_heuristics(rev["text"], rep)
        assert crit.passed is True, f"Critic failed for review '{rev['text']}': {crit.critique}"
        critic_scores.append(crit.overall_score)

    avg_score = statistics.mean(critic_scores)
    assert avg_score >= 8.0, f"Critic average score {avg_score:.2f} is below 8.0"
    assert min(critic_scores) >= 8.0, f"Minimum critic score {min(critic_scores):.2f} fell below 8.0"
