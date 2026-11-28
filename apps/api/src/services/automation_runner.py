import asyncio
from datetime import datetime, timezone
import logging
import sys
from typing import Any, Dict, Optional

from src.core.config import settings
from src.core.database import Base, SyncSessionLocal, sync_engine
from src.models.agency import Agency
from src.models.audit_log import AuditLog
from src.models.banned_phrase import BannedPhrase
from src.models.knowledge_base import KnowledgeBaseEntry
from src.models.location import Location
from src.models.qr_campaign import QRCampaign
from src.models.review import Review
from src.models.tenant import Tenant
from src.models.types import EmojiPolicy, ReviewStatus
from src.models.user import User
from src.models.voice import VoiceProfile
from src.services.google_service import get_google_client
from src.services.ingestion_service import IngestionService
from src.services.kill_switch_service import get_kill_switch_service
from src.services.pipeline_orchestrator import get_pipeline_orchestrator
from src.services.publishing_service import get_publishing_service

logger = logging.getLogger(__name__)

_cycle_lock = asyncio.Lock()
_status_snapshot: Dict[str, Any] = {
    "enabled": settings.ENABLE_BACKGROUND_AUTOMATION,
    "running": False,
    "started_at": None,
    "last_tick_at": None,
    "last_poll_at": None,
    "cycle_count": 0,
    "last_publish_result": None,
    "last_google_error": None,
    "poll_interval_seconds": settings.POLL_INTERVAL_SECONDS,
    "publish_interval_seconds": settings.PUBLISH_SCAN_INTERVAL_SECONDS,
}


def get_automation_status_snapshot() -> Dict[str, Any]:
    return dict(_status_snapshot)


def bootstrap_database() -> None:
    """
    Ensure all tables exist and initialize clean production baseline for IDM Smart Tech
    on fresh deployments (e.g. AppSail container startup), plus hydrate kill switches.
    """
    Base.metadata.create_all(bind=sync_engine)
    db = SyncSessionLocal()
    try:
        # Hydrate persisted kill switch state
        ks = get_kill_switch_service()
        agencies = db.query(Agency).all()
        for ag in agencies:
            if (ag.settings or {}).get("global_kill_switch"):
                ks.set_global_halt(True)

        tenants = db.query(Tenant).all()
        for t in tenants:
            if (t.settings or {}).get("kill_switch_active"):
                ks.set_tenant_halt(t.id, True)

        if tenants:
            return

        from src.core.auth import UserRole
        from src.core.security import hash_password

        agency = Agency(
            id="10000000-0000-0000-0000-000000000001",
            name="IDM Smart Tech",
            slug="idm-smart-tech",
            settings={"indic_multilingual": True, "auto_pilot": True, "critic_gate": True, "rag_kb": True},
        )
        db.add(agency)
        db.flush()

        admin_user = User(
            id="20000000-0000-0000-0000-000000000001",
            agency_id=agency.id,
            email="maruthisaiteja9@gmail.com",
            hashed_password=hash_password("idmsmarttech2026!"),
            full_name="Maruthi Sai Teja",
            role=UserRole.AGENCY_ADMIN,
            is_active=True,
        )
        db.add(admin_user)

        tenant = Tenant(
            id="30000000-0000-0000-0000-000000000001",
            agency_id=agency.id,
            name="IDM Smart Tech",
            slug="idm-smart-tech",
            industry="Digital Marketing, Web & App Development, Tech Solutions",
            timezone="Asia/Kolkata",
            website="https://idmsmarttech.com",
            is_active=True,
            settings={
                "auto_reply_enabled": True,
                "mode": "auto_all",
                "publishing_policy": "auto_all",
                "min_star_auto_reply": 1,
                "human_gating_threshold": 1,
                "min_delay_hours": 1.0,
                "max_delay_hours": 3.0,
                "delay_window_hours_min": 1.0,
                "delay_window_hours_max": 3.0,
                "active_hours_start": "08:30",
                "active_hours_end": "21:00",
                "daily_reply_cap": 50,
                "burst_limit": 5,
                "burst_limit_10min": 5,
                "kill_switch_active": False,
            },
        )
        db.add(tenant)
        db.flush()

        voice_profile = VoiceProfile(
            id="40000000-0000-0000-0000-000000000001",
            tenant_id=tenant.id,
            location_id=None,
            name="IDM Smart Tech Professional Voice",
            tone="professional, innovative, tech-forward, appreciative, results-driven",
            formality_level=3,
            emoji_policy=EmojiPolicy.MINIMAL,
            sign_off_phrase="Warm regards, Team IDM Smart Tech",
            special_instructions=(
                "Address clients warmly. Acknowledge project results (SEO, web design, marketing ROI). "
                "Emphasize technical excellence and long-term partnership."
            ),
            is_active=True,
        )
        db.add(voice_profile)

        db.add_all([
            KnowledgeBaseEntry(
                id="50000000-0000-0000-0000-000000000001",
                tenant_id=tenant.id,
                category="services",
                title="Core Services & Solutions",
                content="IDM Smart Tech provides Custom Web Development, Mobile Apps (iOS/Android), SEO & Local Search Optimization, Performance Marketing, and Cloud Solutions.",
            ),
            KnowledgeBaseEntry(
                id="50000000-0000-0000-0000-000000000002",
                tenant_id=tenant.id,
                category="contact",
                title="Business Contact & Support",
                content="Official Support Email: maruthisaiteja9@gmail.com | Business Hours: Monday to Saturday, 9:00 AM to 7:00 PM IST.",
            ),
        ])

        for phrase in [
            "valued customer",
            "we sincerely appreciate",
            "thank you for taking the time",
            "your feedback is important",
            "rest assured",
            "we strive",
            "do not hesitate to",
        ]:
            db.add(BannedPhrase(tenant_id=tenant.id, phrase=phrase, match_type="contains", is_active=True))

        db.add(QRCampaign(
            tenant_id=tenant.id,
            slug="idm-smart-tech",
            title="IDM Smart Tech - Official Smart Standee",
            google_place_id="ChIJidm-smart-tech",
            google_review_url="https://search.google.com/local/writereview?placeid=ChIJidm-smart-tech",
            min_public_rating=4,
            theme_color="#2563eb",
            call_to_action="Scan to rate your experience & share your feedback",
        ))
        db.commit()
        logger.info("Bootstrapped fresh ReplyPilot database with IDM Smart Tech tenant.")
    except Exception as exc:
        logger.exception("Database bootstrap failed: %s", exc)
        db.rollback()
    finally:
        db.close()


