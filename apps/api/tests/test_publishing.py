import base64
from datetime import datetime, timedelta, timezone
import json
from typing import Any, Dict
import uuid
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from src.core.database import Base, get_sync_db
from src.core.security import encrypt_token
from src.main import app
from src.models.agency import Agency
from src.models.classification import Classification
from src.models.edit_pair import EditPair
from src.models.google_connection import GoogleConnection
from src.models.location import Location
from src.models.reply import Reply
from src.models.review import Review
from src.models.tenant import Tenant
from src.models.types import ReplyStatus, ReviewStatus, Sentiment, Urgency
from src.models.user import User
from src.services.google_service import GoogleService, reset_mock_google_client, get_google_client
from src.services.kill_switch_service import get_kill_switch_service
from src.services.notification_service import get_notification_dispatcher
from src.services.pipeline_orchestrator import get_pipeline_orchestrator
from src.services.publishing_service import get_publishing_service
from src.services.scheduler_service import get_scheduler_service
from replypilot_google.client_interface import GoogleRateLimitError


@pytest.fixture(autouse=True)
def clean_state():
    """Reset kill-switches and notifications before and after each test."""
    get_kill_switch_service().reset()
    get_notification_dispatcher().recorder.clear()
    yield
    get_kill_switch_service().reset()
    get_notification_dispatcher().recorder.clear()


