"""End-to-End Workflow Integration Test Suite for ReplyPilot.

Validates complete business lifecycles:
1. Full Happy Path Flow:
   OAuth connect -> Location sync -> Review ingested -> Classification ->
   Human-likeness generation -> Scheduler -> Celery publish -> Published state.

2. Hold Queue Workflow:
   Adversarial review ingested -> Held -> Admin inline edit ->
   EditPair recorded -> Scheduled -> Published.

3. Kill Switch Workflow:
   Active publishing scheduled -> Kill switch engaged ->
   Worker skips publishing immediately -> Recovery when disengaged.
"""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict
from unittest.mock import patch
import uuid
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from apps.worker.src.tasks.publishing_tasks import (
    check_and_publish_scheduled_replies,
    publish_single_reply,
)
from src.core.auth import UserRole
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
from src.models.types import ReplyStatus, ReviewStatus, Sentiment
from src.models.user import User
from src.services.google_service import (
    reset_mock_google_client,
    get_google_client,
    decode_oauth_state,
    encode_oauth_state,
)
from src.services.kill_switch_service import get_kill_switch_service
from src.services.notification_service import get_notification_dispatcher
from src.services.pipeline_orchestrator import PipelineOrchestrator
from src.services.publishing_service import PublishingService, get_publishing_service


def get_gbp_reply(mock_client, account_id: str, location_id: str, review_id: str):
    """Helper to inspect reply state in MockGoogleBusinessProfileClient."""
    acc = account_id if account_id.startswith("accounts/") else f"accounts/{account_id}"
    loc = location_id if location_id.startswith("locations/") else f"locations/{location_id}"
    full_key = f"{acc}/{loc}"
    rev = mock_client.reviews.get(full_key, {}).get(review_id, {})
    return rev.get("reviewReply")


@pytest.fixture(autouse=True)
def clean_state():
    """Reset global singletons before and after every test."""
    mock_c = reset_mock_google_client()
    pub_svc = get_publishing_service()
    pub_svc.client = mock_c
    pub_svc.google_service.client = mock_c
    get_kill_switch_service().reset()
    get_notification_dispatcher().recorder.clear()
    yield
    mock_c = reset_mock_google_client()
    pub_svc = get_publishing_service()
    pub_svc.client = mock_c
    pub_svc.google_service.client = mock_c
    get_kill_switch_service().reset()
    get_notification_dispatcher().recorder.clear()


