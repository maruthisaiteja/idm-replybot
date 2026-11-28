import logging
from typing import Any, Literal, cast

from replypilot_ai.humanizer.pipeline import run_human_likeness_pipeline
from replypilot_ai.provider import get_llm_provider
from replypilot_ai.schemas import (
    ClassificationResult,
    create_fallback_classification,
)
from sqlalchemy.orm import Session
from src.models.audit_log import AuditLog
from src.models.banned_phrase import BannedPhrase
from src.models.classification import Classification
from src.models.knowledge_base import KnowledgeBaseEntry
from src.models.reply import Reply
from src.models.review import Review
from src.models.tenant import Tenant
from src.models.types import EmojiPolicy, ReplyStatus, ReviewStatus, Sentiment, Urgency
from src.models.voice import VoiceProfile
from src.services.notification_service import NotificationDispatcher, get_notification_dispatcher
from src.services.review_status_machine import ReviewStatusMachine
from src.services.scheduler_service import SchedulerService, get_scheduler_service

logger = logging.getLogger(__name__)


def _map_sentiment(val: str) -> Sentiment:
    lower = str(val).lower()
    if "neg" in lower:
        return Sentiment.NEGATIVE
    if "pos" in lower:
        return Sentiment.POSITIVE
    return Sentiment.NEUTRAL


def _map_urgency(val: str) -> Urgency:
    lower = str(val).lower()
    if "crit" in lower:
        return Urgency.CRITICAL
    if "high" in lower:
        return Urgency.HIGH
    if "med" in lower:
        return Urgency.MEDIUM
    return Urgency.LOW


