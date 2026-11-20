import json
import logging
from typing import Any, Dict, List, Optional
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from src.core.database import get_sync_db
from src.core.tenant import get_current_tenant_id
from src.models.location import Location
from src.models.private_feedback import PrivateFeedback
from src.models.qr_campaign import QRCampaign
from src.models.tenant import Tenant
from replypilot_ai.provider import get_llm_provider

logger = logging.getLogger(__name__)

router = APIRouter(prefix="", tags=["Smart QR & Review Acquisition"])


# ------------------------------------------------------------------------------
# Schemas
# ------------------------------------------------------------------------------

class QRCampaignCreate(BaseModel):
    title: str = Field(..., max_length=255)
    slug: str = Field(..., max_length=64)
    location_id: Optional[uuid.UUID] = None
    target_type: str = "google_review"
    google_place_id: Optional[str] = None
    google_review_url: Optional[str] = None
    min_public_rating: int = 4
    theme_color: str = "#2563eb"
    call_to_action: str = "Scan to rate your experience & share your feedback"


class QRCampaignUpdate(BaseModel):
    title: Optional[str] = None
    target_type: Optional[str] = None
    google_place_id: Optional[str] = None
    google_review_url: Optional[str] = None
    min_public_rating: Optional[int] = None
    theme_color: Optional[str] = None
    call_to_action: Optional[str] = None
    is_active: Optional[bool] = None


class CustomerAIGenerateRequest(BaseModel):
    star_rating: int = 5
    selected_tags: List[str] = Field(default_factory=list)
    customer_notes: Optional[str] = None


class PrivateFeedbackCreate(BaseModel):
    star_rating: int = Field(..., ge=1, le=3)
    feedback_text: str = Field(..., min_length=3)
    customer_name: Optional[str] = None
    customer_phone: Optional[str] = None
    customer_email: Optional[str] = None


class FeedbackStatusUpdate(BaseModel):
    status: str = Field(..., description="new, in_progress, resolved")
    resolution_notes: Optional[str] = None


# ------------------------------------------------------------------------------
# Helper Formatters
# ------------------------------------------------------------------------------

def _format_campaign(camp: QRCampaign, host_url: str = "http://localhost:3000") -> Dict[str, Any]:
    qr_url = f"{host_url}/r/{camp.slug}"
    return {
        "id": str(camp.id),
        "tenant_id": str(camp.tenant_id),
        "location_id": str(camp.location_id) if camp.location_id else None,
        "slug": camp.slug,
        "title": camp.title,
        "target_type": camp.target_type,
        "google_place_id": camp.google_place_id,
        "google_review_url": camp.google_review_url or f"https://search.google.com/local/writereview?placeid={camp.google_place_id or 'ChIJidm-smart-tech'}",
        "min_public_rating": camp.min_public_rating,
        "theme_color": camp.theme_color,
        "logo_url": camp.logo_url,
        "call_to_action": camp.call_to_action,
        "scans_count": camp.scans_count,
        "positive_clicks_count": camp.positive_clicks_count,
        "private_feedbacks_count": camp.private_feedbacks_count,
        "is_active": camp.is_active,
        "public_url": qr_url,
        "created_at": camp.created_at.isoformat() if camp.created_at else None,
        "updated_at": camp.updated_at.isoformat() if camp.updated_at else None,
    }


def _format_feedback(fb: PrivateFeedback) -> Dict[str, Any]:
    return {
        "id": str(fb.id),
        "tenant_id": str(fb.tenant_id),
        "campaign_id": str(fb.campaign_id),
        "customer_name": fb.customer_name or "Anonymous Customer",
        "customer_phone": fb.customer_phone,
        "customer_email": fb.customer_email,
        "star_rating": fb.star_rating,
        "feedback_text": fb.feedback_text,
        "status": fb.status,
        "resolution_notes": fb.resolution_notes,
        "created_at": fb.created_at.isoformat() if fb.created_at else None,
    }


# ------------------------------------------------------------------------------
# Public Customer Endpoints (Accessed when scanning QR Standee)
# ------------------------------------------------------------------------------

