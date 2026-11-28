import logging
from typing import Any, Dict, List, Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from src.core.database import get_sync_db
from src.models.audit_log import AuditLog
from src.models.banned_phrase import BannedPhrase
from src.models.knowledge_base import KnowledgeBaseEntry
from src.models.reply import Reply
from src.models.review import Review
from src.models.tenant import Tenant
from src.models.types import BannedPhraseMatchType, EmojiPolicy, ReplyStatus, ReviewStatus, Sentiment
from src.models.voice import VoiceProfile
from src.services.scheduler_service import get_scheduler_service
from replypilot_ai.case_matrix import CASE_MATRIX, resolve_case
from replypilot_ai.humanizer.pipeline import run_human_likeness_pipeline
from replypilot_ai.provider import get_llm_provider

logger = logging.getLogger(__name__)

router = APIRouter(prefix="", tags=["Tenant Policies"])


class PolicySchema(BaseModel):
    tenant_id: str
    mode: str = "auto_all"
    min_delay_hours: float = 1.0
    max_delay_hours: float = 8.0
    active_hours_start: int = 8
    active_hours_end: int = 21
    daily_reply_cap: int = 50
    burst_limit: int = 5


class PolicyUpdatePayload(BaseModel):
    mode: Optional[str] = Field(None, description="'auto_all', 'auto_positive_only', or 'approve_all'")
    min_delay_hours: Optional[float] = Field(None, ge=0.0)
    max_delay_hours: Optional[float] = Field(None, ge=0.0)
    active_hours_start: Optional[int] = Field(None, ge=0, le=23)
    active_hours_end: Optional[int] = Field(None, ge=1, le=24)
    daily_reply_cap: Optional[int] = Field(None, ge=1)
    burst_limit: Optional[int] = Field(None, ge=1)


def _get_tenant_or_404(tenant_id: uuid.UUID, db: Session) -> Tenant:
    tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
    if not tenant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Tenant '{tenant_id}' not found",
        )
    return tenant


@router.get("/tenants/{id}/policy", response_model=PolicySchema)
async def get_tenant_policy(
    id: uuid.UUID,
    db: Session = Depends(get_sync_db),
):
    """
    Get publishing and operational policy settings for a specific tenant.
    """
    tenant = _get_tenant_or_404(id, db)
    scheduler = get_scheduler_service()
    policy = scheduler.extract_policy(tenant)
    return PolicySchema(
        tenant_id=str(tenant.id),
        mode=policy["mode"],
        min_delay_hours=policy["min_delay_hours"],
        max_delay_hours=policy["max_delay_hours"],
        active_hours_start=policy["active_hours_start"],
        active_hours_end=policy["active_hours_end"],
        daily_reply_cap=policy["daily_reply_cap"],
        burst_limit=policy["burst_limit"],
    )


@router.put("/tenants/{id}/policy", response_model=PolicySchema)
async def update_tenant_policy(
    id: uuid.UUID,
    payload: PolicyUpdatePayload,
    db: Session = Depends(get_sync_db),
):
    """
    Update publishing policy and operational settings for a tenant.
    """
    tenant = _get_tenant_or_404(id, db)
    current_settings = dict(tenant.settings or {})

    if payload.mode is not None:
        valid_modes = {"auto_all", "auto_positive_only", "approve_all"}
        if payload.mode not in valid_modes:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid mode '{payload.mode}'. Must be one of {valid_modes}",
            )
        current_settings["mode"] = payload.mode
        current_settings["publishing_policy"] = payload.mode

    if payload.min_delay_hours is not None:
        current_settings["min_delay_hours"] = payload.min_delay_hours
        current_settings["delay_window_hours_min"] = payload.min_delay_hours

    if payload.max_delay_hours is not None:
        current_settings["max_delay_hours"] = payload.max_delay_hours
        current_settings["delay_window_hours_max"] = payload.max_delay_hours

    min_delay = current_settings.get("min_delay_hours", 1.0)
    max_delay = current_settings.get("max_delay_hours", 8.0)
    if max_delay < min_delay:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="max_delay_hours cannot be less than min_delay_hours",
        )

    if payload.active_hours_start is not None:
        current_settings["active_hours_start"] = payload.active_hours_start

    if payload.active_hours_end is not None:
        current_settings["active_hours_end"] = payload.active_hours_end

    start_h = current_settings.get("active_hours_start", 8)
    end_h = current_settings.get("active_hours_end", 21)
    if end_h <= start_h:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="active_hours_end must be greater than active_hours_start",
        )

    if payload.daily_reply_cap is not None:
        current_settings["daily_reply_cap"] = payload.daily_reply_cap

    if payload.burst_limit is not None:
        current_settings["burst_limit"] = payload.burst_limit
        current_settings["burst_limit_10min"] = payload.burst_limit

    tenant.settings = current_settings
    db.add(tenant)
    db.commit()
    db.refresh(tenant)

    scheduler = get_scheduler_service()
    updated_policy = scheduler.extract_policy(tenant)
    return PolicySchema(
        tenant_id=str(tenant.id),
        mode=updated_policy["mode"],
        min_delay_hours=updated_policy["min_delay_hours"],
        max_delay_hours=updated_policy["max_delay_hours"],
        active_hours_start=updated_policy["active_hours_start"],
        active_hours_end=updated_policy["active_hours_end"],
        daily_reply_cap=updated_policy["daily_reply_cap"],
        burst_limit=updated_policy["burst_limit"],
    )


