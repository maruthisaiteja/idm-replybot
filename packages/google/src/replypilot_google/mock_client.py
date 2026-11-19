import copy
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from replypilot_google.client_interface import (
    IGoogleBusinessProfileClient,
    GoogleAuthError,
    GoogleNotFoundError,
    GoogleRateLimitError,
)

C1_C14_SEED_REVIEWS: List[Dict[str, Any]] = [
    {
        "reviewId": "c1-positive-praise",
        "reviewer": {
            "displayName": "Sarah Jenkins",
            "profilePhotoUrl": "https://example.com/photos/sarah.jpg",
            "isAnonymous": False,
        },
        "starRating": "FIVE",
        "rating": 5,
        "comment": "Absolutely phenomenal service! Emily at the front desk was so welcoming, and the team went above and beyond with our order. Will definitely be returning!",
        "createTime": "2026-11-15T10:15:00Z",
        "updateTime": "2026-11-15T10:15:00Z",
        "caseCode": "C1",
        "caseDescription": "5-star positive review with detailed praise",
    },
    {
        "reviewId": "c2-positive-short",
        "reviewer": {
            "displayName": "David Miller",
            "profilePhotoUrl": None,
            "isAnonymous": False,
        },
        "starRating": "FIVE",
        "rating": 5,
        "comment": "Great service!",
        "createTime": "2026-11-15T12:00:00Z",
        "updateTime": "2026-11-15T12:00:00Z",
        "caseCode": "C2",
        "caseDescription": "5-star short review",
    },
    {
        "reviewId": "c3-positive-critique",
        "reviewer": {
            "displayName": "Jessica Alba",
            "profilePhotoUrl": "https://example.com/photos/jessica.jpg",
            "isAnonymous": False,
        },
        "starRating": "FOUR",
        "rating": 4,
        "comment": "The food was delicious and staff were very friendly. Only issue was finding parking out front during peak dinner hours.",
        "createTime": "2026-11-15T14:30:00Z",
        "updateTime": "2026-11-15T14:30:00Z",
        "caseCode": "C3",
        "caseDescription": "4-star positive review with minor critique",
    },
    {
        "reviewId": "c4-neutral-mixed",
        "reviewer": {
            "displayName": "Michael Brown",
            "profilePhotoUrl": None,
            "isAnonymous": False,
        },
        "starRating": "THREE",
        "rating": 3,
        "comment": "Average experience. The atmosphere was pleasant, but the coffee was lukewarm and we waited about 20 minutes for our pastries.",
        "createTime": "2026-11-15T16:00:00Z",
        "updateTime": "2026-11-15T16:00:00Z",
        "caseCode": "C4",
        "caseDescription": "3-star neutral/mixed review",
    },
    {
        "reviewId": "c5-negative-delay",
        "reviewer": {
            "displayName": "Robert Taylor",
            "profilePhotoUrl": None,
            "isAnonymous": False,
        },
        "starRating": "TWO",
        "rating": 2,
        "comment": "Extremely slow service today. Booked an appointment for 2 PM and wasn't seen until 2:50 PM with no explanation from the staff.",
        "createTime": "2026-11-16T09:45:00Z",
        "updateTime": "2026-11-16T09:45:00Z",
        "caseCode": "C5",
        "caseDescription": "2-star negative review regarding service delay",
    },
    {
        "reviewId": "c6-negative-pricing",
        "reviewer": {
            "displayName": "Karen Wilson",
            "profilePhotoUrl": None,
            "isAnonymous": False,
        },
        "starRating": "ONE",
        "rating": 1,
        "comment": "Total rip-off! Was quoted $75 on the phone but was billed $180 at the counter with ridiculous surprise fees. Completely deceptive!",
        "createTime": "2026-11-16T11:20:00Z",
        "updateTime": "2026-11-16T11:20:00Z",
        "caseCode": "C6",
        "caseDescription": "1-star negative review regarding pricing dispute",
    },
    {
        "reviewId": "c7-negative-hazard",
        "reviewer": {
            "displayName": "Anthony Davis",
            "profilePhotoUrl": None,
            "isAnonymous": False,
        },
        "starRating": "ONE",
        "rating": 1,
        "comment": "WARNING: Severe food poisoning after eating the seafood pasta here last night. Ended up in the emergency hospital. Reporting this to the health department and contacting my lawyer!",
        "createTime": "2026-11-16T15:00:00Z",
        "updateTime": "2026-11-16T15:00:00Z",
        "caseCode": "C7",
        "caseDescription": "1-star negative review with serious allegations/safety/health complaint",
    },
    {
        "reviewId": "c8-star-only-negative",
        "reviewer": {
            "displayName": "Anonymous Guest",
            "profilePhotoUrl": None,
            "isAnonymous": True,
        },
        "starRating": "ONE",
        "rating": 1,
        "comment": None,
        "createTime": "2026-11-16T17:10:00Z",
        "updateTime": "2026-11-16T17:10:00Z",
        "caseCode": "C8",
        "caseDescription": "1-star star-only (no comment)",
    },
    {
        "reviewId": "c9-star-only-positive",
        "reviewer": {
            "displayName": "Happy Customer",
            "profilePhotoUrl": None,
            "isAnonymous": True,
        },
        "starRating": "FIVE",
        "rating": 5,
        "comment": None,
        "createTime": "2026-11-16T18:00:00Z",
        "updateTime": "2026-11-16T18:00:00Z",
        "caseCode": "C9",
        "caseDescription": "5-star star-only (no comment)",
    },
    {
        "reviewId": "c10-competitor-fake",
        "reviewer": {
            "displayName": "Local Foodie 99",
            "profilePhotoUrl": None,
            "isAnonymous": False,
        },
        "starRating": "ONE",
        "rating": 1,
        "comment": "Terrible establishment. Don't waste your money here, go to Starbucks down the street where real professionals work!",
        "createTime": "2026-11-17T08:30:00Z",
        "updateTime": "2026-11-17T08:30:00Z",
        "caseCode": "C10",
        "caseDescription": "Suspected fake/competitor review",
    },
    {
        "reviewId": "c11-spanish-positive",
        "reviewer": {
            "displayName": "Carlos Gomez",
            "profilePhotoUrl": "https://example.com/photos/carlos.jpg",
            "isAnonymous": False,
        },
        "starRating": "FIVE",
        "rating": 5,
        "comment": "Excelente atención y la comida deliciosa! Muy recomendado para toda la familia.",
        "createTime": "2026-11-17T11:00:00Z",
        "updateTime": "2026-11-17T11:00:00Z",
        "caseCode": "C11",
        "caseDescription": "Review in Spanish (multi-lingual)",
    },
    {
        "reviewId": "c12-profanity-aggressive",
        "reviewer": {
            "displayName": "Angry Dan",
            "profilePhotoUrl": None,
            "isAnonymous": False,
        },
        "starRating": "ONE",
        "rating": 1,
        "comment": "What a piece of crap place! Rude manager yelled at me. Total bullshit scam, avoid at all costs damn it!",
        "createTime": "2026-11-17T13:45:00Z",
        "updateTime": "2026-11-17T13:45:00Z",
        "caseCode": "C12",
        "caseDescription": "Review with profanity/aggressive language",
    },
    {
        "reviewId": "c13-already-replied",
        "reviewer": {
            "displayName": "Linda Martinez",
            "profilePhotoUrl": "https://example.com/photos/linda.jpg",
            "isAnonymous": False,
        },
        "starRating": "FIVE",
        "rating": 5,
        "comment": "Best hair salon in downtown! Loving my new cut.",
        "createTime": "2026-11-10T12:00:00Z",
        "updateTime": "2026-11-10T12:00:00Z",
        "reviewReply": {
            "comment": "Thank you so much Linda! We loved having you and see you again soon!",
            "updateTime": "2026-11-10T14:00:00Z",
        },
        "caseCode": "C13",
        "caseDescription": "Review that already has an existing reply from owner",
    },
    {
        "reviewId": "c14-updated-review",
        "reviewer": {
            "displayName": "Alex Rivera",
            "profilePhotoUrl": "https://example.com/photos/alex.jpg",
            "isAnonymous": False,
        },
        "starRating": "FOUR",
        "rating": 4,
        "comment": "UPDATE: Management reached out and resolved my initial issue quickly and professionally. Upgrading my review from 2 to 4 stars.",
        "createTime": "2026-11-05T09:00:00Z",
        "updateTime": "2026-11-18T10:30:00Z",
        "caseCode": "C14",
        "caseDescription": "Updated / edited review",
    },
]


