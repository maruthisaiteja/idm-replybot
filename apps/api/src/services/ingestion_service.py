from datetime import datetime, timezone
import logging
from typing import Any, Dict, List, Optional, Tuple, Union
import uuid
from sqlalchemy.orm import Session

from replypilot_google.client_interface import IGoogleBusinessProfileClient
from src.core.security import decrypt_token
from src.models.google_connection import GoogleConnection
from src.models.location import Location
from src.models.review import Review
from src.models.types import ReviewStatus, ReplyStatus
from src.models.voice import VoiceProfile, VoiceSample
from src.services.google_service import GoogleService, get_google_client
from src.services.review_status_machine import (
    ReviewStatusMachine,
    handle_customer_review_edit,
    transition_review,
)

logger = logging.getLogger(__name__)

STAR_MAP = {
    "ONE": 1,
    "TWO": 2,
    "THREE": 3,
    "FOUR": 4,
    "FIVE": 5,
}


def parse_star_rating(raw_rating: Any) -> int:
    """Normalize Google star rating string or integer into 1-5 integer."""
    if isinstance(raw_rating, int):
        return max(1, min(5, raw_rating))
    if isinstance(raw_rating, str):
        upper_val = raw_rating.strip().upper()
        if upper_val in STAR_MAP:
            return STAR_MAP[upper_val]
        try:
            return max(1, min(5, int(float(upper_val))))
        except ValueError:
            pass
    return 5


def parse_iso_datetime(dt_str: Optional[str]) -> Optional[datetime]:
    """Parse ISO 8601 UTC timestamp string safely."""
    if not dt_str:
        return None
    try:
        cleaned = dt_str.replace("Z", "+00:00")
        return datetime.fromisoformat(cleaned)
    except Exception:
        return datetime.now(timezone.utc)