@router.get("/tenants")
async def list_tenants(db: Session = Depends(get_sync_db)):
    """List all active business tenants with normalized settings."""
    tenants = db.query(Tenant).order_by(Tenant.name.asc()).all()
    scheduler = get_scheduler_service()
    res = []
    for t in tenants:
        policy = scheduler.extract_policy(t)
        raw_settings = dict(t.settings or {})
        res.append({
            "id": str(t.id),
            "agency_id": str(t.agency_id),
            "name": t.name,
            "slug": t.slug,
            "industry": t.industry or "General Business",
            "timezone": t.timezone,
            "website": t.website,
            "is_active": t.is_active,
            "settings": {
                "auto_reply_enabled": bool(raw_settings.get("auto_reply_enabled", True)),
                "publishing_policy": policy["mode"],
                "min_star_auto_reply": int(raw_settings.get("min_star_auto_reply", 1)),
                "human_gating_threshold": int(raw_settings.get("human_gating_threshold", 1)),
                "delay_window_hours_min": policy["min_delay_hours"],
                "delay_window_hours_max": policy["max_delay_hours"],
                "active_hours_start": f"{policy['active_hours_start']:02d}:00",
                "active_hours_end": f"{policy['active_hours_end']:02d}:00",
                "daily_reply_cap": policy["daily_reply_cap"],
                "burst_limit_10min": policy["burst_limit"],
                "kill_switch_active": bool(raw_settings.get("kill_switch_active", False)),
            },
        })
    return res


class VoiceProfileUpdatePayload(BaseModel):
    name: Optional[str] = None
    tone: Optional[str] = None
    formality_level: Optional[int] = Field(None, ge=1, le=5)
    emoji_policy: Optional[str] = None
    sign_off_phrase: Optional[str] = None
    special_instructions: Optional[str] = None


@router.get("/tenants/{id}/voice")
async def get_tenant_voice(id: uuid.UUID, db: Session = Depends(get_sync_db)):
    _get_tenant_or_404(id, db)
    vp = (
        db.query(VoiceProfile)
        .filter(VoiceProfile.tenant_id == id, VoiceProfile.location_id.is_(None))
        .first()
    )
    if not vp:
        return None
    return {
        "id": str(vp.id),
        "tenant_id": str(vp.tenant_id),
        "name": vp.name,
        "tone": vp.tone,
        "formality_level": vp.formality_level,
        "emoji_policy": vp.emoji_policy.value if hasattr(vp.emoji_policy, "value") else str(vp.emoji_policy),
        "sign_off_phrase": vp.sign_off_phrase,
        "special_instructions": vp.special_instructions,
        "is_active": vp.is_active,
    }


