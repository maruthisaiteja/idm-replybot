import logging
from typing import Optional, Set, Union
from sqlalchemy.orm import Session
from src.models.review import Review
from src.models.types import ReviewStatus, ReplyStatus

logger = logging.getLogger(__name__)


class InvalidStatusTransitionError(Exception):
    """Raised when an illegal review status transition is attempted."""

    def __init__(
        self,
        from_status: Union[ReviewStatus, str],
        to_status: Union[ReviewStatus, str],
        reason: Optional[str] = None,
    ):
        from_val = from_status.value if isinstance(from_status, ReviewStatus) else str(from_status)
        to_val = to_status.value if isinstance(to_status, ReviewStatus) else str(to_status)
        message = f"Cannot transition review status from '{from_val}' to '{to_val}'"
        if reason:
            message += f": {reason}"
        super().__init__(message)
        self.from_status = from_val
        self.to_status = to_val
        self.reason = reason


# Directed graph of permissible ReviewStatus transitions
VALID_TRANSITIONS: dict[ReviewStatus, Set[ReviewStatus]] = {
    ReviewStatus.NEW: {
        ReviewStatus.CLASSIFIED,
        ReviewStatus.GENERATED,
        ReviewStatus.ALREADY_REPLIED,
        ReviewStatus.HELD,
        ReviewStatus.FAILED,
    },
    ReviewStatus.CLASSIFIED: {
        ReviewStatus.GENERATED,
        ReviewStatus.HELD,
        ReviewStatus.FAILED,
        ReviewStatus.NEW,  # Reset on customer edit
    },
    ReviewStatus.GENERATED: {
        ReviewStatus.GATED,
        ReviewStatus.SCHEDULED,
        ReviewStatus.HELD,
        ReviewStatus.FAILED,
        ReviewStatus.NEW,  # Reset on customer edit
    },
    ReviewStatus.GATED: {
        ReviewStatus.SCHEDULED,
        ReviewStatus.PUBLISHED,
        ReviewStatus.HELD,
        ReviewStatus.FAILED,
        ReviewStatus.NEW,  # Reset on customer edit
    },
    ReviewStatus.SCHEDULED: {
        ReviewStatus.PUBLISHED,
        ReviewStatus.HELD,
        ReviewStatus.FAILED,
        ReviewStatus.NEW,  # Reset on customer edit
        ReviewStatus.SKIPPED,
    },
    ReviewStatus.PUBLISHED: {
        ReviewStatus.HELD,  # Allowed for customer edits post-publish or dispute
    },
    ReviewStatus.HELD: {
        ReviewStatus.NEW,
        ReviewStatus.CLASSIFIED,
        ReviewStatus.GENERATED,
        ReviewStatus.GATED,
        ReviewStatus.SCHEDULED,
        ReviewStatus.PUBLISHED,
        ReviewStatus.FAILED,
        ReviewStatus.SKIPPED,
    },
    ReviewStatus.SKIPPED: {
        ReviewStatus.NEW,
        ReviewStatus.HELD,
        ReviewStatus.SCHEDULED,
    },
    ReviewStatus.FAILED: {
        ReviewStatus.NEW,
        ReviewStatus.CLASSIFIED,
        ReviewStatus.GENERATED,
        ReviewStatus.SCHEDULED,
        ReviewStatus.HELD,
    },
    ReviewStatus.ALREADY_REPLIED: {
        ReviewStatus.HELD,
    },
}


def _coerce_status(status_val: Union[ReviewStatus, str]) -> ReviewStatus:
    if isinstance(status_val, ReviewStatus):
        return status_val
    try:
        return ReviewStatus(str(status_val).lower())
    except ValueError:
        raise ValueError(f"Unknown review status: '{status_val}'")


def can_transition(
    current_status: Union[ReviewStatus, str],
    target_status: Union[ReviewStatus, str],
) -> bool:
    """Check if transition from current_status to target_status is permissible."""
    src = _coerce_status(current_status)
    dst = _coerce_status(target_status)
    if src == dst:
        return True
    return dst in VALID_TRANSITIONS.get(src, set())


def transition_review(
    review: Review,
    target_status: Union[ReviewStatus, str],
    reason: Optional[str] = None,
    db: Optional[Session] = None,
) -> Review:
    """
    Transition a review to a new status according to the finite state machine.
    Raises InvalidStatusTransitionError if the transition is prohibited.
    """
    src = _coerce_status(review.status)
    dst = _coerce_status(target_status)

    if src == dst:
        return review

    if dst not in VALID_TRANSITIONS.get(src, set()):
        logger.error(
            "Illegal review status transition attempted for review %s: %s -> %s (reason: %s)",
            review.id,
            src.value,
            dst.value,
            reason,
        )
        raise InvalidStatusTransitionError(src, dst, reason)

    logger.info(
        "Transitioning review %s: %s -> %s (reason: %s)",
        review.id,
        src.value,
        dst.value,
        reason or "Normal pipeline step",
    )
    review.status = dst

    if db is not None:
        db.add(review)

    return review


def handle_customer_review_edit(
    review: Review,
    db: Optional[Session] = None,
) -> Review:
    """
    Handle an edited customer review according to Phase 2 business rules:
    - If reply is already published: set status to HELD with customer_edited_after_publish=True.
      NEVER auto-edit existing published replies.
    - If reply is not yet published (draft, scheduled, new, etc.):
      reset status to NEW so the review is re-classified and re-generated.
    """
    # Check if review has any published reply
    has_published_reply = (
        review.status == ReviewStatus.PUBLISHED
        or any(r.status == ReplyStatus.PUBLISHED for r in getattr(review, "replies", []))
    )

    if has_published_reply:
        logger.warning(
            "Review %s has already published reply. Marking as HELD (customer_edited_after_publish=True)",
            review.id,
        )
        transition_review(
            review,
            ReviewStatus.HELD,
            reason="Customer edited review after reply was published; requires manual review",
            db=db,
        )
        review.customer_edited_after_publish = True
    else:
        logger.info(
            "Review %s not yet published. Resetting to NEW for re-classification and re-generation",
            review.id,
        )
        transition_review(
            review,
            ReviewStatus.NEW,
            reason="Customer edited review before reply was published; resetting pipeline",
            db=db,
        )
        review.customer_edited_after_publish = False

        # If any pending replies exist in draft or scheduled state, mark them held/draft
        for reply in getattr(review, "replies", []):
            if reply.status in [ReplyStatus.DRAFT, ReplyStatus.SCHEDULED]:
                reply.status = ReplyStatus.HELD
                if db is not None:
                    db.add(reply)

    if db is not None:
        db.add(review)

    return review


class ReviewStatusMachine:
    """State machine coordinator for ReviewStatus transitions."""

    @staticmethod
    def can_transition(
        current_status: Union[ReviewStatus, str],
        target_status: Union[ReviewStatus, str],
    ) -> bool:
        return can_transition(current_status, target_status)

    @staticmethod
    def transition(
        review: Review,
        target_status: Union[ReviewStatus, str],
        reason: Optional[str] = None,
        db: Optional[Session] = None,
    ) -> Review:
        return transition_review(review, target_status, reason, db)

    @staticmethod
    def handle_customer_edit(
        review: Review,
        db: Optional[Session] = None,
    ) -> Review:
        return handle_customer_review_edit(review, db)

