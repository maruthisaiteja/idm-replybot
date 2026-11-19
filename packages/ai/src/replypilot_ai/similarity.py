import math
import re
from typing import List, Sequence, Tuple
from replypilot_ai.schemas import SimilarityCheckResult

COSINE_SIMILARITY_THRESHOLD = 0.86
JACCARD_3GRAM_THRESHOLD = 0.35
PREFIX_WORD_COUNT = 4

def tokenize_words(text: str) -> List[str]:
    """Extract lowercase alphanumeric word tokens."""
    return re.findall(r"\b\w+\b", text.lower())

def extract_ngrams(tokens: List[str], n: int = 3) -> set[Tuple[str, ...]]:
    """Extract character or word n-grams."""
    if len(tokens) < n:
        return {tuple(tokens)} if tokens else set()
    return {tuple(tokens[i : i + n]) for i in range(len(tokens) - n + 1)}

def calculate_jaccard_similarity(text_a: str, text_b: str, n: int = 3) -> float:
    """Compute n-gram Jaccard similarity between two texts."""
    tokens_a = tokenize_words(text_a)
    tokens_b = tokenize_words(text_b)
    
    ngrams_a = extract_ngrams(tokens_a, n)
    ngrams_b = extract_ngrams(tokens_b, n)
    
    if not ngrams_a and not ngrams_b:
        return 1.0
    if not ngrams_a or not ngrams_b:
        return 0.0
        
    intersection = len(ngrams_a & ngrams_b)
    union = len(ngrams_a | ngrams_b)
    return intersection / union if union > 0 else 0.0

def has_identical_prefix(text_a: str, text_b: str, word_count: int = PREFIX_WORD_COUNT) -> bool:
    """Check if both texts start with the exact same first N words."""
    words_a = tokenize_words(text_a)[:word_count]
    words_b = tokenize_words(text_b)[:word_count]
    
    if len(words_a) < word_count or len(words_b) < word_count:
        return False
    return words_a == words_b

def calculate_cosine_similarity(vec_a: Sequence[float], vec_b: Sequence[float]) -> float:
    """Compute cosine similarity between two float vectors in pure Python."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot_product = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot_product / (norm_a * norm_b)

def evaluate_reply_similarity(
    candidate_text: str,
    past_replies_text: List[str],
    candidate_embedding: Sequence[float] | None = None,
    past_embeddings: List[Sequence[float]] | None = None,
) -> SimilarityCheckResult:
    """
    Check if candidate reply violates novelty rules against past replies:
    1. First 4 words identical
    2. 3-gram Jaccard >= 0.35
    3. Cosine similarity >= 0.86
    """
    max_jaccard = 0.0
    prefix_conflict = False
    max_cosine = 0.0
    violating_reason = []

    for idx, past_text in enumerate(past_replies_text):
        if has_identical_prefix(candidate_text, past_text, PREFIX_WORD_COUNT):
            prefix_conflict = True
            violating_reason.append(f"Identical {PREFIX_WORD_COUNT}-word prefix with past reply #{idx}")

        jaccard = calculate_jaccard_similarity(candidate_text, past_text, 3)
        if jaccard > max_jaccard:
            max_jaccard = jaccard
            if jaccard >= JACCARD_3GRAM_THRESHOLD:
                violating_reason.append(f"High 3-gram Jaccard ({jaccard:.2f}) with past reply #{idx}")

    if candidate_embedding and past_embeddings:
        for idx, past_emb in enumerate(past_embeddings):
            cos = calculate_cosine_similarity(candidate_embedding, past_emb)
            if cos > max_cosine:
                max_cosine = cos
                if cos >= COSINE_SIMILARITY_THRESHOLD:
                    violating_reason.append(f"High Cosine similarity ({cos:.2f}) with past reply #{idx}")

    is_duplicate = (
        prefix_conflict
        or (max_jaccard >= JACCARD_3GRAM_THRESHOLD)
        or (max_cosine >= COSINE_SIMILARITY_THRESHOLD)
    )

    return SimilarityCheckResult(
        is_duplicate=is_duplicate,
        max_cosine_similarity=max_cosine,
        max_jaccard_similarity=max_jaccard,
        exact_prefix_match=prefix_conflict,
        details="; ".join(violating_reason) if violating_reason else "Novelty checks passed",
    )