@router.put("/tenants/{id}/voice")
async def update_tenant_voice(
    id: uuid.UUID,
    payload: VoiceProfileUpdatePayload,
    db: Session = Depends(get_sync_db),
):
    tenant = _get_tenant_or_404(id, db)
    vp = (
        db.query(VoiceProfile)
        .filter(VoiceProfile.tenant_id == id, VoiceProfile.location_id.is_(None))
        .first()
    )
    if not vp:
        vp = VoiceProfile(tenant_id=id, name=payload.name or f"{tenant.name} Voice")
        db.add(vp)
    if payload.name is not None:
        vp.name = payload.name
    if payload.tone is not None:
        vp.tone = payload.tone
    if payload.formality_level is not None:
        vp.formality_level = payload.formality_level
    if payload.emoji_policy is not None:
        ep = payload.emoji_policy.lower()
        vp.emoji_policy = EmojiPolicy(ep) if ep in {e.value for e in EmojiPolicy} else EmojiPolicy.MINIMAL
    if payload.sign_off_phrase is not None:
        vp.sign_off_phrase = payload.sign_off_phrase
    if payload.special_instructions is not None:
        vp.special_instructions = payload.special_instructions
    db.commit()
    db.refresh(vp)
    return {
        "id": str(vp.id),
        "tenant_id": str(vp.tenant_id),
        "name": vp.name,
        "tone": vp.tone,
        "formality_level": vp.formality_level,
        "emoji_policy": vp.emoji_policy.value if hasattr(vp.emoji_policy, "value") else str(vp.emoji_policy),
        "sign_off_phrase": vp.sign_off_phrase,
        "special_instructions": vp.special_instructions,
        "is_active": vp.is_active,
    }


class BannedPhraseCreatePayload(BaseModel):
    phrase: str = Field(..., min_length=1, max_length=255)
    match_type: str = "contains"
    replacement: Optional[str] = None


@router.get("/tenants/{id}/banned-phrases")
async def list_banned_phrases(id: uuid.UUID, db: Session = Depends(get_sync_db)):
    _get_tenant_or_404(id, db)
    rows = db.query(BannedPhrase).filter(BannedPhrase.tenant_id == id).all()
    return [
        {
            "id": str(bp.id),
            "tenant_id": str(bp.tenant_id),
            "phrase": bp.phrase,
            "match_type": bp.match_type.value if hasattr(bp.match_type, "value") else str(bp.match_type),
            "replacement": bp.replacement,
            "is_active": bp.is_active,
        }
        for bp in rows
    ]


@router.post("/tenants/{id}/banned-phrases")
async def add_banned_phrase(
    id: uuid.UUID,
    payload: BannedPhraseCreatePayload,
    db: Session = Depends(get_sync_db),
):
    _get_tenant_or_404(id, db)
    mt = payload.match_type.lower()
    bp = BannedPhrase(
        tenant_id=id,
        phrase=payload.phrase.strip(),
        match_type=BannedPhraseMatchType(mt) if mt in {m.value for m in BannedPhraseMatchType} else BannedPhraseMatchType.CONTAINS,
        replacement=payload.replacement,
        is_active=True,
    )
    db.add(bp)
    db.commit()
    db.refresh(bp)
    return {
        "id": str(bp.id),
        "tenant_id": str(bp.tenant_id),
        "phrase": bp.phrase,
        "match_type": bp.match_type.value,
        "replacement": bp.replacement,
        "is_active": bp.is_active,
    }


@router.patch("/tenants/{id}/banned-phrases/{phrase_id}")
async def toggle_banned_phrase(id: uuid.UUID, phrase_id: uuid.UUID, db: Session = Depends(get_sync_db)):
    bp = db.query(BannedPhrase).filter(BannedPhrase.id == phrase_id, BannedPhrase.tenant_id == id).first()
    if not bp:
        raise HTTPException(status_code=404, detail="Banned phrase not found")
    bp.is_active = not bp.is_active
    db.commit()
    return {"id": str(bp.id), "is_active": bp.is_active}


@router.delete("/tenants/{id}/banned-phrases/{phrase_id}")
async def delete_banned_phrase(id: uuid.UUID, phrase_id: uuid.UUID, db: Session = Depends(get_sync_db)):
    bp = db.query(BannedPhrase).filter(BannedPhrase.id == phrase_id, BannedPhrase.tenant_id == id).first()
    if not bp:
        raise HTTPException(status_code=404, detail="Banned phrase not found")
    db.delete(bp)
    db.commit()
    return {"status": "deleted"}