def _execute_sync_cycle(poll_google: bool) -> Dict[str, Any]:
    db = SyncSessionLocal()
    orchestrated = 0
    poll_results = []
    publish_result = None
    google_err: Optional[str] = None
    try:
        # 1. Poll active locations from Google Business Profile if scheduled
        if poll_google:
            locations = db.query(Location).filter(Location.is_active == True).all()
            if locations:
                ing = IngestionService(get_google_client())
                for loc in locations:
                    try:
                        res = ing.backfill_location(loc.id, db=db, orchestrate_unreplied=True)
                        poll_results.append(res)
                    except Exception as exc:
                        google_err = f"{type(exc).__name__}: {str(exc)}"
                        logger.warning("Background poll error for location %s: %s", loc.id, google_err)
                        db.rollback()

        # 2. Orchestrate any un-processed ReviewStatus.NEW reviews (e.g. from Pub/Sub)
        pending_new = (
            db.query(Review)
            .filter(Review.status == ReviewStatus.NEW)
            .order_by(Review.created_at.asc())
            .limit(20)
            .all()
        )
        if pending_new:
            orch = get_pipeline_orchestrator()
            for rev in pending_new:
                try:
                    orch.orchestrate_review(rev, db=db)
                    orchestrated += 1
                except Exception as exc:
                    logger.warning("Background orchestration error for review %s: %s", rev.id, exc)
                    db.rollback()

        # 3. Publish all due scheduled replies
        pub = get_publishing_service()
        publish_result = pub.publish_scheduled_replies(db=db)
    finally:
        db.close()

    return {
        "orchestrated_new": orchestrated,
        "poll_results": poll_results,
        "publish_result": publish_result,
        "google_error": google_err,
    }


async def run_single_automation_cycle(poll_google: bool = False) -> Dict[str, Any]:
    async with _cycle_lock:
        result = await asyncio.to_thread(_execute_sync_cycle, poll_google)
        now_iso = datetime.now(timezone.utc).isoformat()
        _status_snapshot["last_tick_at"] = now_iso
        _status_snapshot["cycle_count"] += 1
        _status_snapshot["last_publish_result"] = result.get("publish_result")
        if poll_google:
            _status_snapshot["last_poll_at"] = now_iso
            _status_snapshot["last_google_error"] = result.get("google_error")
        return result


async def run_automation_loop() -> None:
    """Periodic background loop running inside FastAPI lifespan."""
    _status_snapshot["running"] = True
    _status_snapshot["started_at"] = datetime.now(timezone.utc).isoformat()
    last_poll_ts = 0.0
    logger.info(
        "Started embedded automation runner (publish=%ds, poll=%ds)",
        settings.PUBLISH_SCAN_INTERVAL_SECONDS,
        settings.POLL_INTERVAL_SECONDS,
    )
    try:
        while True:
            try:
                now_mono = asyncio.get_event_loop().time()
                should_poll = (now_mono - last_poll_ts) >= max(60, settings.POLL_INTERVAL_SECONDS)
                if should_poll:
                    last_poll_ts = now_mono
                await run_single_automation_cycle(poll_google=should_poll)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.exception("Automation loop iteration error: %s", exc)
            await asyncio.sleep(max(15, settings.PUBLISH_SCAN_INTERVAL_SECONDS))
    except asyncio.CancelledError:
        _status_snapshot["running"] = False
        logger.info("Stopped embedded automation runner.")