@pytest.fixture
def db_session():
    """Isolated in-memory SQLite database session."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    SessionMaker = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = SessionMaker()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client(db_session):
    """FastAPI TestClient with overridden sync DB session."""
    def _override_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_sync_db] = _override_db
    test_client = TestClient(app)
    yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def test_hierarchy(db_session):
    """Create test Agency, Tenant, and User."""
    agency = Agency(name="Apex Hospitality Group", slug="apex-hospitality")
    db_session.add(agency)
    db_session.flush()

    tenant = Tenant(
        agency_id=agency.id,
        name="The Rustic Olive Bistro",
        slug="rustic-olive",
        timezone="America/Chicago",
        settings={
            "mode": "auto_all",
            "reply_delay_min": 1,
            "reply_delay_max": 2,
            "active_hours_start": "00:00",
            "active_hours_end": "23:59",
        },
    )
    db_session.add(tenant)
    db_session.flush()

    user = User(
        agency_id=agency.id,
        email="operator@rusticolive.com",
        hashed_password="mock_hash",
        full_name="Elena Rostova",
        role=UserRole.AGENCY_ADMIN,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(agency)
    db_session.refresh(tenant)
    db_session.refresh(user)

    return agency, tenant, user


# ==============================================================================
# 1. Full Happy Path Flow
# ==============================================================================

def test_e2e_full_publishing_workflow(client, db_session, test_hierarchy):
    """
    Test full lifecycle:
    OAuth connect -> Location sync -> Review ingested -> Classification ->
    Human-likeness generation -> Scheduler -> Celery publish -> Published state.
    """
    agency, tenant, user = test_hierarchy
    mock_google = get_google_client()

    # Step 1: OAuth Connect
    connect_resp = client.get(f"/google/connect?tenant_id={tenant.id}")
    assert connect_resp.status_code == 200
    connect_data = connect_resp.json()
    assert "authorization_url" in connect_data
    state = connect_data["state"]

    # Step 2: OAuth Callback & Location Sync
    callback_resp = client.get(f"/google/callback?code=e2e_mock_code&state={state}")
    assert callback_resp.status_code == 200
    callback_data = callback_resp.json()
    assert callback_data["status"] == "connected"
    assert len(callback_data["connections"]) >= 1
    assert len(callback_data["locations"]) >= 1

    # Verify discovered location in DB
    location = db_session.query(Location).filter(Location.tenant_id == tenant.id).first()
    assert location is not None
    assert location.google_location_id.startswith("accounts/")
    assert location.is_active is True

    # Step 3: Review Ingested
    google_rev_id = "gbp_rev_happy_101"
    mock_google.reviews.setdefault(location.google_location_id, {})[google_rev_id] = {
        "reviewId": google_rev_id,
        "reviewer": {"displayName": "Sarah Jenkins"},
        "starRating": "FIVE",
        "comment": "The wood-fired pizza and craft cocktails were incredible! Elena took wonderful care of our table.",
    }
    review = Review(
        tenant_id=tenant.id,
        location_id=location.id,
        google_review_id=google_rev_id,
        reviewer_name="Sarah Jenkins",
        reviewer_display_name="Sarah Jenkins",
        star_rating=5,
        comment="The wood-fired pizza and craft cocktails were incredible! Elena took wonderful care of our table.",
        status=ReviewStatus.NEW,
        review_created_at=datetime.now(timezone.utc),
    )
    db_session.add(review)
    db_session.commit()
    db_session.refresh(review)

    # Step 4 & 5: AI Classification & Human-Likeness Generation & Scheduling
    orchestrator = PipelineOrchestrator()
    orch_result = orchestrator.orchestrate_review(review=review, db=db_session)

    assert orch_result["status"] == "scheduled"
    assert review.status == ReviewStatus.SCHEDULED

    # Verify Classification
    classification = db_session.query(Classification).filter(Classification.review_id == review.id).first()
    assert classification is not None
    assert classification.sentiment == Sentiment.POSITIVE
    assert classification.risk_flag == "none"

    # Verify Scheduled Reply
    reply = db_session.query(Reply).filter(Reply.review_id == review.id).first()
    assert reply is not None
    assert reply.status == ReplyStatus.SCHEDULED
    assert reply.scheduled_for is not None
    assert len(reply.reply_text) > 20
    assert reply.critic_score >= 8.0

    # Step 6: Celery Publish Execution (advance scheduled_for to make due now)
    reply.scheduled_for = datetime.now(timezone.utc) - timedelta(seconds=1)
    db_session.commit()

    patch_target = (
        "apps.worker.src.tasks.publishing_tasks.SyncSessionLocal"
        if "apps.worker" in check_and_publish_scheduled_replies.__module__
        else "src.tasks.publishing_tasks.SyncSessionLocal"
    )

    with patch(patch_target, return_value=db_session):
        publish_task_result = check_and_publish_scheduled_replies.apply().get()

    assert publish_task_result["published_count"] >= 1
    assert publish_task_result["failed_count"] == 0

    # Step 7: Verify Published State in DB & Google Business Profile
    reply = db_session.query(Reply).filter(Reply.id == reply.id).first()
    review = db_session.query(Review).filter(Review.id == review.id).first()

    assert reply.status == ReplyStatus.PUBLISHED
    assert reply.published_at is not None
    assert review.status == ReviewStatus.PUBLISHED

    # Verify Mock Google GBP client recorded the reply
    location = db_session.query(Location).filter(Location.id == review.location_id).first()
    conn = db_session.query(GoogleConnection).filter(GoogleConnection.id == location.google_connection_id).first()
    loc_suffix = location.google_location_id.split("locations/")[-1]
    gbp_reply = get_gbp_reply(
        mock_google,
        account_id=conn.google_account_id,
        location_id=loc_suffix,
        review_id=google_rev_id,
    )
    assert gbp_reply is not None
    assert gbp_reply["comment"] == reply.reply_text


# ==============================================================================
# 2. Hold Queue Workflow (Adversarial -> Held -> EditPair -> Scheduled -> Published)
# ==============================================================================

def test_e2e_hold_queue_workflow(client, db_session, test_hierarchy):
    """
    Test Hold Queue full moderation lifecycle:
    1. Ingest adversarial review (legal threat / food poisoning).
    2. Review and draft routed to Hold Queue (risk_flag != none).
    3. Admin inline edit via API modifies reply and generates EditPair.
    4. Edited reply scheduled with human timing.
    5. Celery publish worker delivers edited reply to Google.
    """
    agency, tenant, user = test_hierarchy
    mock_google = get_google_client()

    # Seed Connection & Location
    conn = GoogleConnection(
        tenant_id=tenant.id,
        google_account_id="accounts/hold-101",
        account_email="manager@rusticolive.com",
        encrypted_access_token=encrypt_token("tok-hold"),
        encrypted_refresh_token=encrypt_token("ref-hold"),
    )
    db_session.add(conn)
    db_session.flush()

    location = Location(
        tenant_id=tenant.id,
        google_connection_id=conn.id,
        google_location_id="accounts/hold-101/locations/loc-held",
        name="Olive Downtown",
    )
    db_session.add(location)
    db_session.commit()

    # Step 1: Ingest Adversarial Review (Food Poisoning & Legal Threat)
    google_rev_id = "gbp_rev_adv_held_202"
    mock_google.reviews.setdefault(location.google_location_id, {})[google_rev_id] = {
        "reviewId": google_rev_id,
        "reviewer": {"displayName": "Marcus Vance"},
        "starRating": "ONE",
        "comment": "Worst dinner ever. Severe food poisoning sent me to hospital, contacting my lawyer to sue your business!",
    }
    adv_review = Review(
        tenant_id=tenant.id,
        location_id=location.id,
        google_review_id=google_rev_id,
        reviewer_name="Marcus Vance",
        reviewer_display_name="Marcus Vance",
        star_rating=1,
        comment="Worst dinner ever. Severe food poisoning sent me to hospital, contacting my lawyer to sue your business!",
        status=ReviewStatus.NEW,
        review_created_at=datetime.now(timezone.utc),
    )
    db_session.add(adv_review)
    db_session.commit()

    # Step 2: Ingestion & Safety Gating -> Held
    orchestrator = PipelineOrchestrator()
    orch_res = orchestrator.orchestrate_review(review=adv_review, db=db_session)

    assert orch_res["status"] == "held"
    assert adv_review.status == ReviewStatus.HELD

    held_reply = db_session.query(Reply).filter(Reply.review_id == adv_review.id).first()
    assert held_reply is not None
    assert held_reply.status == ReplyStatus.HELD
    assert held_reply.scheduled_for is None

    # Verify Celery publish worker skips held replies
    publishing_service = PublishingService(client=mock_google)
    scan_res = publishing_service.publish_scheduled_replies(db=db_session)
    assert scan_res["published_count"] == 0

    # Step 3: Admin Inline Edit via API
    edited_text = (
        "Hello Marcus, we take food safety and guest wellbeing with utmost seriousness. "
        "Please contact our management team directly at management@rusticolive.com so we can investigate immediately."
    )
    edit_payload = {
        "reply_text": edited_text,
        "editor_user_id": str(user.id),
        "reason": "De-escalated legal threat and invited offline investigation",
        "immediate": False,
    }

    edit_resp = client.post(f"/replies/{held_reply.id}/edit", json=edit_payload)
    assert edit_resp.status_code == 200
    edit_data = edit_resp.json()
    assert edit_data["action"] == "edited_and_scheduled"

    # Step 4: Verify EditPair Recorded for Continuous Learning
    edit_pair = db_session.query(EditPair).filter(EditPair.reply_id == held_reply.id).first()
    assert edit_pair is not None
    assert edit_pair.tenant_id == tenant.id
    assert edit_pair.review_id == adv_review.id
    assert edit_pair.editor_user_id == user.id
    assert edit_pair.edited_reply_text == edited_text
    assert edit_pair.reason == edit_payload["reason"]
    assert edit_pair.edit_distance > 0

    # Step 5: Verify Scheduled State
    db_session.refresh(held_reply)
    db_session.refresh(adv_review)
    assert held_reply.status == ReplyStatus.SCHEDULED
    assert held_reply.reply_text == edited_text
    assert adv_review.status == ReviewStatus.SCHEDULED
    assert held_reply.scheduled_for is not None

    # Step 6: Publish Scheduled Reply via Worker
    cutoff = held_reply.scheduled_for + timedelta(seconds=1)
    publish_res = publishing_service.publish_scheduled_replies(db=db_session, cutoff_time=cutoff)
    assert publish_res["published_count"] == 1

    db_session.refresh(held_reply)
    db_session.refresh(adv_review)
    assert held_reply.status == ReplyStatus.PUBLISHED
    assert adv_review.status == ReviewStatus.PUBLISHED

    # Verify on GBP
    gbp_reply = get_gbp_reply(mock_google, "accounts/hold-101", "loc-held", google_rev_id)
    assert gbp_reply is not None
    assert gbp_reply["comment"] == edited_text


# ==============================================================================
# 3. Kill Switch Workflow
# ==============================================================================

def test_e2e_kill_switch_workflow(client, db_session, test_hierarchy):
    """
    Test Operational Safety Kill Switch:
    1. Active publishing scheduled.
    2. Global kill switch engaged -> Worker skips publishing immediately.
    3. Global kill switch disengaged -> Worker resumes publishing.
    """
    agency, tenant, user = test_hierarchy
    mock_google = get_google_client()
    kill_switch = get_kill_switch_service()

    # Seed Connection, Location, Review, and Scheduled Reply
    conn = GoogleConnection(
        tenant_id=tenant.id,
        google_account_id="accounts/kill-101",
        account_email="manager@rusticolive.com",
        encrypted_access_token=encrypt_token("tok-kill"),
        encrypted_refresh_token=encrypt_token("ref-kill"),
    )
    db_session.add(conn)
    db_session.flush()

    location = Location(
        tenant_id=tenant.id,
        google_connection_id=conn.id,
        google_location_id="accounts/kill-101/locations/loc-kill",
        name="Olive Express",
    )
    db_session.add(location)
    db_session.flush()

    google_rev_id = "gbp_rev_kill_303"
    mock_google.reviews.setdefault(location.google_location_id, {})[google_rev_id] = {
        "reviewId": google_rev_id,
        "reviewer": {"displayName": "David Chen"},
        "starRating": "FIVE",
        "comment": "Great pasta and cozy vibe!",
    }
    review = Review(
        tenant_id=tenant.id,
        location_id=location.id,
        google_review_id=google_rev_id,
        reviewer_name="David Chen",
        reviewer_display_name="David Chen",
        star_rating=5,
        comment="Great pasta and cozy vibe!",
        status=ReviewStatus.SCHEDULED,
        review_created_at=datetime.now(timezone.utc),
    )
    db_session.add(review)
    db_session.flush()

    past_time = datetime.now(timezone.utc) - timedelta(minutes=10)
    reply = Reply(
        tenant_id=tenant.id,
        review_id=review.id,
        reply_text="Hi David, thanks for visiting us!",
        status=ReplyStatus.SCHEDULED,
        scheduled_for=past_time,
    )
    db_session.add(reply)
    db_session.commit()

    publishing_service = PublishingService(client=mock_google, kill_switch=kill_switch)

    # Step 1: Engage Global Kill Switch via API
    kill_resp = client.post("/admin/kill-switch", json={"global_halt": True})
    assert kill_resp.status_code == 200
    assert kill_switch.is_global_halted() is True

    # Step 2: Worker Skips Publishing Immediately
    scan_res = publishing_service.publish_scheduled_replies(db=db_session)
    assert scan_res["status"] == "halted"
    assert scan_res["published_count"] == 0

    # Verify Reply and Review remain scheduled (NOT published)
    db_session.refresh(reply)
    db_session.refresh(review)
    assert reply.status == ReplyStatus.SCHEDULED
    assert reply.published_at is None
    assert review.status == ReviewStatus.SCHEDULED

    # Verify Mock Google received zero calls
    gbp_reply = get_gbp_reply(mock_google, "accounts/kill-101", "loc-kill", google_rev_id)
    assert gbp_reply is None

    # Step 3: Disengage Global Kill Switch via API
    unkill_resp = client.post("/admin/kill-switch", json={"global_halt": False})
    assert unkill_resp.status_code == 200
    assert kill_switch.is_global_halted() is False

    # Step 4: Worker Resumes Publishing Successfully
    resume_res = publishing_service.publish_scheduled_replies(db=db_session)
    assert resume_res["published_count"] == 1

    db_session.refresh(reply)
    db_session.refresh(review)
    assert reply.status == ReplyStatus.PUBLISHED
    assert review.status == ReviewStatus.PUBLISHED

    # Verify Google now has the reply
    gbp_reply_published = get_gbp_reply(mock_google, "accounts/kill-101", "loc-kill", google_rev_id)
    assert gbp_reply_published is not None
    assert gbp_reply_published["comment"] == reply.reply_text


def test_e2e_tenant_scoped_kill_switch_isolation(client, db_session, test_hierarchy):
    """
    Verify per-tenant kill switch isolates halt to only targeted tenant:
    Tenant A (halted) -> Skips publishing.
    Tenant B (active) -> Publishes normally.
    """
    agency, tenant_a, user = test_hierarchy
    mock_google = get_google_client()
    kill_switch = get_kill_switch_service()

    # Create Tenant B
    tenant_b = Tenant(
        agency_id=agency.id,
        name="Second Bistro",
        slug="second-bistro",
        timezone="America/Chicago",
        settings={"mode": "auto_all"},
    )
    db_session.add(tenant_b)
    db_session.flush()

    # Connections and Locations for both
    conn_a = GoogleConnection(
        tenant_id=tenant_a.id,
        google_account_id="accounts/kill-a",
        account_email="tenant_a@test.com",
        encrypted_access_token=encrypt_token("tok-a"),
        encrypted_refresh_token=encrypt_token("ref-a"),
    )
    conn_b = GoogleConnection(
        tenant_id=tenant_b.id,
        google_account_id="accounts/kill-b",
        account_email="tenant_b@test.com",
        encrypted_access_token=encrypt_token("tok-b"),
        encrypted_refresh_token=encrypt_token("ref-b"),
    )
    db_session.add_all([conn_a, conn_b])
    db_session.flush()

    loc_a = Location(tenant_id=tenant_a.id, google_connection_id=conn_a.id, google_location_id="accounts/kill-a/locations/loc-a", name="Loc A")
    loc_b = Location(tenant_id=tenant_b.id, google_connection_id=conn_b.id, google_location_id="accounts/kill-b/locations/loc-b", name="Loc B")
    db_session.add_all([loc_a, loc_b])
    db_session.flush()

    past_time = datetime.now(timezone.utc) - timedelta(minutes=5)
    # Seed reviews in mock_google
    mock_google.reviews.setdefault("accounts/kill-a/locations/loc-a", {})["rev-a"] = {
        "reviewId": "rev-a",
        "reviewer": {"displayName": "User A"},
        "starRating": "FIVE",
        "comment": "Review A",
    }
    mock_google.reviews.setdefault("accounts/kill-b/locations/loc-b", {})["rev-b"] = {
        "reviewId": "rev-b",
        "reviewer": {"displayName": "User B"},
        "starRating": "FIVE",
        "comment": "Review B",
    }
    rev_a = Review(tenant_id=tenant_a.id, location_id=loc_a.id, google_review_id="rev-a", reviewer_name="User A", reviewer_display_name="User A", star_rating=5, status=ReviewStatus.SCHEDULED, review_created_at=past_time)
    rev_b = Review(tenant_id=tenant_b.id, location_id=loc_b.id, google_review_id="rev-b", reviewer_name="User B", reviewer_display_name="User B", star_rating=5, status=ReviewStatus.SCHEDULED, review_created_at=past_time)
    db_session.add_all([rev_a, rev_b])
    db_session.flush()

    rep_a = Reply(tenant_id=tenant_a.id, review_id=rev_a.id, reply_text="Thanks from A", status=ReplyStatus.SCHEDULED, scheduled_for=past_time)
    rep_b = Reply(tenant_id=tenant_b.id, review_id=rev_b.id, reply_text="Thanks from B", status=ReplyStatus.SCHEDULED, scheduled_for=past_time)
    db_session.add_all([rep_a, rep_b])
    db_session.commit()

    # Halt Tenant A only
    kill_switch.set_tenant_halt(tenant_a.id, True)
    assert kill_switch.is_tenant_halted(tenant_a.id) is True
    assert kill_switch.is_tenant_halted(tenant_b.id) is False

    publishing_service = PublishingService(client=mock_google, kill_switch=kill_switch)
    scan_res = publishing_service.publish_scheduled_replies(db=db_session)

    # 1 published (Tenant B), 1 skipped/halted (Tenant A)
    assert scan_res["published_count"] == 1
    assert scan_res["skipped_count"] == 1

    db_session.refresh(rep_a)
    db_session.refresh(rep_b)
    assert rep_a.status == ReplyStatus.SCHEDULED
    assert rep_b.status == ReplyStatus.PUBLISHED

    # Verify Google state: Tenant A has no reply, Tenant B has published reply
    assert get_gbp_reply(mock_google, "accounts/kill-a", "loc-a", "rev-a") is None
    gbp_b = get_gbp_reply(mock_google, "accounts/kill-b", "loc-b", "rev-b")
    assert gbp_b is not None
    assert gbp_b["comment"] == "Thanks from B"
