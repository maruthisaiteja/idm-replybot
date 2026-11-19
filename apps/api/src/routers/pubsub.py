import base64
import json
import logging
import os
from typing import Any, Dict, Optional
import uuid

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from src.core.config import settings
from src.core.database import get_sync_db
from src.models.google_connection import GoogleConnection
from src.models.location import Location
from src.models.types import ReviewStatus
from src.services.google_service import GoogleService, get_google_client
from src.services.ingestion_service import IngestionService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="", tags=["Pub/Sub Webhooks"])


class PubSubMessage(BaseModel):
    data: Optional[str] = None
    attributes: Optional[Dict[str, str]] = None
    messageId: Optional[str] = None
    publishTime: Optional[str] = None


class PubSubPushEnvelope(BaseModel):
    message: PubSubMessage
    subscription: Optional[str] = None


def _verify_pubsub_token(
    token: Optional[str] = Query(None),
    x_goog_pubsub_token: Optional[str] = Header(None, alias="X-Goog-Pubsub-Token"),
    authorization: Optional[str] = Header(None),
):
    """
    Verify incoming Pub/Sub push request token if configured in settings or environment.
    """
    expected_token = os.getenv("PUBSUB_VERIFICATION_TOKEN")
    if not expected_token:
        # If no token configured in environment, permit request (e.g. dev/mock mode)
        return

    # Check query param, custom header, or bearer token
    req_token = token or x_goog_pubsub_token
    if not req_token and authorization:
        parts = authorization.split()
        if len(parts) == 2 and parts[0].lower() == "bearer":
            req_token = parts[1]

    if req_token != expected_token:
        logger.warning("Pub/Sub verification token mismatch or missing")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing Pub/Sub verification token",
        )


def _parse_resource_name(resource: str) -> Dict[str, str]:
    """
    Parse resource string e.g.:
    'accounts/1001/locations/loc-downtown/reviews/c1-positive-praise'
    """
    parts = resource.strip("/").split("/")
    result = {}
    for i in range(0, len(parts) - 1, 2):
        key = parts[i]
        val = parts[i + 1]
        if key == "accounts":
            result["account_id"] = f"accounts/{val}"
        elif key == "locations":
            result["location_id"] = val
        elif key == "reviews":
            result["review_id"] = val
    return result


@router.post("/google/pubsub")
async def receive_google_pubsub(
    envelope: PubSubPushEnvelope,
    orchestrate: bool = Query(False, description="Run AI pipeline and scheduling synchronously"),
    verification: None = Depends(_verify_pubsub_token),
    db: Session = Depends(get_sync_db),
):
    """
    Google Cloud Pub/Sub webhook receiver for review notifications:
    - Verifies push token / header
    - Decodes base64 message.data payload
    - Identifies NEW_REVIEW or UPDATED_REVIEW event
    - Fetches full review details from GBP client if needed
    - Ingests review via IngestionService
    """
    if not envelope.message or not envelope.message.data:
        logger.warning("Received Pub/Sub push message with empty message.data")
        return {"status": "ignored", "reason": "empty_data"}

    # Base64 decode message data
    try:
        raw_bytes = base64.b64decode(envelope.message.data)
        data_json = json.loads(raw_bytes.decode("utf-8"))
    except Exception as exc:
        logger.error("Failed to decode base64 Pub/Sub message data: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid base64/JSON payload in Pub/Sub message: {str(exc)}",
        )

    logger.info("Decoded Pub/Sub notification payload: %s", data_json)

    event_type = (
        data_json.get("notificationType")
        or data_json.get("eventType")
        or (envelope.message.attributes or {}).get("notificationType")
        or "NEW_REVIEW"
    )

    # Extract account, location, review identifiers
    account_id = data_json.get("accountId")
    location_id = data_json.get("locationId")
    review_id = data_json.get("reviewId")
    resource = data_json.get("resource")

    if resource:
        parsed = _parse_resource_name(resource)
        account_id = account_id or parsed.get("account_id")
        location_id = location_id or parsed.get("location_id")
        review_id = review_id or parsed.get("review_id")

    # Locate matching Location in ReplyPilot DB
    query = db.query(Location)
    if location_id:
        loc_suffix = location_id.split("/")[-1]
        query = query.filter(
            (Location.google_location_id == location_id)
            | (Location.google_location_id.endswith(f"/{loc_suffix}"))
            | (Location.google_location_id == loc_suffix)
        )
    location = query.first()

    if not location:
        logger.warning("Could not find matching location in DB for Pub/Sub event: loc=%s", location_id)
        # Return 200 so Pub/Sub doesn't indefinitely retry
        return {"status": "ignored", "reason": "location_not_found", "location_id": location_id}

    client = get_google_client()
    google_service = GoogleService(client)
    ingestion_service = IngestionService(client, google_service)

    # Check if full review data was included in message
    review_payload = data_json.get("review")

    # If full review data not in payload, fetch from Google Business Profile API
    if not review_payload and review_id and location.google_connection_id:
        connection = db.query(GoogleConnection).filter(GoogleConnection.id == location.google_connection_id).first()
        if connection:
            access_token = google_service.get_valid_access_token(connection, db)
            acc_id = account_id or connection.google_account_id
            clean_loc_id = ingestion_service.extract_location_id_suffix(location.google_location_id)
            try:
                review_payload = client.get_review(
                    access_token=access_token,
                    account_id=acc_id,
                    location_id=clean_loc_id,
                    review_id=review_id,
                )
            except Exception as exc:
                logger.error("Failed to fetch review %s from GBP API: %s", review_id, exc)

    if not review_payload:
        # Construct minimum review payload from notification data if available
        if review_id:
            review_payload = {
                "reviewId": review_id,
                "reviewer": data_json.get("reviewer", {"displayName": "Anonymous"}),
                "starRating": data_json.get("starRating", "FIVE"),
                "comment": data_json.get("comment", ""),
                "createTime": data_json.get("createTime"),
                "updateTime": data_json.get("updateTime"),
            }
        else:
            logger.error("Unable to resolve review payload for Pub/Sub message: %s", data_json)
            return {"status": "ignored", "reason": "missing_review_payload"}

    # Ingest the review
    review, action = ingestion_service.ingest_review(
        db=db,
        location=location,
        review_data=review_payload,
        event_type=event_type,
    )
    
    # Run Phase 4 Pipeline synchronously if requested
    if orchestrate and action in ["created", "updated"] and review.status not in [ReviewStatus.ALREADY_REPLIED, ReviewStatus.HELD]:
        from src.services.pipeline_orchestrator import get_pipeline_orchestrator
        try:
            orchestrator = get_pipeline_orchestrator()
            orchestrator.orchestrate_review(review, db=db)
        except Exception as exc:
            logger.warning("Pipeline orchestration failed for review %s: %s", review.id, exc)

    db.commit()

    logger.info(
        "Pub/Sub processed successfully: review=%s, action=%s, status=%s",
        review.id,
        action,
        review.status.value,
    )

    return {
        "status": "success",
        "action": action,
        "review_id": str(review.id),
        "review_status": review.status.value,
        "location_id": str(location.id),
    }