@router.get("/qr/resolve/{slug}")
async def resolve_qr_campaign(
    slug: str,
    db: Session = Depends(get_sync_db),
):
    """
    Public resolver when customer scans physical standee or taps NFC card.
    Increments scans_count and returns business profile context for mobile app.
    """
    campaign = db.query(QRCampaign).filter(QRCampaign.slug == slug, QRCampaign.is_active == True).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="QR campaign not found or inactive")

    # Increment scan analytics
    campaign.scans_count += 1
    db.commit()

    # Fetch tenant information
    tenant = db.query(Tenant).filter(Tenant.id == campaign.tenant_id).first()
    business_name = tenant.name if tenant else "IDM Smart Tech"
    industry = tenant.industry if tenant else "Digital Marketing & Tech Solutions"

    # Default industry-specific tags
    default_tags = [
        "Fast Turnaround",
        "Quality Work",
        "Great Communication",
        "SEO Results",
        "Web Development",
        "Highly Recommended",
    ]

    return {
        "slug": campaign.slug,
        "business_name": business_name,
        "industry": industry,
        "theme_color": campaign.theme_color,
        "min_public_rating": campaign.min_public_rating,
        "call_to_action": campaign.call_to_action,
        "google_review_url": campaign.google_review_url or "https://search.google.com/local/writereview?placeid=ChIJidm-smart-tech",
        "available_tags": default_tags,
    }


@router.post("/qr/{slug}/ai-generate")
async def generate_customer_reviews(
    slug: str,
    req: CustomerAIGenerateRequest,
    db: Session = Depends(get_sync_db),
):
    """
    Generates 3 varied, natural, SEO-keyword-rich review options for the customer
    using the live Gemini 2.5 Flash engine.
    """
    campaign = db.query(QRCampaign).filter(QRCampaign.slug == slug).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")

    tenant = db.query(Tenant).filter(Tenant.id == campaign.tenant_id).first()
    business_name = tenant.name if tenant else "IDM Smart Tech"
    industry = tenant.industry if tenant else "Digital Marketing, Web & App Development"

    tags_str = ", ".join(req.selected_tags) if req.selected_tags else "Great service, reliable team, fast response"
    notes_str = f"Specific highlight: {req.customer_notes}" if req.customer_notes else ""

    prompt = (
        f"You are helping a customer write a genuine, natural 5-star Google review for '{business_name}' "
        f"({industry}).\n"
        f"Customer highlights selected: {tags_str}. {notes_str}\n\n"
        f"Write exactly 3 distinct review options:\n"
        f"Option 1: Short & enthusiastic (1-2 sentences)\n"
        f"Option 2: Detailed and professional with local/service keywords (2-3 sentences)\n"
        f"Option 3: Results & outcome-focused (2-3 sentences)\n\n"
        f"Do NOT sound like a corporate robot or AI bot. Sound like an authentic happy customer.\n"
        f"Return ONLY valid JSON in this exact structure without markdown backticks:\n"
        f'{{"options": ["text 1", "text 2", "text 3"]}}'
    )

    provider = get_llm_provider()
    try:
        raw_output = provider.generate(prompt)
        cleaned = raw_output.strip()
        if cleaned.startswith("```json"):
            cleaned = cleaned[7:]
        if cleaned.startswith("```"):
            cleaned = cleaned[3:]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
        data = json.loads(cleaned.strip())
        options = data.get("options", [])
    except Exception as exc:
        logger.warning("Gemini AI review generation fallback: %s", exc)
        options = [
            f"Had a great experience with {business_name}! The team was very professional and delivered outstanding results. Highly recommended!",
            f"Super impressed by the quality of work from {business_name}. Communication was smooth and their technical expertise is top notch.",
            f"Excellent digital services from {business_name}. Reliable, responsive, and truly results-oriented. Will definitely work with them again!",
        ]

    return {
        "status": "success",
        "business_name": business_name,
        "options": options,
    }


@router.post("/qr/{slug}/feedback")
async def submit_private_feedback(
    slug: str,
    fb: PrivateFeedbackCreate,
    db: Session = Depends(get_sync_db),
):
    """
    Submits negative feedback (1-3 stars) privately to the business owner.
    Intercepts the negative review before it ever reaches Google Maps!
    """
    campaign = db.query(QRCampaign).filter(QRCampaign.slug == slug).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")

    record = PrivateFeedback(
        tenant_id=campaign.tenant_id,
        campaign_id=campaign.id,
        customer_name=fb.customer_name or "Anonymous Customer",
        customer_phone=fb.customer_phone,
        customer_email=fb.customer_email,
        star_rating=fb.star_rating,
        feedback_text=fb.feedback_text,
        status="new",
    )
    db.add(record)
    campaign.private_feedbacks_count += 1
    db.commit()
    db.refresh(record)

    logger.info("Negative feedback intercepted for campaign %s: rating=%d", slug, fb.star_rating)

    return {
        "status": "received",
        "message": "Thank you for letting us know. Your comments have been shared privately with our management team for immediate resolution.",
        "feedback_id": str(record.id),
    }