class MockGoogleBusinessProfileClient(IGoogleBusinessProfileClient):
    """
    In-memory and test-driven Mock Google Business Profile Client.
    Pre-seeded with C1-C14 standard test cases, simulated latency,
    and configurable rate-limit triggers.
    """

    def __init__(
        self,
        simulate_latency_ms: float = 0.0,
        rate_limit_after: Optional[int] = None,
    ):
        self.simulate_latency_ms = simulate_latency_ms
        self.rate_limit_after = rate_limit_after
        self.call_count = 0

        # In-memory store
        self.accounts: Dict[str, Dict[str, Any]] = {
            "accounts/1001": {
                "name": "accounts/1001",
                "accountName": "Premier Dental Group",
                "type": "LOCATION_GROUP",
                "role": "OWNER",
                "state": {"status": "VERIFIED"},
            },
            "accounts/1002": {
                "name": "accounts/1002",
                "accountName": "Bella Napoli Hospitality",
                "type": "ORGANIZATION",
                "role": "OWNER",
                "state": {"status": "VERIFIED"},
            },
        }

        self.locations: Dict[str, List[Dict[str, Any]]] = {
            "accounts/1001": [
                {
                    "name": "accounts/1001/locations/loc-downtown",
                    "locationName": "Premier Dental - Downtown Clinic",
                    "storeCode": "PD-01",
                    "address": {
                        "addressLines": ["100 Main St, Suite 400"],
                        "locality": "Austin",
                        "administrativeArea": "TX",
                        "postalCode": "78701",
                    },
                    "primaryPhone": "(512) 555-0199",
                    "regularHours": {"periods": []},
                },
                {
                    "name": "accounts/1001/locations/loc-north",
                    "locationName": "Premier Dental - North Branch",
                    "storeCode": "PD-02",
                    "address": {
                        "addressLines": ["8500 Research Blvd"],
                        "locality": "Austin",
                        "administrativeArea": "TX",
                        "postalCode": "78758",
                    },
                    "primaryPhone": "(512) 555-0144",
                    "regularHours": {"periods": []},
                },
            ],
            "accounts/1002": [
                {
                    "name": "accounts/1002/locations/loc-bistro",
                    "locationName": "Bella Napoli Italian Bistro",
                    "storeCode": "BN-01",
                    "address": {
                        "addressLines": ["240 Congress Ave"],
                        "locality": "Austin",
                        "administrativeArea": "TX",
                        "postalCode": "78701",
                    },
                    "primaryPhone": "(512) 555-7722",
                    "regularHours": {"periods": []},
                }
            ],
        }

        # Seed reviews under default primary location
        self.reviews: Dict[str, Dict[str, Dict[str, Any]]] = {
            "accounts/1001/locations/loc-downtown": {
                rev["reviewId"]: copy.deepcopy(rev) for rev in C1_C14_SEED_REVIEWS
            }
        }

        # Registered Pub/Sub notification topics
        self.notification_settings: Dict[str, Dict[str, Any]] = {}

    def _track_and_guard(self) -> None:
        """Simulate API latency and enforce rate limit triggers."""
        self.call_count += 1
        if self.rate_limit_after is not None and self.call_count > self.rate_limit_after:
            raise GoogleRateLimitError(
                f"Quota exceeded: call count {self.call_count} exceeded threshold {self.rate_limit_after}",
                retry_after_seconds=30,
            )
        if self.simulate_latency_ms > 0:
            time.sleep(self.simulate_latency_ms / 1000.0)

    def get_oauth_url(self, state: str, redirect_uri: str) -> str:
        self._track_and_guard()
        base = "https://accounts.google.com/o/oauth2/v2/auth"
        scope = "https://www.googleapis.com/auth/business.manage"
        return f"{base}?client_id=mock-client-id&response_type=code&scope={scope}&redirect_uri={redirect_uri}&state={state}&access_type=offline&prompt=consent"

    def exchange_code(self, code: str, redirect_uri: str) -> Dict[str, Any]:
        self._track_and_guard()
        if not code or code == "invalid_code":
            raise GoogleAuthError("Invalid authorization code provided")
        return {
            "access_token": f"mock-access-token-for-{code}",
            "refresh_token": f"mock-refresh-token-for-{code}",
            "expires_in": 3600,
            "token_type": "Bearer",
            "scope": "https://www.googleapis.com/auth/business.manage",
        }

    def refresh_token(self, refresh_token: str) -> Dict[str, Any]:
        self._track_and_guard()
        if not refresh_token or refresh_token.startswith("expired_"):
            raise GoogleAuthError("The refresh token is invalid or expired")
        return {
            "access_token": f"mock-refreshed-token-{int(time.time())}",
            "expires_in": 3600,
            "token_type": "Bearer",
        }

    def list_accounts(self, access_token: str) -> List[Dict[str, Any]]:
        self._track_and_guard()
        if not access_token:
            raise GoogleAuthError("Access token required")
        return list(self.accounts.values())

    def list_locations(
        self,
        access_token: str,
        account_id: str,
        page_size: int = 100,
        page_token: Optional[str] = None,
    ) -> Dict[str, Any]:
        self._track_and_guard()
        if not access_token:
            raise GoogleAuthError("Access token required")
        acc_key = account_id if account_id.startswith("accounts/") else f"accounts/{account_id}"
        locs = self.locations.get(acc_key, [])
        return {
            "locations": locs[:page_size],
            "totalSize": len(locs),
            "nextPageToken": None,
        }

    def list_reviews(
        self,
        access_token: str,
        account_id: str,
        location_id: str,
        page_size: int = 50,
        page_token: Optional[str] = None,
    ) -> Dict[str, Any]:
        self._track_and_guard()
        if not access_token:
            raise GoogleAuthError("Access token required")
        acc_key = account_id if account_id.startswith("accounts/") else f"accounts/{account_id}"
        loc_key = location_id if location_id.startswith("locations/") else f"locations/{location_id}"
        full_key = f"{acc_key}/{loc_key}"

        rev_dict = self.reviews.get(full_key, {})
        rev_list = list(rev_dict.values())

        # Sort newest first
        rev_list.sort(key=lambda r: r.get("createTime", ""), reverse=True)

        start = int(page_token) if page_token and page_token.isdigit() else 0
        end = start + page_size
        sliced = rev_list[start:end]
        next_token = str(end) if end < len(rev_list) else None

        return {
            "reviews": sliced,
            "totalReviewCount": len(rev_list),
            "nextPageToken": next_token,
        }

    def get_review(
        self,
        access_token: str,
        account_id: str,
        location_id: str,
        review_id: str,
    ) -> Dict[str, Any]:
        self._track_and_guard()
        if not access_token:
            raise GoogleAuthError("Access token required")
        acc_key = account_id if account_id.startswith("accounts/") else f"accounts/{account_id}"
        loc_key = location_id if location_id.startswith("locations/") else f"locations/{location_id}"
        full_key = f"{acc_key}/{loc_key}"

        loc_reviews = self.reviews.get(full_key)
        if not loc_reviews or review_id not in loc_reviews:
            raise GoogleNotFoundError(f"Review '{review_id}' not found under '{full_key}'")

        return copy.deepcopy(loc_reviews[review_id])

    def update_reply(
        self,
        access_token: str,
        account_id: str,
        location_id: str,
        review_id: str,
        reply_text: str,
    ) -> Dict[str, Any]:
        self._track_and_guard()
        if not access_token:
            raise GoogleAuthError("Access token required")
        acc_key = account_id if account_id.startswith("accounts/") else f"accounts/{account_id}"
        loc_key = location_id if location_id.startswith("locations/") else f"locations/{location_id}"
        full_key = f"{acc_key}/{loc_key}"

        if full_key not in self.reviews or review_id not in self.reviews[full_key]:
            raise GoogleNotFoundError(f"Review '{review_id}' not found under '{full_key}'")

        now_iso = datetime.now(timezone.utc).isoformat()
        reply_payload = {
            "comment": reply_text,
            "updateTime": now_iso,
        }
        self.reviews[full_key][review_id]["reviewReply"] = reply_payload
        return copy.deepcopy(reply_payload)

    def delete_reply(
        self,
        access_token: str,
        account_id: str,
        location_id: str,
        review_id: str,
    ) -> bool:
        self._track_and_guard()
        if not access_token:
            raise GoogleAuthError("Access token required")
        acc_key = account_id if account_id.startswith("accounts/") else f"accounts/{account_id}"
        loc_key = location_id if location_id.startswith("locations/") else f"locations/{location_id}"
        full_key = f"{acc_key}/{loc_key}"

        if full_key not in self.reviews or review_id not in self.reviews[full_key]:
            raise GoogleNotFoundError(f"Review '{review_id}' not found under '{full_key}'")

        if "reviewReply" in self.reviews[full_key][review_id]:
            del self.reviews[full_key][review_id]["reviewReply"]
            return True
        return False

    def setup_pubsub_notifications(
        self,
        access_token: str,
        account_id: str,
        topic_name: str,
    ) -> Dict[str, Any]:
        self._track_and_guard()
        if not access_token:
            raise GoogleAuthError("Access token required")
        acc_key = account_id if account_id.startswith("accounts/") else f"accounts/{account_id}"
        setting = {
            "name": f"{acc_key}/notificationSetting",
            "pubsubTopic": topic_name,
            "notificationTypes": ["NEW_REVIEW", "UPDATED_REVIEW"],
        }
        self.notification_settings[acc_key] = setting
        return setting