class PipelineOrchestrator:
    """
    Connects Review Ingestion -> AI Classification -> Safety / Hold Gating
    -> AI Generation (Human-Likeness Engine) -> Scheduler -> Reply Scheduled.
    """

    def __init__(
        self,
        scheduler: SchedulerService | None = None,
        notifications: NotificationDispatcher | None = None,
    ) -> None:
        self.scheduler = scheduler or get_scheduler_service()
        self.notifications = notifications or get_notification_dispatcher()

    def orchestrate_review(
        self,
        review: Review,
        db: Session,
        llm_provider: Any | None = None,
    ) -> dict[str, Any]:
        """
        Execute full end-to-end processing pipeline for an ingested review:
        1. Ignore if already replied on Google.
        2. Classify review sentiment, topics, risk flags.
        3. Check tenant policy (auto_all, auto_positive_only, approve_all).
        4. Check critical review condition (1-2 stars) -> notify.
        5. If risk_flag != 'none' or policy requires hold -> route to Hold Queue + notify.
        6. If safe -> generate reply with human-likeness engine (structure randomizer,
           banned phrase check, novelty similarity gate, critic evaluation).
        7. Compute human-timing schedule (randomized delay, active hours, daily cap, burst limit).
        8. Save Reply with status='scheduled' and transition Review to 'scheduled'.
        """
        if review.has_existing_reply or review.status == ReviewStatus.ALREADY_REPLIED:
            logger.info("Review %s already has Google reply. Skipping generation.", review.id)
            return {"status": "already_replied", "review_id": str(review.id)}

        provider = llm_provider or get_llm_provider()
        tenant = review.tenant or db.query(Tenant).filter(Tenant.id == review.tenant_id).first()
        policy = self.scheduler.extract_policy(tenant)
        mode = policy["mode"]
        business_name = tenant.name if tenant else "Our Business"
        business_industry = getattr(tenant, "industry", None) or "Local Service Business"

        # Step 2: Classify Review
        classification_obj = (
            db.query(Classification).filter(Classification.review_id == review.id).first()
        )
        if not classification_obj:
            review_text_for_classify = review.comment or ""
            try:
                ai_class_result = provider.classify(
                    review_text_for_classify,
                    rating=review.star_rating,
                    reviewer_name=review.reviewer_display_name or review.reviewer_name or "",
                    context={"business_name": business_name, "industry": business_industry},
                )
            except Exception as exc:
                logger.warning("Classification LLM error for review %s: %s. Using fallback.", review.id, exc)
                ai_class_result = create_fallback_classification()

            classification_obj = Classification(
                tenant_id=review.tenant_id,
                review_id=review.id,
                sentiment=_map_sentiment(getattr(ai_class_result, "sentiment", "positive")),
                urgency=_map_urgency(getattr(ai_class_result, "urgency", "low")),
                topics=list(getattr(ai_class_result, "topics", [])),
                language=str(getattr(ai_class_result, "language", "en")),
                confidence_score=1.0,
                risk_flag=str(getattr(ai_class_result, "risk_flag", "none")),
                requires_human_review=bool(ai_class_result.requires_human_review),
            )
            db.add(classification_obj)
            db.flush()

        if review.status == ReviewStatus.NEW:
            ReviewStatusMachine.transition(
                review=review,
                target_status=ReviewStatus.CLASSIFIED,
                reason="Review classified",
                db=db,
            )
        else:
            # Reconstruct AI ClassificationResult
            ai_class_result = ClassificationResult(
                rating_band="1-2" if review.star_rating <= 2 else ("3" if review.star_rating == 3 else ("4" if review.star_rating == 4 else "5")),
                has_text=bool(review.comment),
                sentiment="negative" if classification_obj.sentiment == Sentiment.NEGATIVE else ("mixed" if classification_obj.sentiment == Sentiment.NEUTRAL else "positive"),
                topics=cast(list[Literal["speed", "quality", "pricing", "support", "staff", "delivery", "communication", "results", "other"]], classification_obj.topics or []),
                language=cast(Literal["en", "hi", "te", "hinglish", "tenglish", "other"], classification_obj.language or "en"),
                risk_flag=cast(Literal["none", "abusive", "legal_threat", "spam", "suspected_fake", "competitor", "off_topic", "needs_human"], classification_obj.risk_flag or "none"),
            )

        # Step 3: Critical review notification (1-2 stars)
        if review.star_rating in [1, 2]:
            self.notifications.notify_critical_review(
                review=review,
                classification=classification_obj,
            )

        # Step 4: Gating / Hold Queue check
        hold_reason: str | None = None
        if classification_obj.risk_flag != "none":
            hold_reason = f"Safety risk flag detected: '{classification_obj.risk_flag}'"
        elif mode == "approve_all":
            hold_reason = "Tenant policy is set to 'approve_all' (manual moderation required)"
        elif mode == "auto_positive_only" and review.star_rating < 4:
            hold_reason = f"Review star rating ({review.star_rating}) below positive threshold (policy: auto_positive_only)"
        elif classification_obj.requires_human_review:
            hold_reason = "Classification requires human review"

        if hold_reason:
            ReviewStatusMachine.transition(
                review=review,
                target_status=ReviewStatus.HELD,
                reason=hold_reason,
                db=db,
            )
            # Create a draft reply placeholder if none exists
            existing_reply = (
                db.query(Reply)
                .filter(Reply.review_id == review.id)
                .order_by(Reply.created_at.desc())
                .first()
            )
            if not existing_reply:
                draft_reply = Reply(
                    tenant_id=review.tenant_id,
                    review_id=review.id,
                    version=1,
                    reply_text="",
                    status=ReplyStatus.HELD,
                    generation_attempt=0,
                )
                db.add(draft_reply)

            db.add(AuditLog(
                tenant_id=review.tenant_id,
                action="review_routed_to_hold",
                entity_type="review",
                entity_id=str(review.id),
                details={"reason": hold_reason, "risk_flag": classification_obj.risk_flag, "star_rating": review.star_rating},
            ))
            db.commit()

            self.notifications.notify_review_held(
                review=review,
                reason=hold_reason,
                classification=classification_obj,
            )

            logger.info("Review %s routed to Hold Queue: %s", review.id, hold_reason)
            return {
                "status": "held",
                "reason": hold_reason,
                "review_id": str(review.id),
                "risk_flag": classification_obj.risk_flag,
            }

        # Step 5: AI Generation Loop (Human-Likeness Engine)
        ReviewStatusMachine.transition(
            review=review,
            target_status=ReviewStatus.GENERATED,
            reason="AI Generation initiated",
            db=db,
        )

        # Query recent past replies for novelty similarity gate
        past_replies = [
            r.reply_text
            for r in (
                db.query(Reply)
                .join(Reply.review)
                .filter(
                    Review.location_id == review.location_id,
                    Reply.status.in_([ReplyStatus.SCHEDULED, ReplyStatus.PUBLISHED]),
                )
                .order_by(Reply.created_at.desc())
                .limit(50)
                .all()
            )
            if r.reply_text
        ]

        # Query active custom banned phrases
        custom_banned = [
            bp.phrase
            for bp in (
                db.query(BannedPhrase)
                .filter(
                    BannedPhrase.tenant_id == review.tenant_id,
                    BannedPhrase.is_active.is_(True),
                )
                .all()
            )
        ]

        business_name = tenant.name if tenant else "Our Business"

        # Query active VoiceProfile (location-specific first, fallback to tenant default)
        voice_profile = (
            db.query(VoiceProfile)
            .filter(
                VoiceProfile.tenant_id == review.tenant_id,
                VoiceProfile.location_id == review.location_id,
                VoiceProfile.is_active.is_(True),
            )
            .first()
        ) or (
            db.query(VoiceProfile)
            .filter(
                VoiceProfile.tenant_id == review.tenant_id,
                VoiceProfile.location_id.is_(None),
                VoiceProfile.is_active.is_(True),
            )
            .first()
        )
        voice_tone = voice_profile.tone if voice_profile else "warm, authentic, professional"
        sign_off_phrase = voice_profile.sign_off_phrase if voice_profile else None
        special_instructions = voice_profile.special_instructions if voice_profile else None
        allow_emoji = bool(voice_profile and voice_profile.emoji_policy != EmojiPolicy.NEVER)

        # Query active Knowledge Base entries
        kb_entries = [
            f"{kb.title}: {kb.content}"
            for kb in (
                db.query(KnowledgeBaseEntry)
                .filter(
                    KnowledgeBaseEntry.tenant_id == review.tenant_id,
                    KnowledgeBaseEntry.is_active.is_(True),
                )
                .all()
            )
            if kb.location_id is None or kb.location_id == review.location_id
        ]

        pipeline_result = run_human_likeness_pipeline(
            provider=provider,
            classification=ai_class_result,
            reviewer_name=review.reviewer_display_name or review.reviewer_name or "Guest",
            star_rating=review.star_rating,
            review_text=review.comment or "",
            business_name=business_name,
            voice_tone=voice_tone,
            knowledge_base=kb_entries,
            recent_replies=past_replies,
            custom_banned_phrases=custom_banned,
            max_attempts=3,
            sign_off_phrase=sign_off_phrase,
            special_instructions=special_instructions,
            allow_emoji=allow_emoji,
        )

        if pipeline_result.routed_to_hold or not pipeline_result.success:
            reason = pipeline_result.hold_reason or "Failed novelty/critic gates after maximum attempts"
            ReviewStatusMachine.transition(
                review=review,
                target_status=ReviewStatus.HELD,
                reason=reason,
                db=db,
            )
            db.add(AuditLog(
                tenant_id=review.tenant_id,
                action="review_routed_to_hold",
                entity_type="review",
                entity_id=str(review.id),
                details={"reason": reason, "attempts": pipeline_result.attempts, "star_rating": review.star_rating},
            ))
            db.commit()
            self.notifications.notify_review_held(
                review=review,
                reason=reason,
                classification=classification_obj,
            )
            return {
                "status": "held",
                "reason": reason,
                "review_id": str(review.id),
            }

        # Step 6: Timing Scheduler Calculation
        location = review.location
        if not tenant or not location:
            raise ValueError(f"Missing tenant or location for review {review.id}")
        scheduled_for = self.scheduler.calculate_scheduled_time(
            db=db,
            tenant=tenant,
            location=location,
        )

        # Step 7: Create / Update Reply
        critic_score = (
            getattr(pipeline_result.critic_result, "overall_score", 10.0)
            if pipeline_result.critic_result
            else 10.0
        )
        critic_feedback = None
        if pipeline_result.critic_result:
            if hasattr(pipeline_result.critic_result, "model_dump"):
                critic_feedback = pipeline_result.critic_result.model_dump()
            elif hasattr(pipeline_result.critic_result, "to_dict"):
                critic_feedback = pipeline_result.critic_result.to_dict()
        sim_score = (
            getattr(
                pipeline_result.similarity_result,
                "max_cosine_similarity",
                getattr(pipeline_result.similarity_result, "cosine_similarity", 0.0),
            )
            if pipeline_result.similarity_result
            else 0.0
        )

        reply = (
            db.query(Reply)
            .filter(Reply.review_id == review.id)
            .order_by(Reply.created_at.desc())
            .first()
        )
        if reply:
            reply.reply_text = pipeline_result.reply_text
            reply.status = ReplyStatus.SCHEDULED
            reply.scheduled_for = scheduled_for
            reply.generation_attempt = pipeline_result.attempts
            reply.critic_score = critic_score
            reply.critic_feedback = critic_feedback
            reply.similarity_score = sim_score
        else:
            reply = Reply(
                tenant_id=review.tenant_id,
                review_id=review.id,
                version=1,
                reply_text=pipeline_result.reply_text,
                status=ReplyStatus.SCHEDULED,
                scheduled_for=scheduled_for,
                generation_attempt=pipeline_result.attempts,
                critic_score=critic_score,
                critic_feedback=critic_feedback,
                similarity_score=sim_score,
                similarity_check_passed=True,
            )
            db.add(reply)

        ReviewStatusMachine.transition(
            review=review,
            target_status=ReviewStatus.SCHEDULED,
            reason="Reply generated and scheduled with human timing",
            db=db,
        )
        db.add(AuditLog(
            tenant_id=review.tenant_id,
            action="reply_scheduled",
            entity_type="reply",
            entity_id=str(reply.id),
            details={"review_id": str(review.id), "scheduled_for": scheduled_for.isoformat(), "attempts": pipeline_result.attempts},
        ))

        db.commit()

        logger.info(
            "Review %s successfully scheduled for publication at %s (reply: %s)",
            review.id,
            scheduled_for.isoformat(),
            reply.id,
        )

        return {
            "status": "scheduled",
            "reply_id": str(reply.id),
            "review_id": str(review.id),
            "scheduled_for": scheduled_for.isoformat(),
            "attempts": pipeline_result.attempts,
            "critic_score": critic_score,
        }


# Global singleton instance
pipeline_orchestrator = PipelineOrchestrator()


def get_pipeline_orchestrator() -> PipelineOrchestrator:
    return pipeline_orchestrator
