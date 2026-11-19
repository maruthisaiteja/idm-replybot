"""Similarity and novelty gate enforcing cosine, 3-gram Jaccard, and prefix diversity."""

import math
import re
from typing import Dict, List, Optional, Sequence
from replypilot_ai.schemas import SimilarityCheckResult
from replypilot_ai.similarity import (
    COSINE_SIMILARITY_THRESHOLD,
    JACCARD_3GRAM_THRESHOLD,
    PREFIX_WORD_COUNT,
    calculate_cosine_similarity,
    calculate_jaccard_similarity,
    has_identical_prefix,
    tokenize_words,
)


def compute_bow_vector(text: str, vocab: Dict[str, int]) -> List[float]:
    """Compute term-frequency bag-of-words vector over vocabulary."""
    tokens = tokenize_words(text)
    vec = [0.0] * len(vocab)
    for t in tokens:
        if t in vocab:
            vec[vocab[t]] += 1.0
    return vec


def compute_text_cosine_similarity(text_a: str, text_b: str) -> float:
    """Compute word-level cosine similarity between two texts without external dependencies."""
    tokens_a = tokenize_words(text_a)
    tokens_b = tokenize_words(text_b)
    if not tokens_a or not tokens_b:
        return 0.0

    all_words = sorted(set(tokens_a + tokens_b))
    vocab = {word: idx for idx, word in enumerate(all_words)}

    vec_a = compute_bow_vector(text_a, vocab)
    vec_b = compute_bow_vector(text_b, vocab)

    return calculate_cosine_similarity(vec_a, vec_b)


class SimilarityGate:
    """
    Validates that a proposed reply is novel compared to the tenant's last 50 replies.
    Rejects if:
    1. First 4 words match any recent reply
    2. 3-gram Jaccard similarity > 0.35
    3. Cosine similarity > 0.86
    """

    def __init__(
        self,
        cosine_threshold: float = COSINE_SIMILARITY_THRESHOLD,
        jaccard_threshold: float = JACCARD_3GRAM_THRESHOLD,
        prefix_word_count: int = PREFIX_WORD_COUNT,
    ):
        self.cosine_threshold = cosine_threshold
        self.jaccard_threshold = jaccard_threshold
        self.prefix_word_count = prefix_word_count

    def check(
        self,
        candidate_reply: str,
        past_replies: Sequence[str],
        candidate_embedding: Optional[Sequence[float]] = None,
        past_embeddings: Optional[Sequence[Sequence[float]]] = None,
    ) -> SimilarityCheckResult:
        """
        Evaluate candidate reply against up to 50 past replies.
        Returns SimilarityCheckResult indicating if duplicate and reasons why.
        """
        recent = list(past_replies)[-100:]
        recent_embeddings = list(past_embeddings)[-100:] if past_embeddings else None

        max_jaccard = 0.0
        max_cosine = 0.0
        prefix_conflict = False
        rejection_reasons: List[str] = []
        conflicting_index: Optional[int] = None

        for idx, past in enumerate(recent):
            # 1. 4-word prefix check
            if has_identical_prefix(candidate_reply, past, self.prefix_word_count):
                prefix_conflict = True
                conflicting_index = idx
                rejection_reasons.append(
                    f"First {self.prefix_word_count} words identical to reply #{idx}: '{past[:30]}...'"
                )

            # 2. 3-gram Jaccard check
            jaccard = calculate_jaccard_similarity(candidate_reply, past, n=3)
            if jaccard > max_jaccard:
                max_jaccard = jaccard
                if jaccard >= self.jaccard_threshold:
                    conflicting_index = idx
                    rejection_reasons.append(
                        f"3-gram Jaccard similarity ({jaccard:.2f}) exceeds threshold ({self.jaccard_threshold:.2f}) with reply #{idx}"
                    )

            # 3. Cosine similarity check
            if candidate_embedding and recent_embeddings and idx < len(recent_embeddings):
                cos = calculate_cosine_similarity(candidate_embedding, recent_embeddings[idx])
            else:
                cos = compute_text_cosine_similarity(candidate_reply, past)

            if cos > max_cosine:
                max_cosine = cos
                if cos >= self.cosine_threshold:
                    conflicting_index = idx
                    rejection_reasons.append(
                        f"Cosine similarity ({cos:.2f}) exceeds threshold ({self.cosine_threshold:.2f}) with reply #{idx}"
                    )

        is_duplicate = (
            prefix_conflict
            or (max_jaccard >= self.jaccard_threshold)
            or (max_cosine >= self.cosine_threshold)
        )

        return SimilarityCheckResult(
            is_duplicate=is_duplicate,
            max_cosine_similarity=max_cosine,
            max_jaccard_similarity=max_jaccard,
            exact_prefix_match=prefix_conflict,
            conflicting_reply_id=str(conflicting_index) if conflicting_index is not None else None,
            details="; ".join(rejection_reasons) if rejection_reasons else "Novelty audit passed.",
        )
