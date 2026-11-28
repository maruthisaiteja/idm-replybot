import logging
import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from src.core.database import get_sync_db
from src.models.edit_pair import EditPair
from src.models.location import Location
from src.models.reply import Reply
from src.models.review import Review
from src.models.tenant import Tenant
from src.models.types import ReplyStatus, ReviewStatus
from src.services.publishing_service import get_publishing_service
from src.services.review_status_machine import ReviewStatusMachine
from src.services.scheduler_service import get_scheduler_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="", tags=["Reply Operations"])


def _calculate_levenshtein(s1: str, s2: str) -> int:
    """Compute standard Levenshtein edit distance."""
    m, n = len(s1), len(s2)
    dp = [[0] * (n + 1) for _ in range(m + 1)]
    for i in range(m + 1):
        dp[i][0] = i
    for j in range(n + 1):
        dp[0][j] = j
    for i in range(1, m + 1):
        for j in range(1, n + 1):
            if s1[i - 1] == s2[j - 1]:
                dp[i][j] = dp[i - 1][j - 1]
            else:
                dp[i][j] = 1 + min(dp[i - 1][j], dp[i][j - 1], dp[i - 1][j - 1])
    return dp[m][n]


class ReplyEditPayload(BaseModel):
    reply_text: str = Field(..., min_length=1, description="Edited reply content")
    reason: str | None = "Manual operator refinement"
    immediate: bool = False
    editor_user_id: uuid.UUID | None = None


class ReplySkipPayload(BaseModel):
    reason: str | None = "Operator opted to skip reply"


def _format_reply_response(reply: Reply) -> dict[str, Any]:
    return {
        "id": str(reply.id),
        "review_id": str(reply.review_id),
        "version": reply.version,
        "reply_text": reply.reply_text,
        "status": reply.status.value if hasattr(reply.status, "value") else str(reply.status),
        "scheduled_for": reply.scheduled_for.isoformat() if reply.scheduled_for else None,
        "scheduled_at": reply.scheduled_for.isoformat() if reply.scheduled_for else None,
        "published_at": reply.published_at.isoformat() if reply.published_at else None,
        "critic_score": reply.critic_score,
        "similarity_score": reply.similarity_score,
        "generation_attempt": reply.generation_attempt,
    }


def _get_reply_or_404(reply_id: uuid.UUID, db: Session) -> Reply:
    reply = db.query(Reply).filter(Reply.id == reply_id).first()
    if not reply:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Reply with ID '{reply_id}' not found",
        )
    return reply


@router.post("/replies/{id}/approve")
async def approve_reply(
    id: uuid.UUID,
    immediate: bool = Query(False, description="Whether to publish immediately or schedule with timing"),
    db: Session = Depends(get_sync_db),
):
    """
    Approves held or draft reply:
    - If immediate=True: publishes directly to Google Business Profile.
    - If immediate=False: schedules publication with human timing per tenant policy.
    """
    reply = _get_reply_or_404(id, db)
    review = db.query(Review).filter(Review.id == reply.review_id).first()
    if not review:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Associated review not found")

    publishing_service = get_publishing_service()

    if immediate:
        publish_res = publishing_service.publish_reply(reply.id, db=db, force=True)
        db.refresh(reply)
        return {
            "status": "success",
            "action": "published_immediately",
            "reply": _format_reply_response(reply),
            "result": publish_res,
        }

    tenant = db.query(Tenant).filter(Tenant.id == reply.tenant_id).first()
    location = db.query(Location).filter(Location.id == review.location_id).first()
    if not tenant or not location:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant or location not found")

    scheduler = get_scheduler_service()
    scheduled_for = scheduler.calculate_scheduled_time(db=db, tenant=tenant, location=location)

    reply.status = ReplyStatus.SCHEDULED
    reply.scheduled_for = scheduled_for

    ReviewStatusMachine.transition(
        review=review,
        target_status=ReviewStatus.SCHEDULED,
        reason="Reply approved and scheduled",
        db=db,
    )
    db.commit()
    db.refresh(reply)

    return {
        "status": "success",
        "action": "scheduled",
        "reply": _format_reply_response(reply),
    }


