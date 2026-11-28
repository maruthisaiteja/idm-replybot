import logging
import uuid
from typing import Any, Literal, cast

from fastapi import APIRouter, Depends, HTTPException, Query, status
from replypilot_ai.case_matrix import CASE_MATRIX, resolve_case
from replypilot_ai.schemas import ClassificationResult
from sqlalchemy.orm import Session
from src.core.database import get_sync_db
from src.core.tenant import get_current_tenant_id
from src.models.classification import Classification
from src.models.reply import Reply
from src.models.review import Review
from src.models.types import ReviewStatus
from src.services.pipeline_orchestrator import get_pipeline_orchestrator
from src.services.review_status_machine import ReviewStatusMachine

logger = logging.getLogger(__name__)

router = APIRouter(prefix="", tags=["Review Management"])


def _format_reply(reply: Reply) -> dict[str, Any]:
    return {
        "id": str(reply.id),
        "review_id": str(reply.review_id),
        "version": reply.version,
        "reply_text": reply.reply_text,
        "status": reply.status.value if hasattr(reply.status, "value") else str(reply.status),
        "scheduled_for": reply.scheduled_for.isoformat() if reply.scheduled_for else None,
        "scheduled_at": reply.scheduled_for.isoformat() if reply.scheduled_for else None,
        "published_at": reply.published_at.isoformat() if reply.published_at else None,
        "generation_attempt": reply.generation_attempt,
        "similarity_score": reply.similarity_score,
        "similarity_check_passed": reply.similarity_check_passed,
        "critic_score": reply.critic_score,
        "critic_feedback": reply.critic_feedback,
        "created_at": reply.created_at.isoformat() if reply.created_at else None,
    }


def _format_review_detail(review: Review) -> dict[str, Any]:
    cls_data = None
    if review.classification:
        c = review.classification
        sent_val = c.sentiment.value if hasattr(c.sentiment, "value") else str(c.sentiment)
        urg_val = c.urgency.value if hasattr(c.urgency, "value") else str(c.urgency)
        mapped_sent = "negative" if "neg" in sent_val else ("neutral" if "neu" in sent_val or "mix" in sent_val else "positive")
        ai_cls = ClassificationResult(
            rating_band="1-2" if review.star_rating <= 2 else ("3" if review.star_rating == 3 else ("4" if review.star_rating == 4 else "5")),
            has_text=bool(review.comment and review.comment.strip()),
            sentiment="very_negative" if urg_val == "critical" and mapped_sent == "negative" else ("negative" if mapped_sent == "negative" else ("mixed" if mapped_sent == "neutral" else "positive")),
            topics=cast(list[Literal["speed", "quality", "pricing", "support", "staff", "delivery", "communication", "results", "other"]], [t for t in (c.topics or []) if t in {"speed", "quality", "pricing", "support", "staff", "delivery", "communication", "results", "other"}]),
            language=cast(Literal["en", "hi", "te", "hinglish", "tenglish", "other"], c.language if c.language in {"en", "hi", "te", "hinglish", "tenglish", "other"} else "other"),
            risk_flag=cast(Literal["none", "abusive", "legal_threat", "spam", "suspected_fake", "competitor", "off_topic", "needs_human"], c.risk_flag if c.risk_flag in {"none", "abusive", "legal_threat", "spam", "suspected_fake", "competitor", "off_topic", "needs_human"} else "none"),
            reply_mode="hold" if c.requires_human_review else "warm_detail",
        )
        resolved_code = resolve_case(ai_cls, review.comment or "", review.star_rating)
        case_def = CASE_MATRIX.get(resolved_code)
        cls_data = {
            "id": str(c.id),
            "case_code": resolved_code.value,
            "case_name": case_def.name if case_def else resolved_code.value,
            "sentiment": sent_val,
            "urgency": urg_val,
            "topics": c.topics or [],
            "language": c.language,
            "risk_flag": c.risk_flag,
            "confidence_score": c.confidence_score,
            "requires_human_review": c.requires_human_review,
            "target_reply_mode": case_def.target_reply_mode if case_def else "warm_detail",
        }

    replies_data = [_format_reply(r) for r in (review.replies or [])]
    latest_reply = replies_data[0] if replies_data else None
    loc_name = review.location.name if getattr(review, "location", None) else "Primary Location"

    return {
        "id": str(review.id),
        "tenant_id": str(review.tenant_id),
        "location_id": str(review.location_id),
        "location_name": loc_name,
        "google_review_id": review.google_review_id,
        "reviewer_name": review.reviewer_name,
        "reviewer_display_name": review.reviewer_display_name,
        "reviewer_photo_url": review.reviewer_photo_url,
        "star_rating": review.star_rating,
        "comment": review.comment,
        "is_starred_only": review.is_starred_only,
        "has_existing_reply": review.has_existing_reply,
        "customer_edited_after_publish": review.customer_edited_after_publish,
        "review_created_at": review.review_created_at.isoformat() if review.review_created_at else None,
        "review_updated_at": review.review_updated_at.isoformat() if review.review_updated_at else None,
        "status": review.status.value if hasattr(review.status, "value") else str(review.status),
        "classification": cls_data,
        "latest_reply": latest_reply,
        "replies": replies_data,
        "edit_pairs": [
            {
                "id": str(ep.id),
                "original_reply_text": ep.original_reply_text,
                "edited_reply_text": ep.edited_reply_text,
                "edit_distance": ep.edit_distance,
                "reason": ep.reason,
            }
            for ep in (review.edit_pairs or [])
        ],
    }