@router.post("/qr/{slug}/positive-click")
async def record_positive_click(
    slug: str,
    db: Session = Depends(get_sync_db),
):
    """Tracks when customer clicks 'Copy & Open Google Maps'."""
    campaign = db.query(QRCampaign).filter(QRCampaign.slug == slug).first()
    if campaign:
        campaign.positive_clicks_count += 1
        db.commit()
    return {"status": "ok"}


# ------------------------------------------------------------------------------
# Authenticated Agency & Tenant Dashboard Endpoints
# ------------------------------------------------------------------------------

@router.get("/qr/campaigns")
async def list_campaigns(
    tenant_id: Optional[uuid.UUID] = Query(None),
    db: Session = Depends(get_sync_db),
):
    """List all QR campaigns for the active tenant."""
    eff_tenant_id = tenant_id or get_current_tenant_id()
    query = db.query(QRCampaign)
    if eff_tenant_id:
        query = query.filter(QRCampaign.tenant_id == eff_tenant_id)
    campaigns = query.order_by(QRCampaign.created_at.desc()).all()
    return [_format_campaign(c) for c in campaigns]


@router.post("/qr/campaigns")
async def create_campaign(
    camp_in: QRCampaignCreate,
    tenant_id: Optional[uuid.UUID] = Query(None),
    db: Session = Depends(get_sync_db),
):
    """Create a new dynamic QR campaign."""
    eff_tenant_id = tenant_id or get_current_tenant_id()
    if not eff_tenant_id:
        tenant = db.query(Tenant).first()
        eff_tenant_id = tenant.id if tenant else uuid.uuid4()

    existing = db.query(QRCampaign).filter(QRCampaign.slug == camp_in.slug).first()
    if existing:
        raise HTTPException(status_code=400, detail=f"Slug '{camp_in.slug}' already exists")

    campaign = QRCampaign(
        tenant_id=eff_tenant_id,
        location_id=camp_in.location_id,
        slug=camp_in.slug,
        title=camp_in.title,
        target_type=camp_in.target_type,
        google_place_id=camp_in.google_place_id,
        google_review_url=camp_in.google_review_url,
        min_public_rating=camp_in.min_public_rating,
        theme_color=camp_in.theme_color,
        call_to_action=camp_in.call_to_action,
    )
    db.add(campaign)
    db.commit()
    db.refresh(campaign)

    return _format_campaign(campaign)


@router.patch("/qr/campaigns/{id}")
async def update_campaign(
    id: uuid.UUID,
    camp_in: QRCampaignUpdate,
    db: Session = Depends(get_sync_db),
):
    """Update an existing QR campaign."""
    campaign = db.query(QRCampaign).filter(QRCampaign.id == id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")

    for field, val in camp_in.model_dump(exclude_unset=True).items():
        setattr(campaign, field, val)

    db.commit()
    db.refresh(campaign)
    return _format_campaign(campaign)


@router.delete("/qr/campaigns/{id}")
async def delete_campaign(
    id: uuid.UUID,
    db: Session = Depends(get_sync_db),
):
    """Delete a QR campaign."""
    campaign = db.query(QRCampaign).filter(QRCampaign.id == id).first()
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")

    db.delete(campaign)
    db.commit()
    return {"status": "deleted", "id": str(id)}


@router.get("/qr/feedbacks")
async def list_private_feedbacks(
    tenant_id: Optional[uuid.UUID] = Query(None),
    status_filter: Optional[str] = Query(None),
    db: Session = Depends(get_sync_db),
):
    """List intercepted private feedback (1-3 stars) for agency dashboard."""
    eff_tenant_id = tenant_id or get_current_tenant_id()
    query = db.query(PrivateFeedback)
    if eff_tenant_id:
        query = query.filter(PrivateFeedback.tenant_id == eff_tenant_id)
    if status_filter:
        query = query.filter(PrivateFeedback.status == status_filter)

    feedbacks = query.order_by(PrivateFeedback.created_at.desc()).all()
    return [_format_feedback(fb) for fb in feedbacks]


@router.patch("/qr/feedbacks/{id}/status")
async def update_feedback_status(
    id: uuid.UUID,
    req: FeedbackStatusUpdate,
    db: Session = Depends(get_sync_db),
):
    """Update status of a private feedback record (new -> in_progress -> resolved)."""
    feedback = db.query(PrivateFeedback).filter(PrivateFeedback.id == id).first()
    if not feedback:
        raise HTTPException(status_code=404, detail="Feedback not found")

    feedback.status = req.status
    if req.resolution_notes is not None:
        feedback.resolution_notes = req.resolution_notes

    db.commit()
    db.refresh(feedback)
    return _format_feedback(feedback)