class IngestionService:
    """
    Ingestion engine responsible for historical review backfills,
    Cloud Pub/Sub real-time processing, idempotent deduplication,
    voice sample extraction, and customer edit handling.
    """

    def __init__(
        self,
        client: Optional[IGoogleBusinessProfileClient] = None,
        google_service: Optional[GoogleService] = None,
    ):
        self.client = client or get_google_client()
        self.google_service = google_service or GoogleService(self.client)

    def extract_location_id_suffix(self, google_location_id: str) -> str:
        """Extract clean location ID suffix from full resource path if present."""
        if "locations/" in google_location_id:
            return google_location_id.split("locations/")[-1]
        return google_location_id

    def extract_and_save_voice_sample(
        self,
        db: Session,
        location: Location,
        review: Review,
        reply_comment: str,
    ) -> Optional[VoiceSample]:
        """
        Extract an existing owner reply discovered during backfill/sync and
        import it as a VoiceSample with source="google_existing".
        """
        if not reply_comment or not reply_comment.strip():
            return None

        # Look up or create a VoiceProfile for this location or tenant
        voice_profile = (
            db.query(VoiceProfile)
            .filter(
                VoiceProfile.tenant_id == location.tenant_id,
                VoiceProfile.location_id == location.id,
            )
            .first()
        )

        if not voice_profile:
            voice_profile = (
                db.query(VoiceProfile)
                .filter(
                    VoiceProfile.tenant_id == location.tenant_id,
                    VoiceProfile.location_id.is_(None),
                )
                .first()
            )

        if not voice_profile:
            voice_profile = VoiceProfile(
                tenant_id=location.tenant_id,
                location_id=location.id,
                name=f"Brand Voice - {location.name}",
                tone="warm, authentic, professional",
                formality_level=3,
                is_active=True,
            )
            db.add(voice_profile)
            db.flush()

        # Check for duplicate voice sample with the same reply text
        existing_sample = (
            db.query(VoiceSample)
            .filter(
                VoiceSample.voice_profile_id == voice_profile.id,
                VoiceSample.sample_reply_text == reply_comment.strip(),
            )
            .first()
        )

        if existing_sample:
            return existing_sample

        sample = VoiceSample(
            tenant_id=location.tenant_id,
            voice_profile_id=voice_profile.id,
            sample_review_text=review.comment or f"{review.star_rating}-star rating",
            sample_reply_text=reply_comment.strip(),
            star_rating=review.star_rating,
            source="google_existing",
            notes="Extracted from existing Google Business Profile owner reply",
        )
        db.add(sample)
        db.flush()
        logger.info(
            "Extracted and saved VoiceSample %s (source='google_existing') for location %s",
            sample.id,
            location.id,
        )
        return sample

    def ingest_review(
        self,
        db: Session,
        location: Location,
        review_data: Dict[str, Any],
        is_backfill: bool = False,
        event_type: Optional[str] = None,
        orchestrate: bool = False,
    ) -> Tuple[Review, str]:
        """
        Idempotently ingest a single review into ReplyPilot:
        - Backfill with existing owner reply -> status = already_replied, voice sample extracted.
        - Deduplication: Unique on (location_id, google_review_id).
        - Edited Review Handling:
          - If customer edited review:
            - If our reply is not published -> reset to NEW for re-classify and re-generate.
            - If our reply is already published -> set status to HELD with customer_edited_after_publish=True.
        Returns:
            Tuple[Review, action_taken] where action_taken is "created" | "updated" | "unchanged"
        """
        google_review_id = review_data.get("reviewId")
        if not google_review_id and "name" in review_data:
            # Resource name format: accounts/.../locations/.../reviews/{review_id}
            google_review_id = review_data["name"].split("/")[-1]

        if not google_review_id:
            raise ValueError(f"Review payload missing reviewId or name identifier: {review_data}")

        reviewer = review_data.get("reviewer") or {}
        display_name = reviewer.get("displayName") or "Anonymous Guest"
        photo_url = reviewer.get("profilePhotoUrl")

        raw_rating = review_data.get("rating") or review_data.get("starRating")
        star_rating = parse_star_rating(raw_rating)

        comment = review_data.get("comment")
        is_starred_only = not comment or len(comment.strip()) == 0

        created_at = parse_iso_datetime(review_data.get("createTime")) or datetime.now(timezone.utc)
        updated_at = parse_iso_datetime(review_data.get("updateTime")) or created_at

        # Check for Google owner reply
        review_reply = review_data.get("reviewReply") or review_data.get("reply")
        has_existing_reply = bool(review_reply and review_reply.get("comment"))
        reply_comment = review_reply.get("comment") if has_existing_reply else None

        # Look up existing review in DB by (location_id, google_review_id)
        existing_review = (
            db.query(Review)
            .filter(
                Review.location_id == location.id,
                Review.google_review_id == google_review_id,
            )
            .first()
        )

        if existing_review is None:
            # Brand new review ingestion
            status = ReviewStatus.ALREADY_REPLIED if has_existing_reply else ReviewStatus.NEW
            new_review = Review(
                tenant_id=location.tenant_id,
                location_id=location.id,
                google_review_id=google_review_id,
                reviewer_name=display_name,
                reviewer_display_name=display_name,
                reviewer_photo_url=photo_url,
                star_rating=star_rating,
                comment=comment,
                is_starred_only=is_starred_only,
                has_existing_reply=has_existing_reply,
                customer_edited_after_publish=False,
                review_created_at=created_at,
                review_updated_at=updated_at,
                status=status,
            )
            db.add(new_review)
            db.flush()

            if has_existing_reply and reply_comment:
                self.extract_and_save_voice_sample(db, location, new_review, reply_comment)

            if orchestrate and not is_backfill and new_review.status != ReviewStatus.ALREADY_REPLIED:
                try:
                    from src.services.pipeline_orchestrator import get_pipeline_orchestrator
                    orchestrator = get_pipeline_orchestrator()
                    orchestrator.orchestrate_review(new_review, db=db)
                except Exception as exc:
                    logger.warning("Pipeline orchestration failed for review %s: %s", new_review.id, exc)

            logger.info(
                "Ingested new review %s for location %s (status=%s, stars=%d)",
                new_review.id,
                location.id,
                new_review.status.value,
                star_rating,
            )
            return new_review, "created"

        # Review already exists in DB -> Deduplication & Edited Review Check
        is_explicit_update = (event_type == "UPDATED_REVIEW")
        has_content_changed = (
            (existing_review.comment or "") != (comment or "")
            or existing_review.star_rating != star_rating
        )
        
        existing_upd = existing_review.review_updated_at
        if existing_upd is not None and existing_upd.tzinfo is None:
            existing_upd = existing_upd.replace(tzinfo=timezone.utc)
        incoming_upd = updated_at
        if incoming_upd is not None and incoming_upd.tzinfo is None:
            incoming_upd = incoming_upd.replace(tzinfo=timezone.utc)

        is_newer_timestamp = (
            incoming_upd
            and existing_upd
            and incoming_upd > existing_upd
            and not has_existing_reply
        )

        if not is_explicit_update and not has_content_changed and not is_newer_timestamp:
            # Idempotent no-op deduplication: do NOT duplicate or reset status
            logger.debug(
                "Review %s already exists with identical content. Skipping duplicate ingestion.",
                google_review_id,
            )
            return existing_review, "unchanged"

        # Customer edited their review!
        logger.info(
            "Customer edit detected for review %s (location %s): star=%d->%d, comment changed=%s",
            existing_review.id,
            location.id,
            existing_review.star_rating,
            star_rating,
            has_content_changed,
        )

        existing_review.comment = comment
        existing_review.star_rating = star_rating
        existing_review.is_starred_only = is_starred_only
        existing_review.review_updated_at = updated_at
        if has_existing_reply:
            existing_review.has_existing_reply = True

        # Process status transitions via handle_customer_review_edit
        handle_customer_review_edit(existing_review, db=db)
        db.flush()

        if has_existing_reply and reply_comment:
            self.extract_and_save_voice_sample(db, location, existing_review, reply_comment)

        return existing_review, "updated"

    def backfill_location(
        self,
        location_id: Union[uuid.UUID, str],
        db: Session,
        orchestrate_unreplied: bool = False,
    ) -> Dict[str, Any]:
        """
        Review ingestion / sync engine for a connected location.
        Ingests reviews from GBP, flags already replied reviews,
        extracts voice samples, and optionally orchestrates newly discovered unreplied reviews.
        """
        loc_uuid = uuid.UUID(str(location_id))
        location = db.query(Location).filter(Location.id == loc_uuid).first()
        if not location:
            raise ValueError(f"Location {location_id} not found")

        connection = db.query(GoogleConnection).filter(GoogleConnection.id == location.google_connection_id).first()
        if not connection:
            raise ValueError(f"GoogleConnection for location {location_id} not found")

        access_token = self.google_service.get_valid_access_token(connection, db)

        # If currently using fallback placeholder IDs, attempt real account/location discovery first
        if connection.google_account_id == "accounts/idm-smart-tech" or "idm-smart-tech-main" in location.google_location_id:
            discovered = self.google_service.discover_and_promote_real_ids(connection, location, access_token, db)
            if discovered:
                db.refresh(connection)
                db.refresh(location)

        account_id = connection.google_account_id
        loc_suffix = self.extract_location_id_suffix(location.google_location_id)

        logger.info(
            "Starting review sync for location %s (GBP ID %s, account %s, orchestrate=%s)",
            location.id,
            loc_suffix,
            account_id,
            orchestrate_unreplied,
        )

        created_count = 0
        updated_count = 0
        unchanged_count = 0
        already_replied_count = 0
        orchestrated_count = 0
        total_ingested = 0

        page_token = None
        while True:
            reviews_result = self.client.list_reviews(
                access_token=access_token,
                account_id=account_id,
                location_id=loc_suffix,
                page_size=50,
                page_token=page_token,
            )

            reviews_batch = reviews_result.get("reviews", [])
            for rev_data in reviews_batch:
                total_ingested += 1
                review, action = self.ingest_review(
                    db=db,
                    location=location,
                    review_data=rev_data,
                    is_backfill=not orchestrate_unreplied,
                    orchestrate=orchestrate_unreplied,
                )
                if action == "created":
                    created_count += 1
                    if review.status == ReviewStatus.ALREADY_REPLIED:
                        already_replied_count += 1
                    elif orchestrate_unreplied:
                        orchestrated_count += 1
                elif action == "updated":
                    updated_count += 1
                    if orchestrate_unreplied and review.status == ReviewStatus.NEW:
                        orchestrated_count += 1
                elif action == "unchanged":
                    unchanged_count += 1

            page_token = reviews_result.get("nextPageToken")
            if not page_token:
                break

        # Update location sync metrics
        now = datetime.now(timezone.utc)
        location.last_synced_at = now
        location.sync_status = "synced"
        location.review_count = (
            db.query(Review).filter(Review.location_id == location.id).count()
        )
        db.commit()

        logger.info(
            "Completed sync for location %s: %d total, %d created (%d already_replied, %d orchestrated), %d updated, %d unchanged",
            location.id,
            total_ingested,
            created_count,
            already_replied_count,
            orchestrated_count,
            updated_count,
            unchanged_count,
        )

        return {
            "status": "success",
            "location_id": str(location.id),
            "total_processed": total_ingested,
            "created": created_count,
            "updated": updated_count,
            "unchanged": unchanged_count,
            "already_replied": already_replied_count,
            "orchestrated": orchestrated_count,
            "review_count": location.review_count,
        }