@router.get("/reviews")
async def list_reviews(
    status: str | None = Query(None, description="Review status filter: held, scheduled, published, new"),
    rating: int | None = Query(None, ge=1, le=5, description="Exact star rating: 1..5"),
    language: str | None = Query(None, description="ISO language code, e.g. en, hi, te"),
    risk_flag: str | None = Query(None, description="Classification risk flag: legal_threat, abusive, none, etc."),
    tenant_id: uuid.UUID | None = Query(None),
    location_id: uuid.UUID | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_sync_db),
):
    """
    List reviews with optional filtering by status (held, scheduled, published, new),
    rating, language, risk_flag, location, and tenant.
    """
    effective_tenant_id = tenant_id or get_current_tenant_id()
    query = db.query(Review)

    if effective_tenant_id:
        query = query.filter(Review.tenant_id == effective_tenant_id)

    if location_id:
        query = query.filter(Review.location_id == location_id)

    if status:
        query = query.filter(Review.status == status.lower())

    if rating is not None:
        query = query.filter(Review.star_rating == rating)

    # Join Classification if language or risk_flag filter is applied
    if language or risk_flag:
        query = query.join(Review.classification)
        if language:
            query = query.filter(Classification.language == language.lower())
        if risk_flag:
            query = query.filter(Classification.risk_flag == risk_flag)

    reviews = (
        query.order_by(Review.review_created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    return [_format_review_detail(r) for r in reviews]


@router.get("/reviews/{id}")
async def get_review_detail(
    id: uuid.UUID,
    db: Session = Depends(get_sync_db),
):
    """
    Retrieve single review detail including classification, generated reply,
    critic scores, and edit history.
    """
    review = db.query(Review).filter(Review.id == id).first()
    if not review:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Review with ID '{id}' not found",
        )
    return _format_review_detail(review)


@router.post("/reviews/{id}/regenerate")
async def regenerate_review_reply(
    id: uuid.UUID,
    db: Session = Depends(get_sync_db),
):
    """
    Triggers re-generation of reply for a review via the human-likeness pipeline.
    """
    review = db.query(Review).filter(Review.id == id).first()
    if not review:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Review with ID '{id}' not found",
        )

    orchestrator = get_pipeline_orchestrator()
    # Reset status to NEW or CLASSIFIED so pipeline can regenerate
    ReviewStatusMachine.transition(
        review=review,
        target_status=ReviewStatus.NEW,
        reason="Manual reply regeneration requested",
        db=db,
    )
    db.commit()

    result = orchestrator.orchestrate_review(review=review, db=db)
    db.refresh(review)

    return {
        "status": "success",
        "orchestration": result,
        "review": _format_review_detail(review),
    }