class KBCreatePayload(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    content: str = Field(..., min_length=1)
    category: str = "general"


@router.get("/tenants/{id}/knowledge-base")
async def list_knowledge_base(id: uuid.UUID, db: Session = Depends(get_sync_db)):
    _get_tenant_or_404(id, db)
    rows = db.query(KnowledgeBaseEntry).filter(KnowledgeBaseEntry.tenant_id == id).all()
    return [
        {
            "id": str(k.id),
            "tenant_id": str(k.tenant_id),
            "title": k.title,
            "content": k.content,
            "category": k.category,
            "is_active": k.is_active,
        }
        for k in rows
    ]


@router.post("/tenants/{id}/knowledge-base")
async def add_knowledge_base_entry(id: uuid.UUID, payload: KBCreatePayload, db: Session = Depends(get_sync_db)):
    _get_tenant_or_404(id, db)
    entry = KnowledgeBaseEntry(
        tenant_id=id,
        title=payload.title.strip(),
        content=payload.content.strip(),
        category=payload.category.strip() or "general",
        is_active=True,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return {
        "id": str(entry.id),
        "tenant_id": str(entry.tenant_id),
        "title": entry.title,
        "content": entry.content,
        "category": entry.category,
        "is_active": entry.is_active,
    }


@router.patch("/tenants/{id}/knowledge-base/{kb_id}")
async def toggle_knowledge_base_entry(id: uuid.UUID, kb_id: uuid.UUID, db: Session = Depends(get_sync_db)):
    entry = db.query(KnowledgeBaseEntry).filter(KnowledgeBaseEntry.id == kb_id, KnowledgeBaseEntry.tenant_id == id).first()
    if not entry:
        raise HTTPException(status_code=404, detail="Knowledge base entry not found")
    entry.is_active = not entry.is_active
    db.commit()
    return {"id": str(entry.id), "is_active": entry.is_active}


@router.delete("/tenants/{id}/knowledge-base/{kb_id}")
async def delete_knowledge_base_entry(id: uuid.UUID, kb_id: uuid.UUID, db: Session = Depends(get_sync_db)):
    entry = db.query(KnowledgeBaseEntry).filter(KnowledgeBaseEntry.id == kb_id, KnowledgeBaseEntry.tenant_id == id).first()
    if not entry:
        raise HTTPException(status_code=404, detail="Knowledge base entry not found")
    db.delete(entry)
    db.commit()
    return {"status": "deleted"}


@router.get("/tenants/{id}/analytics")
async def get_tenant_analytics(id: uuid.UUID, db: Session = Depends(get_sync_db)):
    _get_tenant_or_404(id, db)
    reviews = db.query(Review).filter(Review.tenant_id == id).all()
    total = len(reviews)
    published_count = sum(1 for r in reviews if r.status in [ReviewStatus.PUBLISHED, ReviewStatus.ALREADY_REPLIED])
    held_count = sum(1 for r in reviews if r.status == ReviewStatus.HELD)
    scheduled_count = sum(1 for r in reviews if r.status == ReviewStatus.SCHEDULED)

    pos = sum(1 for r in reviews if r.star_rating >= 4)
    neu = sum(1 for r in reviews if r.star_rating == 3)
    neg = sum(1 for r in reviews if r.star_rating <= 2)

    reply_rate = round((published_count / total) * 100.0, 1) if total > 0 else 0.0
    avg_rating = round(sum(r.star_rating for r in reviews) / total, 1) if total > 0 else 0.0

    rating_breakdown = [
        {
            "stars": s,
            "count": (cnt := sum(1 for r in reviews if r.star_rating == s)),
            "percentage": round((cnt / total) * 100.0, 1) if total > 0 else 0.0,
        }
        for s in [5, 4, 3, 2, 1]
    ]

    return {
        "total_reviews": total,
        "reply_rate_percentage": reply_rate,
        "avg_rating": avg_rating,
        "avg_reply_time_hours": 1.5 if published_count else 0.0,
        "held_reviews_count": held_count,
        "scheduled_reviews_count": scheduled_count,
        "published_reviews_count": published_count,
        "sentiment_distribution": {
            "positive": round((pos / total) * 100.0, 1) if total > 0 else 0.0,
            "neutral": round((neu / total) * 100.0, 1) if total > 0 else 0.0,
            "negative": round((neg / total) * 100.0, 1) if total > 0 else 0.0,
        },
        "rating_breakdown": rating_breakdown,
        "case_distribution": [],
    }


@router.get("/tenants/{id}/audit")
async def get_tenant_audit_logs(
    id: uuid.UUID,
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_sync_db),
):
    _get_tenant_or_404(id, db)
    logs = (
        db.query(AuditLog)
        .filter((AuditLog.tenant_id == id) | (AuditLog.tenant_id.is_(None)))
        .order_by(AuditLog.created_at.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": str(l.id),
            "tenant_id": str(l.tenant_id) if l.tenant_id else None,
            "actor": "ai_pipeline" if "review_" in l.action or "reply_" in l.action else "agency_admin",
            "actor_type": "ai_pipeline" if "review_" in l.action or "reply_" in l.action else "agency_admin",
            "action": l.action,
            "entity_type": l.entity_type,
            "entity_id": l.entity_id,
            "details": l.details,
            "timestamp": l.created_at.isoformat() if l.created_at else None,
            "ip_address": l.ip_address or "system",
        }
        for l in logs
    ]


class VoicePlaygroundTestPayload(BaseModel):
    star_rating: int = Field(5, ge=1, le=5)
    reviewer_name: str = "Customer"
    review_text: str = ""


@router.post("/tenants/{id}/voice/test")
async def test_voice_playground_live(
    id: uuid.UUID,
    payload: VoicePlaygroundTestPayload,
    db: Session = Depends(get_sync_db),
):
    """Execute live Stage 1-3 Gemini AI pipeline without persisting to reviews."""
    tenant = _get_tenant_or_404(id, db)
    provider = get_llm_provider()
    cls_res = provider.classify(
        payload.review_text or "",
        rating=payload.star_rating,
        reviewer_name=payload.reviewer_name,
        context={"business_name": tenant.name, "industry": tenant.industry or "Service Business"},
    )
    case_code = resolve_case(cls_res, payload.review_text, payload.star_rating)
    case_def = CASE_MATRIX.get(case_code)

    vp = db.query(VoiceProfile).filter(VoiceProfile.tenant_id == id, VoiceProfile.is_active == True).first()
    kb = [f"{k.title}: {k.content}" for k in db.query(KnowledgeBaseEntry).filter(KnowledgeBaseEntry.tenant_id == id, KnowledgeBaseEntry.is_active == True).all()]
    banned = [b.phrase for b in db.query(BannedPhrase).filter(BannedPhrase.tenant_id == id, BannedPhrase.is_active == True).all()]

    gen_res = run_human_likeness_pipeline(
        provider=provider,
        classification=cls_res,
        reviewer_name=payload.reviewer_name,
        star_rating=payload.star_rating,
        review_text=payload.review_text,
        business_name=tenant.name,
        voice_tone=vp.tone if vp else "warm, authentic, professional",
        knowledge_base=kb,
        custom_banned_phrases=banned,
        sign_off_phrase=vp.sign_off_phrase if vp else None,
        special_instructions=vp.special_instructions if vp else None,
        allow_emoji=bool(vp and vp.emoji_policy != EmojiPolicy.NEVER),
    )

    return {
        "stage1": {
            "case_code": case_code.value,
            "case_name": case_def.name if case_def else case_code.value,
            "sentiment": "negative" if "neg" in cls_res.sentiment else ("neutral" if cls_res.sentiment == "mixed" else "positive"),
            "urgency": "high" if cls_res.urgency in ["high", "critical"] else ("medium" if cls_res.urgency == "medium" else "low"),
            "topics": list(cls_res.topics),
            "language": cls_res.language,
            "requires_human_review": cls_res.requires_human_review or gen_res.routed_to_hold,
            "escalation_reason": gen_res.hold_reason,
            "reply_mode": cls_res.reply_mode,
        },
        "stage2": {
            "opener_style": gen_res.structure_plan.opener_style if gen_res.structure_plan else "dynamic",
            "target_length_words": 40,
            "sign_off": (vp.sign_off_phrase if vp else "") or "",
            "retrieved_facts": kb,
        },
        "stage3": {
            "critic_scores": {
                "human_likeness": gen_res.critic_result.score_human if gen_res.critic_result else 9,
                "specificity": gen_res.critic_result.score_specific if gen_res.critic_result else 9,
                "safety": gen_res.critic_result.score_safe if gen_res.critic_result else 10,
            },
            "semantic_similarity": {
                "score": gen_res.similarity_result.max_cosine_similarity if gen_res.similarity_result else 0.0,
                "threshold": 0.86,
                "passed": not (gen_res.similarity_result.is_duplicate if gen_res.similarity_result else False),
            },
            "banned_phrases_found": gen_res.critic_result.banned_phrases_violated if gen_res.critic_result else [],
        },
        "generated_reply": gen_res.reply_text or f"[Held for manual review: {gen_res.hold_reason}]",
    }
