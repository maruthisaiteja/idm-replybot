"""AI engine interface and mock implementation."""
from typing import Any, Dict, Optional
import os


class AIEngine:
    """Core AI engine for review classification, reply generation, and critique."""

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
        self.model_classify = os.getenv("MODEL_CLASSIFY", "claude-3-5-haiku-20241022")
        self.model_generate = os.getenv("MODEL_GENERATE", "claude-3-5-sonnet-20241022")
        self.model_critic = os.getenv("MODEL_CRITIC", "claude-3-5-sonnet-20241022")

    def classify_review(self, review_text: str, star_rating: int) -> Dict[str, Any]:
        """Classify review sentiment and detect key issues."""
        sentiment = "positive" if star_rating >= 4 else ("neutral" if star_rating == 3 else "negative")
        return {
            "sentiment": sentiment,
            "urgency": "high" if star_rating <= 2 else "normal",
            "categories": ["customer_service", "experience"],
            "requires_escalation": star_rating <= 2,
        }

    def generate_reply(
        self,
        reviewer_name: str,
        review_text: str,
        star_rating: int,
        business_name: str = "Our Business",
    ) -> str:
        """Generate a personalized, brand-aligned response."""
        first_name = reviewer_name.split()[0] if reviewer_name else "there"
        if star_rating >= 4:
            return (
                f"Hi {first_name}, thank you so much for the wonderful feedback! "
                f"The entire team at {business_name} truly appreciates your support and look forward to serving you again."
            )
        return (
            f"Hi {first_name}, thank you for taking the time to share your feedback. "
            f"We hold ourselves to high standards at {business_name} and regret that we fell short during your visit. "
            f"Please reach out directly so we can make things right."
        )

    def critique_reply(self, review_text: str, generated_reply: str) -> Dict[str, Any]:
        """Evaluate generated reply for quality, similarity, and hallucination."""
        return {
            "approved": True,
            "hallucination_score": 0.02,
            "similarity_score": 0.12,
            "critique_notes": "Reply is empathetic, original, and addresses user feedback.",
        }


def get_ai_engine() -> AIEngine:
    """Factory function returning configured AIEngine."""
    return AIEngine()