@pytest.fixture
def db_session():
    """Create an isolated in-memory SQLite database for testing."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    SessionFactory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = SessionFactory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client(db_session):
    """FastAPI TestClient with overridden get_sync_db dependency."""
    reset_mock_google_client()
    get_kill_switch_service().reset()
    get_notification_dispatcher().recorder.clear()

    def _override_get_sync_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_sync_db] = _override_get_sync_db
    test_client = TestClient(app)
    yield test_client
    app.dependency_overrides.clear()
    get_kill_switch_service().reset()
    get_notification_dispatcher().recorder.clear()


@pytest.fixture
def seed_data(db_session):
    """Seed Agency, Tenant, GoogleConnection, Location, and User."""
    agency = Agency(
        name="Apex Marketing Group",
        slug="apex-marketing",
        settings={"tier": "enterprise"},
    )
    db_session.add(agency)
    db_session.flush()

    tenant = Tenant(
        agency_id=agency.id,
        name="Premier Dental Austin",
        slug="premier-dental",
        industry="Healthcare",
        timezone="America/Chicago",
        settings={
            "mode": "auto_all",
            "min_delay_hours": 1.0,
            "max_delay_hours": 8.0,
            "active_hours_start": 8,
            "active_hours_end": 21,
            "daily_reply_cap": 50,
            "burst_limit": 5,
        },
    )
    db_session.add(tenant)
    db_session.flush()

    user = User(
        agency_id=agency.id,
        client_tenant_id=tenant.id,
        email="operator@premierdental.com",
        hashed_password="hashed_secret",
        role="agency_member",
        full_name="Dental Staff Operator",
    )
    db_session.add(user)
    db_session.flush()

    conn = GoogleConnection(
        tenant_id=tenant.id,
        google_account_id="accounts/1001",
        account_email="test@premierdental.com",
        encrypted_access_token=encrypt_token("mock-access-token"),
        encrypted_refresh_token=encrypt_token("mock-refresh-token"),
        status="active",
        expires_at=datetime.now(timezone.utc) + timedelta(hours=2),
    )
    db_session.add(conn)
    db_session.flush()

    location = Location(
        tenant_id=tenant.id,
        google_connection_id=conn.id,
        google_location_id="accounts/1001/locations/loc-downtown",
        name="Premier Dental Downtown Clinic",
        timezone="America/Chicago",
        is_active=True,
    )
    db_session.add(location)
    db_session.commit()
    db_session.refresh(tenant)
    db_session.refresh(location)

    return {
        "agency": agency,
        "tenant": tenant,
        "location": location,
        "connection": conn,
        "user": user,
    }


# ==============================================================================
# 1. Publishing Policy & Settings Tests
# ==============================================================================

def test_get_tenant_policy_defaults(client, seed_data):
    tenant = seed_data["tenant"]
    resp = client.get(f"/tenants/{tenant.id}/policy")
    assert resp.status_code == 200
    data = resp.json()

    assert data["tenant_id"] == str(tenant.id)
    assert data["mode"] == "auto_all"
    assert data["min_delay_hours"] == 1.0
    assert data["max_delay_hours"] == 8.0
    assert data["active_hours_start"] == 8
    assert data["active_hours_end"] == 21
    assert data["daily_reply_cap"] == 50
    assert data["burst_limit"] == 5


def test_update_tenant_policy_valid(client, seed_data):
    tenant = seed_data["tenant"]
    payload = {
        "mode": "auto_positive_only",
        "min_delay_hours": 2.5,
        "max_delay_hours": 6.0,
        "active_hours_start": 9,
        "active_hours_end": 20,
        "daily_reply_cap": 30,
        "burst_limit": 3,
    }
    resp = client.put(f"/tenants/{tenant.id}/policy", json=payload)
    assert resp.status_code == 200
    data = resp.json()

    assert data["mode"] == "auto_positive_only"
    assert data["min_delay_hours"] == 2.5
    assert data["max_delay_hours"] == 6.0
    assert data["active_hours_start"] == 9
    assert data["active_hours_end"] == 20
    assert data["daily_reply_cap"] == 30
    assert data["burst_limit"] == 3


def test_update_tenant_policy_validation_errors(client, seed_data):
    tenant = seed_data["tenant"]

    # Invalid mode
    resp = client.put(f"/tenants/{tenant.id}/policy", json={"mode": "invalid_mode"})
    assert resp.status_code == 400
    assert "Invalid mode" in resp.json()["detail"]

    # max_delay < min_delay
    resp = client.put(f"/tenants/{tenant.id}/policy", json={"min_delay_hours": 10.0, "max_delay_hours": 2.0})
    assert resp.status_code == 400
    assert "max_delay_hours cannot be less than min_delay_hours" in resp.json()["detail"]

    # active_hours_end <= active_hours_start
    resp = client.put(f"/tenants/{tenant.id}/policy", json={"active_hours_start": 18, "active_hours_end": 10})
    assert resp.status_code == 400
    assert "active_hours_end must be greater than active_hours_start" in resp.json()["detail"]


# ==============================================================================
# 2. Human-Timing Scheduler Tests
# ==============================================================================

def test_scheduler_randomized_delay_within_window(db_session, seed_data):
    scheduler = get_scheduler_service()
    tenant = seed_data["tenant"]
    location = seed_data["location"]

    # Reference time at 10:00 AM Central (safe active hour)
    ref_time = datetime(2026, 11, 19, 16, 0, 0, tzinfo=timezone.utc)  # 10:00 CST
    scheduled_time = scheduler.calculate_scheduled_time(
        db=db_session,
        tenant=tenant,
        location=location,
        reference_time=ref_time,
    )

    delay_hours = (scheduled_time - ref_time).total_seconds() / 3600.0
    assert 1.0 <= delay_hours <= 8.5  # within min_delay to max_delay window


def test_scheduler_active_hours_overnight_shifting(db_session, seed_data):
    """
    If calculated delay falls at 11:00 PM (23:00) Central,
    it must be shifted to the following morning between 08:00 and 09:30 Central.
    """
    scheduler = get_scheduler_service()
    tenant = seed_data["tenant"]
    location = seed_data["location"]

    # 22:00 Central is 04:00 UTC next day
    ref_time = datetime(2026, 11, 19, 21, 0, 0, tzinfo=timezone.utc)  # 15:00 CST
    # Force 8 hour delay -> 23:00 CST (outside active hours 8-21)
    force_delay = 8.0 * 3600.0

    scheduled_time = scheduler.calculate_scheduled_time(
        db=db_session,
        tenant=tenant,
        location=location,
        reference_time=ref_time,
        force_delay_seconds=force_delay,
    )

    import zoneinfo
    cst = zoneinfo.ZoneInfo("America/Chicago")
    scheduled_cst = scheduled_time.astimezone(cst)

    # Must be shifted to next day (Nov 20) in morning active window (hour >= 8)
    assert scheduled_cst.day == 20
    assert scheduled_cst.hour >= 8
    assert scheduled_cst.hour <= 10


def test_scheduler_location_daily_cap(db_session, seed_data):
    """
    When daily_reply_cap (50) is reached for a calendar date,
    subsequent replies must be scheduled for the following day.
    """
    scheduler = get_scheduler_service()
    tenant = seed_data["tenant"]
    location = seed_data["location"]
    tenant.settings = {**tenant.settings, "daily_reply_cap": 3}
    db_session.add(tenant)
    db_session.commit()

    import zoneinfo
    cst = zoneinfo.ZoneInfo("America/Chicago")
    ref_time = datetime(2026, 11, 19, 15, 0, 0, tzinfo=timezone.utc)  # 09:00 CST Nov 19

    # Pre-populate 3 scheduled replies on Nov 19
    for i in range(3):
        rev = Review(
            tenant_id=tenant.id,
            location_id=location.id,
            google_review_id=f"cap-rev-{i}",
            reviewer_name=f"User {i}",
            reviewer_display_name=f"User {i}",
            star_rating=5,
            review_created_at=ref_time,
            status=ReviewStatus.SCHEDULED,
        )
        db_session.add(rev)
        db_session.flush()
        rep = Reply(
            tenant_id=tenant.id,
            review_id=rev.id,
            reply_text=f"Reply {i}",
            status=ReplyStatus.SCHEDULED,
            scheduled_for=ref_time + timedelta(hours=i + 1),
        )
        db_session.add(rep)
    db_session.commit()

    scheduled_time = scheduler.calculate_scheduled_time(
        db=db_session,
        tenant=tenant,
        location=location,
        reference_time=ref_time,
        force_delay_seconds=3600.0,
    )
    scheduled_cst = scheduled_time.astimezone(cst)

    # Daily cap of 3 reached on Nov 19, so must be scheduled for Nov 20!
    assert scheduled_cst.day == 20
    assert scheduled_cst.hour >= 8


def test_scheduler_location_burst_limiter(db_session, seed_data):
    """
    When burst limit (5 per 10 minutes) is reached,
    subsequent replies must be shifted forward to prevent spamming.
    """
    scheduler = get_scheduler_service()
    tenant = seed_data["tenant"]
    location = seed_data["location"]
    tenant.settings = {**tenant.settings, "burst_limit": 2}
    db_session.add(tenant)
    db_session.commit()

    ref_time = datetime(2026, 11, 19, 16, 0, 0, tzinfo=timezone.utc)  # 10:00 CST
    target_slot = ref_time + timedelta(hours=2)

    # Pre-populate 2 scheduled replies in that exact 10-minute window
    for i in range(2):
        rev = Review(
            tenant_id=tenant.id,
            location_id=location.id,
            google_review_id=f"burst-rev-{i}",
            reviewer_name=f"User {i}",
            reviewer_display_name=f"User {i}",
            star_rating=5,
            review_created_at=ref_time,
            status=ReviewStatus.SCHEDULED,
        )
        db_session.add(rev)
        db_session.flush()
        rep = Reply(
            tenant_id=tenant.id,
            review_id=rev.id,
            reply_text=f"Reply {i}",
            status=ReplyStatus.SCHEDULED,
            scheduled_for=target_slot - timedelta(minutes=i * 2),
        )
        db_session.add(rep)
    db_session.commit()

    # Schedule reply targeted for that exact window
    scheduled_time = scheduler.calculate_scheduled_time(
        db=db_session,
        tenant=tenant,
        location=location,
        reference_time=ref_time,
        force_delay_seconds=7200.0,  # 2 hours
    )

    # Shifted forward past target_slot
    assert scheduled_time > target_slot


# ==============================================================================
# 3. Kill Switch System Tests
# ==============================================================================

def test_kill_switch_global_and_tenant_logic(seed_data):
    service = get_kill_switch_service()
    tenant_id = seed_data["tenant"].id
    other_tenant_id = uuid.uuid4()

    assert service.is_global_halted() is False
    assert service.is_halted(tenant_id) is False

    # Tenant-specific kill switch
    service.set_tenant_halt(tenant_id, True)
    assert service.is_tenant_halted(tenant_id) is True
    assert service.is_halted(tenant_id) is True
    assert service.is_halted(other_tenant_id) is False  # Other tenant not halted
    assert service.is_global_halted() is False

    # Reset tenant kill switch
    service.set_tenant_halt(tenant_id, False)
    assert service.is_halted(tenant_id) is False

    # Global kill switch halts all
    service.set_global_halt(True)
    assert service.is_global_halted() is True
    assert service.is_halted(tenant_id) is True
    assert service.is_halted(other_tenant_id) is True
    assert service.is_halted(None) is True


def test_admin_kill_switch_endpoints(client, seed_data):
    tenant = seed_data["tenant"]

    # 1. GET status
    resp = client.get("/admin/kill-switch")
    assert resp.status_code == 200
    assert resp.json()["global_halt"] is False

    # 2. POST toggle global kill switch ON
    resp = client.post("/admin/kill-switch", json={"global_halt": True})
    assert resp.status_code == 200
    assert resp.json()["kill_switch"]["global_halt"] is True

    # 3. POST toggle tenant kill switch
    resp = client.post("/admin/kill-switch", json={"tenant_id": str(tenant.id), "tenant_halt": True})
    assert resp.status_code == 200
    assert resp.json()["kill_switch"]["tenant_halts"][str(tenant.id)] is True

    # 4. Turn global OFF
    resp = client.post("/admin/kill-switch", json={"global_halt": False})
    assert resp.status_code == 200
    assert resp.json()["kill_switch"]["global_halt"] is False


# ==============================================================================
# 4. Google Publish Worker & Service Tests
# ==============================================================================

def test_publish_reply_success(db_session, seed_data):
    mock_client = reset_mock_google_client()
    publishing_service = get_publishing_service()
    tenant = seed_data["tenant"]
    location = seed_data["location"]

    review = Review(
        tenant_id=tenant.id,
        location_id=location.id,
        google_review_id="c1-positive-praise",
        reviewer_name="Sarah Jenkins",
        reviewer_display_name="Sarah Jenkins",
        star_rating=5,
        comment="Incredible experience! The hygienist was so gentle.",
        review_created_at=datetime.now(timezone.utc),
        status=ReviewStatus.SCHEDULED,
    )
    db_session.add(review)
    db_session.flush()

    reply = Reply(
        tenant_id=tenant.id,
        review_id=review.id,
        reply_text="Thank you so much Sarah for the kind review!",
        status=ReplyStatus.SCHEDULED,
        scheduled_for=datetime.now(timezone.utc) - timedelta(minutes=5),
    )
    db_session.add(reply)
    db_session.commit()

    # Execute publish
    result = publishing_service.publish_reply(reply.id, db=db_session)
    assert result["status"] == "published"
    assert result["reply_id"] == str(reply.id)

    db_session.refresh(reply)
    db_session.refresh(review)
    assert reply.status == ReplyStatus.PUBLISHED
    assert reply.published_at is not None
    assert review.status == ReviewStatus.PUBLISHED


def test_publish_worker_scan_executes_scheduled_replies(db_session, seed_data):
    reset_mock_google_client()
    publishing_service = get_publishing_service()
    tenant = seed_data["tenant"]
    location = seed_data["location"]

    now = datetime.now(timezone.utc)

    # Reply 1: Due in past -> should be published
    rev1 = Review(
        tenant_id=tenant.id,
        location_id=location.id,
        google_review_id="c1-positive-praise",
        reviewer_name="Sarah",
        reviewer_display_name="Sarah",
        star_rating=5,
        review_created_at=now,
        status=ReviewStatus.SCHEDULED,
    )
    db_session.add(rev1)
    db_session.flush()
    rep1 = Reply(
        tenant_id=tenant.id,
        review_id=rev1.id,
        reply_text="Thanks Sarah!",
        status=ReplyStatus.SCHEDULED,
        scheduled_for=now - timedelta(minutes=10),
    )
    db_session.add(rep1)

    # Reply 2: Due in future -> should NOT be published
    rev2 = Review(
        tenant_id=tenant.id,
        location_id=location.id,
        google_review_id="c2-detailed-enthusiastic",
        reviewer_name="David",
        reviewer_display_name="David",
        star_rating=5,
        review_created_at=now,
        status=ReviewStatus.SCHEDULED,
    )
    db_session.add(rev2)
    db_session.flush()
    rep2 = Reply(
        tenant_id=tenant.id,
        review_id=rev2.id,
        reply_text="Thanks David!",
        status=ReplyStatus.SCHEDULED,
        scheduled_for=now + timedelta(hours=2),
    )
    db_session.add(rep2)
    db_session.commit()

    scan_res = publishing_service.publish_scheduled_replies(db=db_session, cutoff_time=now)
    assert scan_res["status"] == "success"
    assert scan_res["total_due"] == 1
    assert scan_res["published_count"] == 1

    db_session.refresh(rep1)
    db_session.refresh(rep2)
    assert rep1.status == ReplyStatus.PUBLISHED
    assert rep2.status == ReplyStatus.SCHEDULED


def test_publish_aborts_when_kill_switch_active(db_session, seed_data):
    publishing_service = get_publishing_service()
    kill_switch = get_kill_switch_service()
    tenant = seed_data["tenant"]
    location = seed_data["location"]

    now = datetime.now(timezone.utc)
    rev = Review(
        tenant_id=tenant.id,
        location_id=location.id,
        google_review_id="c1-positive-praise",
        reviewer_name="Sarah",
        reviewer_display_name="Sarah",
        star_rating=5,
        review_created_at=now,
        status=ReviewStatus.SCHEDULED,
    )
    db_session.add(rev)
    db_session.flush()
    rep = Reply(
        tenant_id=tenant.id,
        review_id=rev.id,
        reply_text="Thanks Sarah!",
        status=ReplyStatus.SCHEDULED,
        scheduled_for=now - timedelta(minutes=5),
    )
    db_session.add(rep)
    db_session.commit()

    # 1. Tenant kill switch halts publish
    kill_switch.set_tenant_halt(tenant.id, True)
    res = publishing_service.publish_reply(rep.id, db=db_session)
    assert res["status"] == "halted"
    assert res["reason"] == "tenant_kill_switch"
    db_session.refresh(rep)
    assert rep.status == ReplyStatus.SCHEDULED  # unchanged!

    # 2. Global kill switch halts periodic worker scan
    kill_switch.set_tenant_halt(tenant.id, False)
    kill_switch.set_global_halt(True)
    scan_res = publishing_service.publish_scheduled_replies(db=db_session, cutoff_time=now)
    assert scan_res["status"] == "halted"
    assert scan_res["published_count"] == 0


def test_publish_idempotency_already_exists(db_session, seed_data):
    """
    If GBP updateReply indicates the reply already exists,
    treat as success and transition reply to published.
    """
    mock_client = reset_mock_google_client()
    publishing_service = get_publishing_service()
    tenant = seed_data["tenant"]
    location = seed_data["location"]

    rev = Review(
        tenant_id=tenant.id,
        location_id=location.id,
        google_review_id="c13-already-replied",  # mock client has existing reply for C13
        reviewer_name="Linda",
        reviewer_display_name="Linda",
        star_rating=5,
        review_created_at=datetime.now(timezone.utc),
        status=ReviewStatus.SCHEDULED,
    )
    db_session.add(rev)
    db_session.flush()
    rep = Reply(
        tenant_id=tenant.id,
        review_id=rev.id,
        reply_text="Thank you so much Linda!",
        status=ReplyStatus.SCHEDULED,
        scheduled_for=datetime.now(timezone.utc),
    )
    db_session.add(rep)
    db_session.commit()

    res = publishing_service.publish_reply(rep.id, db=db_session)
    assert res["status"] == "published"
    db_session.refresh(rep)
    assert rep.status == ReplyStatus.PUBLISHED


def test_delete_reply_removes_from_google(db_session, seed_data):
    reset_mock_google_client()
    publishing_service = get_publishing_service()
    tenant = seed_data["tenant"]
    location = seed_data["location"]

    rev = Review(
        tenant_id=tenant.id,
        location_id=location.id,
        google_review_id="c1-positive-praise",
        reviewer_name="Sarah",
        reviewer_display_name="Sarah",
        star_rating=5,
        review_created_at=datetime.now(timezone.utc),
        status=ReviewStatus.PUBLISHED,
    )
    db_session.add(rev)
    db_session.flush()
    rep = Reply(
        tenant_id=tenant.id,
        review_id=rev.id,
        reply_text="Existing owner reply",
        status=ReplyStatus.PUBLISHED,
        published_at=datetime.now(timezone.utc),
    )
    db_session.add(rep)
    db_session.commit()

    # Pre-seed reply in mock client
    mock_client = get_google_client()
    mock_client.update_reply(
        access_token="tok",
        account_id=seed_data["connection"].google_account_id,
        location_id="loc-downtown",
        review_id=rev.google_review_id,
        reply_text="Existing owner reply",
    )

    del_res = publishing_service.delete_reply(rep.id, db=db_session)
    assert del_res["status"] == "deleted"
    assert del_res["deleted_on_google"] is True

    db_session.refresh(rep)
    db_session.refresh(rev)
    assert rep.status == ReplyStatus.DRAFT
    assert rev.status == ReviewStatus.HELD


# ==============================================================================
# 5. Hold Queue & Manual Reply Management Endpoints Tests
# ==============================================================================

def test_list_reviews_with_filters(client, db_session, seed_data):
    tenant = seed_data["tenant"]
    location = seed_data["location"]

    # Seed 3 reviews with different status, rating, language, and risk_flag
    r1 = Review(
        tenant_id=tenant.id,
        location_id=location.id,
        google_review_id="rev-filter-1",
        reviewer_name="Alice",
        reviewer_display_name="Alice",
        star_rating=5,
        review_created_at=datetime.now(timezone.utc),
        status=ReviewStatus.HELD,
    )
    db_session.add(r1)
    db_session.flush()
    c1 = Classification(
        tenant_id=tenant.id,
        review_id=r1.id,
        sentiment=Sentiment.POSITIVE,
        urgency=Urgency.LOW,
        language="en",
        risk_flag="none",
    )
    db_session.add(c1)

    r2 = Review(
        tenant_id=tenant.id,
        location_id=location.id,
        google_review_id="rev-filter-2",
        reviewer_name="Bob",
        reviewer_display_name="Bob",
        star_rating=1,
        review_created_at=datetime.now(timezone.utc),
        status=ReviewStatus.HELD,
    )
    db_session.add(r2)
    db_session.flush()
    c2 = Classification(
        tenant_id=tenant.id,
        review_id=r2.id,
        sentiment=Sentiment.NEGATIVE,
        urgency=Urgency.CRITICAL,
        language="hi",
        risk_flag="legal_threat",
    )
    db_session.add(c2)
    db_session.commit()

    # Filter by status=held
    res = client.get("/reviews?status=held")
    assert res.status_code == 200
    assert len(res.json()) >= 2

    # Filter by rating=1
    res = client.get("/reviews?rating=1")
    assert res.status_code == 200
    assert len(res.json()) == 1
    assert res.json()[0]["reviewer_display_name"] == "Bob"

    # Filter by language=hi
    res = client.get("/reviews?language=hi")
    assert res.status_code == 200
    assert len(res.json()) == 1
    assert res.json()[0]["google_review_id"] == "rev-filter-2"

    # Filter by risk_flag=legal_threat
    res = client.get("/reviews?risk_flag=legal_threat")
    assert res.status_code == 200
    assert len(res.json()) == 1
    assert res.json()[0]["classification"]["risk_flag"] == "legal_threat"


def test_get_review_detail(client, db_session, seed_data):
    tenant = seed_data["tenant"]
    location = seed_data["location"]

    rev = Review(
        tenant_id=tenant.id,
        location_id=location.id,
        google_review_id="rev-detail-1",
        reviewer_name="Charlie",
        reviewer_display_name="Charlie",
        star_rating=4,
        comment="Great place!",
        review_created_at=datetime.now(timezone.utc),
        status=ReviewStatus.SCHEDULED,
    )
    db_session.add(rev)
    db_session.flush()

    cls = Classification(
        tenant_id=tenant.id,
        review_id=rev.id,
        sentiment=Sentiment.POSITIVE,
        urgency=Urgency.LOW,
        language="en",
        risk_flag="none",
        topics=["staff", "quality"],
    )
    db_session.add(cls)

    rep = Reply(
        tenant_id=tenant.id,
        review_id=rev.id,
        reply_text="Thanks Charlie!",
        status=ReplyStatus.SCHEDULED,
        critic_score=9.5,
        critic_feedback={"human_likeness": 10},
    )
    db_session.add(rep)
    db_session.commit()

    resp = client.get(f"/reviews/{rev.id}")
    assert resp.status_code == 200
    data = resp.json()

    assert data["id"] == str(rev.id)
    assert data["star_rating"] == 4
    assert data["classification"]["language"] == "en"
    assert data["classification"]["topics"] == ["staff", "quality"]
    assert data["latest_reply"]["critic_score"] == 9.5
    assert data["latest_reply"]["critic_feedback"]["human_likeness"] == 10


def test_approve_held_reply(client, db_session, seed_data):
    tenant = seed_data["tenant"]
    location = seed_data["location"]

    rev = Review(
        tenant_id=tenant.id,
        location_id=location.id,
        google_review_id="rev-held-1",
        reviewer_name="Danielle",
        reviewer_display_name="Danielle",
        star_rating=5,
        review_created_at=datetime.now(timezone.utc),
        status=ReviewStatus.HELD,
    )
    db_session.add(rev)
    db_session.flush()

    rep = Reply(
        tenant_id=tenant.id,
        review_id=rev.id,
        reply_text="Thank you Danielle!",
        status=ReplyStatus.HELD,
    )
    db_session.add(rep)
    db_session.commit()

    # Approve -> schedules publication with human timing
    resp = client.post(f"/replies/{rep.id}/approve")
    assert resp.status_code == 200
    data = resp.json()

    assert data["status"] == "success"
    assert data["action"] == "scheduled"
    assert data["reply"]["status"] == "scheduled"
    assert data["reply"]["scheduled_for"] is not None

    db_session.refresh(rev)
    assert rev.status == ReviewStatus.SCHEDULED


def test_edit_reply_creates_edit_pair(client, db_session, seed_data):
    tenant = seed_data["tenant"]
    location = seed_data["location"]
    user = seed_data["user"]

    rev = Review(
        tenant_id=tenant.id,
        location_id=location.id,
        google_review_id="rev-edit-1",
        reviewer_name="Emma",
        reviewer_display_name="Emma",
        star_rating=5,
        review_created_at=datetime.now(timezone.utc),
        status=ReviewStatus.HELD,
    )
    db_session.add(rev)
    db_session.flush()

    rep = Reply(
        tenant_id=tenant.id,
        review_id=rev.id,
        version=1,
        reply_text="Original bot draft for Emma.",
        status=ReplyStatus.HELD,
    )
    db_session.add(rep)
    db_session.commit()

    payload = {
        "reply_text": "Personalized human edited response for Emma!",
        "reason": "Enhanced emotional warmth",
        "editor_user_id": str(user.id),
        "immediate": False,
    }
    resp = client.post(f"/replies/{rep.id}/edit", json=payload)
    assert resp.status_code == 200
    data = resp.json()

    assert data["status"] == "success"
    assert data["action"] == "edited_and_scheduled"
    assert data["reply"]["version"] == 2
    assert data["reply"]["reply_text"] == payload["reply_text"]
    assert data["edit_distance"] > 0

    # Verify EditPair saved in DB for continuous learning
    edit_pair = db_session.query(EditPair).filter(EditPair.reply_id == rep.id).first()
    assert edit_pair is not None
    assert edit_pair.original_reply_text == "Original bot draft for Emma."
    assert edit_pair.edited_reply_text == payload["reply_text"]
    assert edit_pair.reason == "Enhanced emotional warmth"
    assert edit_pair.editor_user_id == user.id


def test_skip_reply(client, db_session, seed_data):
    tenant = seed_data["tenant"]
    location = seed_data["location"]

    rev = Review(
        tenant_id=tenant.id,
        location_id=location.id,
        google_review_id="rev-skip-1",
        reviewer_name="Frank",
        reviewer_display_name="Frank",
        star_rating=3,
        review_created_at=datetime.now(timezone.utc),
        status=ReviewStatus.HELD,
    )
    db_session.add(rev)
    db_session.flush()

    rep = Reply(
        tenant_id=tenant.id,
        review_id=rev.id,
        reply_text="Draft to skip",
        status=ReplyStatus.HELD,
    )
    db_session.add(rep)
    db_session.commit()

    resp = client.post(f"/replies/{rep.id}/skip", json={"reason": "Spam competitor review"})
    assert resp.status_code == 200
    data = resp.json()

    assert data["status"] == "success"
    assert data["action"] == "skipped"
    assert data["reply"]["status"] == "skipped"
    assert data["review_status"] == "skipped"


def test_force_publish_and_delete_endpoints(client, db_session, seed_data):
    reset_mock_google_client()
    tenant = seed_data["tenant"]
    location = seed_data["location"]

    rev = Review(
        tenant_id=tenant.id,
        location_id=location.id,
        google_review_id="c1-positive-praise",
        reviewer_name="Sarah",
        reviewer_display_name="Sarah",
        star_rating=5,
        review_created_at=datetime.now(timezone.utc),
        status=ReviewStatus.HELD,
    )
    db_session.add(rev)
    db_session.flush()

    rep = Reply(
        tenant_id=tenant.id,
        review_id=rev.id,
        reply_text="Immediate manual publication text",
        status=ReplyStatus.HELD,
    )
    db_session.add(rep)
    db_session.commit()

    # 1. Force publish
    pub_resp = client.post(f"/replies/{rep.id}/publish")
    assert pub_resp.status_code == 200
    assert pub_resp.json()["result"]["status"] == "published"
    assert pub_resp.json()["reply"]["status"] == "published"

    # 2. Delete reply
    del_resp = client.delete(f"/replies/{rep.id}")
    assert del_resp.status_code == 200
    assert del_resp.json()["result"]["status"] == "deleted"
    assert del_resp.json()["reply"]["status"] == "draft"


# ==============================================================================
# 6. Notification Dispatcher Tests
# ==============================================================================

def test_notification_dispatcher_records_events(seed_data):
    dispatcher = get_notification_dispatcher()
    recorder = dispatcher.recorder
    recorder.clear()
    tenant = seed_data["tenant"]

    # 1. Review held notification
    rev = Review(id=uuid.uuid4(), tenant_id=tenant.id, star_rating=1, reviewer_display_name="Angry User")
    dispatcher.notify_review_held(review=rev, reason="Legal threat detected")
    assert recorder.count("review_routed_to_hold") == 1
    assert recorder.get_notifications("review_routed_to_hold")[0]["payload"]["reason"] == "Legal threat detected"

    # 2. Critical review notification
    dispatcher.notify_critical_review(review=rev)
    assert recorder.count("critical_review_received") == 1
    assert recorder.get_notifications("critical_review_received")[0]["payload"]["star_rating"] == 1

    # 3. Token expired notification
    dispatcher.notify_token_expired(tenant_id=tenant.id, reason="Refresh token revoked")
    assert recorder.count("auth_failure") == 1

    # 4. Quota exceeded notification
    dispatcher.notify_quota_error(location_id=uuid.uuid4(), error_message="HTTP 429 quota exceeded", retry_after=30)
    assert recorder.count("quota_error") == 1

    # 5. Publish failure notification
    dispatcher.notify_publish_failure(reply_id=uuid.uuid4(), error_message="Google 500 internal error")
    assert recorder.count("publish_failure") == 1


# ==============================================================================
# 7. End-to-End Pipeline Orchestration Tests
# ==============================================================================

def test_pipeline_clean_review_auto_scheduled(db_session, seed_data):
    """
    Ingest clean 5-star review under auto_all policy:
    - Classifies with risk_flag='none'
    - Runs human-likeness generator
    - Schedules publication with timing
    - Sets review status to 'scheduled' and reply status to 'scheduled'
    """
    orchestrator = get_pipeline_orchestrator()
    tenant = seed_data["tenant"]
    location = seed_data["location"]

    rev = Review(
        tenant_id=tenant.id,
        location_id=location.id,
        google_review_id="rev-clean-pipeline-1",
        reviewer_name="Grace Hopper",
        reviewer_display_name="Grace Hopper",
        star_rating=5,
        comment="Phenomenal service and friendly team!",
        review_created_at=datetime.now(timezone.utc),
        status=ReviewStatus.NEW,
    )
    db_session.add(rev)
    db_session.commit()

    result = orchestrator.orchestrate_review(review=rev, db=db_session)
    assert result["status"] == "scheduled"
    assert "reply_id" in result
    assert "scheduled_for" in result

    db_session.refresh(rev)
    assert rev.status == ReviewStatus.SCHEDULED

    reply = db_session.query(Reply).filter(Reply.id == uuid.UUID(result["reply_id"])).first()
    assert reply is not None
    assert reply.status == ReplyStatus.SCHEDULED
    assert len(reply.reply_text) > 10


def test_pipeline_risk_flag_routed_to_hold_and_notified(db_session, seed_data):
    """
    Review containing risk flag:
    - Routed to Hold Queue immediately
    - Notification dispatched
    - No automatic reply published or scheduled
    """
    orchestrator = get_pipeline_orchestrator()
    notifications = get_notification_dispatcher()
    notifications.recorder.clear()

    tenant = seed_data["tenant"]
    location = seed_data["location"]

    rev = Review(
        tenant_id=tenant.id,
        location_id=location.id,
        google_review_id="rev-risk-pipeline-1",
        reviewer_name="Threat User",
        reviewer_display_name="Threat User",
        star_rating=1,
        comment="My lawyer will be contacting you immediately. We are taking legal action against this clinic!",
        review_created_at=datetime.now(timezone.utc),
        status=ReviewStatus.NEW,
    )
    db_session.add(rev)
    db_session.flush()

    # Pre-classify with legal_threat risk flag
    cls = Classification(
        tenant_id=tenant.id,
        review_id=rev.id,
        sentiment=Sentiment.NEGATIVE,
        urgency=Urgency.CRITICAL,
        language="en",
        risk_flag="legal_threat",
        requires_human_review=True,
    )
    db_session.add(cls)
    db_session.commit()

    result = orchestrator.orchestrate_review(review=rev, db=db_session)
    assert result["status"] == "held"
    assert result["risk_flag"] == "legal_threat"

    db_session.refresh(rev)
    assert rev.status == ReviewStatus.HELD

    # Assert notifications were dispatched
    assert notifications.recorder.count("critical_review_received") == 1
    assert notifications.recorder.count("review_routed_to_hold") == 1


def test_pipeline_approve_all_policy_routes_to_hold(db_session, seed_data):
    """
    When tenant policy is set to 'approve_all',
    even clean 5-star reviews must be routed to Hold Queue for manual review.
    """
    orchestrator = get_pipeline_orchestrator()
    notifications = get_notification_dispatcher()
    notifications.recorder.clear()

    tenant = seed_data["tenant"]
    location = seed_data["location"]

    tenant.settings = {**tenant.settings, "mode": "approve_all"}
    db_session.add(tenant)
    db_session.commit()

    rev = Review(
        tenant_id=tenant.id,
        location_id=location.id,
        google_review_id="rev-clean-approve-all",
        reviewer_name="Helen",
        reviewer_display_name="Helen",
        star_rating=5,
        comment="Loved the dentist, painless filling!",
        review_created_at=datetime.now(timezone.utc),
        status=ReviewStatus.NEW,
    )
    db_session.add(rev)
    db_session.commit()

    result = orchestrator.orchestrate_review(review=rev, db=db_session)
    assert result["status"] == "held"
    assert "approve_all" in result["reason"]

    db_session.refresh(rev)
    assert rev.status == ReviewStatus.HELD
    assert notifications.recorder.count("review_routed_to_hold") == 1


def test_pipeline_auto_positive_only_policy(db_session, seed_data):
    """
    Under 'auto_positive_only' mode:
    - 4-5 stars: auto-generated and scheduled.
    - 1-3 stars: routed to hold queue and notified.
    """
    orchestrator = get_pipeline_orchestrator()
    notifications = get_notification_dispatcher()
    notifications.recorder.clear()

    tenant = seed_data["tenant"]
    location = seed_data["location"]

    tenant.settings = {**tenant.settings, "mode": "auto_positive_only"}
    db_session.add(tenant)
    db_session.commit()

    # 3-star neutral review -> held
    rev_neutral = Review(
        tenant_id=tenant.id,
        location_id=location.id,
        google_review_id="rev-neutral-3star",
        reviewer_name="Ian",
        reviewer_display_name="Ian",
        star_rating=3,
        comment="Average experience, waited 40 minutes in waiting room.",
        review_created_at=datetime.now(timezone.utc),
        status=ReviewStatus.NEW,
    )
    db_session.add(rev_neutral)
    db_session.commit()

    res_neutral = orchestrator.orchestrate_review(review=rev_neutral, db=db_session)
    assert res_neutral["status"] == "held"
    db_session.refresh(rev_neutral)
    assert rev_neutral.status == ReviewStatus.HELD

    # 5-star review -> scheduled
    rev_positive = Review(
        tenant_id=tenant.id,
        location_id=location.id,
        google_review_id="rev-pos-5star",
        reviewer_name="Julia",
        reviewer_display_name="Julia",
        star_rating=5,
        comment="Best dentist in Austin, highly recommended!",
        review_created_at=datetime.now(timezone.utc),
        status=ReviewStatus.NEW,
    )
    db_session.add(rev_positive)
    db_session.commit()

    res_pos = orchestrator.orchestrate_review(review=rev_positive, db=db_session)
    assert res_pos["status"] == "scheduled"
    db_session.refresh(rev_positive)
    assert rev_positive.status == ReviewStatus.SCHEDULED
