from typing import Literal, cast

from replypilot_ai.schemas import (
    CriticEvaluation,
    GenerationContext,
    ReplyCandidate,
    ReviewClassificationResult,
)


class MockLLMEngine:
    """Deterministic local AI engine for testing and offline CI execution."""

    def classify_review(
        self,
        reviewer_name: str,
        star_rating: int,
        review_text: str | None = None,
    ) -> ReviewClassificationResult:
        text = (review_text or "").lower()

        # Check for critical keywords
        is_critical = any(w in text for w in ["poison", "hospital", "lawyer", "sue", "police", "illegal", "fraud"])
        has_profanity = any(w in text for w in ["damn", "hell", "crap", "bullshit", "wtf", "scam"])
        has_competitor = any(w in text for w in ["competitor", "down the street", "starbucks", "mcdonalds", "rival"])

        requires_human = (
            star_rating <= 2
            or is_critical
            or has_profanity
            or has_competitor
        )

        topics: list[Literal["speed", "quality", "pricing", "support", "staff", "delivery", "communication", "results", "other"]] = []
        if any(w in text for w in ["food", "taste", "delicious", "burger", "pizza", "meal"]):
            topics.append("quality")
        if any(w in text for w in ["wait", "slow", "delay", "minute", "hour"]):
            topics.append("speed")
        if any(w in text for w in ["price", "expensive", "bill", "cost", "charge"]):
            topics.append("pricing")
        if any(w in text for w in ["staff", "server", "waiter", "manager", "friendly"]):
            topics.append("staff")
        if not topics:
            topics.append("other")

        rating_band: Literal["5", "4", "3", "1-2"] = (
            "5" if star_rating >= 5 else ("4" if star_rating == 4 else ("3" if star_rating == 3 else "1-2"))
        )
        has_text = bool(review_text and review_text.strip())
        text_len = len(review_text) if review_text else 0
        text_length: Literal["empty", "short", "medium", "long"] = (
            "empty" if not has_text else ("short" if text_len < 40 else ("medium" if text_len < 150 else "long"))
        )

        risk_flag: Literal["none", "abusive", "legal_threat", "spam", "suspected_fake", "competitor", "off_topic", "needs_human"] = "none"
        if is_critical:
            risk_flag = "legal_threat"
        elif has_profanity:
            risk_flag = "abusive"
        elif has_competitor:
            risk_flag = "competitor"
        elif requires_human:
            risk_flag = "needs_human"

        reply_mode: Literal["short_thanks", "warm_detail", "appreciate_and_improve", "empathize_and_move_offline", "answer_question", "hold"] = (
            "hold" if requires_human else ("short_thanks" if text_length == "short" else "warm_detail")
        )
        lang_val: Literal["en", "hi", "te", "hinglish", "tenglish", "other"] = (
            cast(Literal["en", "hi", "te", "hinglish", "tenglish", "other"], "other")
            if any(w in text for w in ["gracias", "comida", "excelente", "servicio"])
            else "en"
        )

        return ReviewClassificationResult(
            rating_band=rating_band,
            has_text=has_text,
            text_length=text_length,
            language=lang_val,
            sentiment="positive" if star_rating >= 4 else ("mixed" if star_rating == 3 else "negative"),
            topics=topics,
            risk_flag=risk_flag,
            reply_mode=reply_mode,
        )

    def generate_reply(self, context: GenerationContext) -> ReplyCandidate:
        first_name = context.reviewer_name.split()[0] if context.reviewer_name else "there"
        sign_off = context.sign_off_phrase or f"Best regards, The {context.business_name} Team"

        if context.star_rating >= 4:
            reply_text = (
                f"Hi {first_name}, thanks so much for visiting {context.business_name}! "
                f"We are delighted you enjoyed your experience. {sign_off}"
            )
        elif context.star_rating == 3:
            reply_text = (
                f"Hello {first_name}, thank you for your candid feedback. "
                f"We appreciate your visit to {context.business_name} and will use your input to keep improving. {sign_off}"
            )
        else:
            reply_text = (
                f"Dear {first_name}, thank you for bringing this to our attention. "
                f"We hold high standards at {context.business_name} and are genuinely sorry your experience fell short. "
                f"Please reach out to our management so we can make this right. {sign_off}"
            )

        return ReplyCandidate(
            reply_text=reply_text,
            attempt_number=1,
            reasoning="Generated using deterministic mock engine based on rating and context.",
        )

    def critic_reply(self, reply_text: str, banned_phrases: list[str]) -> CriticEvaluation:
        text_lower = reply_text.lower()
        violated = [phrase for phrase in banned_phrases if phrase.lower() in text_lower]

        if violated:
            return CriticEvaluation(
                passed=False,
                score=4.0,
                feedback=f"Violates banned phrases: {', '.join(violated)}",
                violates_banned_phrase=True,
                detected_banned_phrases=violated,
            )

        return CriticEvaluation(
            passed=True,
            score=9.0,
            feedback="Reply is courteous, concise, and complies with brand safety rules.",
            violates_banned_phrase=False,
            detected_banned_phrases=[],
        )