@router.post("/replies/{id}/edit")
async def edit_reply(
    id: uuid.UUID,
    payload: ReplyEditPayload,
    db: Session = Depends(get_sync_db),
):
    """
    Human editor modifies generated reply:
    - Stores original & edited texts in EditPair for continuous learning.
    - Updates reply text.
    - Schedules or immediately publishes per policy / immediate parameter.
    """
    reply = _get_reply_or_404(id, db)
    review = db.query(Review).filter(Review.id == reply.review_id).first()
    if not review:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Associated review not found")

    original_text = reply.reply_text or ""
    edited_text = payload.reply_text.strip()
    dist = _calculate_levenshtein(original_text, edited_text)

    # 1. Create and persist EditPair for continuous learning
    edit_pair = EditPair(
        tenant_id=reply.tenant_id,
        review_id=reply.review_id,
        reply_id=reply.id,
        editor_user_id=payload.editor_user_id,
        original_reply_text=original_text,
        edited_reply_text=edited_text,
        edit_distance=dist,
        reason=payload.reason,
    )
    db.add(edit_pair)

    # 2. Update Reply text and version
    reply.reply_text = edited_text
    reply.version = (reply.version or 1) + 1

    publishing_service = get_publishing_service()

    if payload.immediate:
        db.flush()
        publish_res = publishing_service.publish_reply(reply.id, db=db, force=True)
        db.refresh(reply)
        return {
            "status": "success",
            "action": "edited_and_published",
            "reply": _format_reply_response(reply),
            "edit_pair_id": str(edit_pair.id),
            "edit_distance": dist,
            "publish_result": publish_res,
        }

    # Otherwise schedule with human timing
    tenant = db.query(Tenant).filter(Tenant.id == reply.tenant_id).first()
    location = db.query(Location).filter(Location.id == review.location_id).first()
    if not tenant or not location:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant or location not found")

    scheduler = get_scheduler_service()
    scheduled_for = scheduler.calculate_scheduled_time(db=db, tenant=tenant, location=location)

    reply.status = ReplyStatus.SCHEDULED
    reply.scheduled_for = scheduled_for

    ReviewStatusMachine.transition(
        review=review,
        target_status=ReviewStatus.SCHEDULED,
        reason="Reply edited and scheduled",
        db=db,
    )
    db.commit()
    db.refresh(reply)

    return {
        "status": "success",
        "action": "edited_and_scheduled",
        "reply": _format_reply_response(reply),
        "edit_pair_id": str(edit_pair.id),
        "edit_distance": dist,
    }


@router.post("/replies/{id}/skip")
async def skip_reply(
    id: uuid.UUID,
    payload: ReplySkipPayload | None = None,
    db: Session = Depends(get_sync_db),
):
    """
    Marks reply as 'skipped' and review as 'skipped' or 'held'.
    """
    reply = _get_reply_or_404(id, db)
    review = db.query(Review).filter(Review.id == reply.review_id).first()
    if not review:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Associated review not found")

    reason = payload.reason if payload else "Reply skipped by operator"
    reply.status = ReplyStatus.SKIPPED

    ReviewStatusMachine.transition(
        review=review,
        target_status=ReviewStatus.SKIPPED,
        reason=reason,
        db=db,
    )
    db.commit()
    db.refresh(reply)

    return {
        "status": "success",
        "action": "skipped",
        "reply": _format_reply_response(reply),
        "review_status": review.status.value if hasattr(review.status, "value") else str(review.status),
    }


@router.post("/replies/{id}/publish")
async def force_publish_reply(
    id: uuid.UUID,
    db: Session = Depends(get_sync_db),
):
    """
    Forces immediate publication of reply to Google Business Profile.
    """
    reply = _get_reply_or_404(id, db)
    publishing_service = get_publishing_service()

    result = publishing_service.publish_reply(reply.id, db=db, force=True)
    db.refresh(reply)

    return {
        "status": "success",
        "result": result,
        "reply": _format_reply_response(reply),
    }


@router.delete("/replies/{id}")
async def delete_reply(
    id: uuid.UUID,
    db: Session = Depends(get_sync_db),
):
    """
    Calls Google Business Profile deleteReply API to remove the published reply
    and updates status in ReplyPilot.
    """
    reply = _get_reply_or_404(id, db)
    publishing_service = get_publishing_service()

    result = publishing_service.delete_reply(reply.id, db=db)
    db.refresh(reply)

    return {
        "status": "success",
        "result": result,
        "reply": _format_reply_response(reply),
    }
