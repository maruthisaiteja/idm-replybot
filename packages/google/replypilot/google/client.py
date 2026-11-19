"""Google client interface and mock implementation."""
from typing import Any, Dict, List, Optional
import os


class GoogleClient:
    """Interface for Google Business Profile API client."""

    def __init__(self, provider: Optional[str] = None):
        self.provider = provider or os.getenv("GOOGLE_PROVIDER", "mock")

    def fetch_reviews(self, account_id: str, location_id: str) -> List[Dict[str, Any]]:
        """Fetch reviews for a given account and location."""
        return [
            {
                "reviewId": "mock-review-1",
                "reviewer": {"displayName": "Sarah Connor"},
                "starRating": "FIVE",
                "comment": "Outstanding service and quick response time!",
                "createTime": "2026-11-19T00:00:00Z",
            }
        ]

    def publish_reply(
        self, account_id: str, location_id: str, review_id: str, reply_text: str
    ) -> Dict[str, Any]:
        """Publish a reply to a review."""
        return {
            "comment": reply_text,
            "updateTime": "2026-11-19T00:05:00Z",
        }


def get_google_client() -> GoogleClient:
    """Factory function returning the configured GoogleClient."""
    provider = os.getenv("GOOGLE_PROVIDER", "mock")
    return GoogleClient(provider=provider)
