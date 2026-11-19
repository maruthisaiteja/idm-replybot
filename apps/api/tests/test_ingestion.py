import base64
import json
import os
import uuid
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from replypilot_google.client_interface import GoogleRateLimitError
from replypilot_google.mock_client import MockGoogleBusinessProfileClient, C1_C14_SEED_REVIEWS
from src.core.database import Base, get_sync_db
from src.core.security import decrypt_token, encrypt_token
from src.main import app
from src.models import (
    Agency,
    GoogleConnection,
    Location,
    Reply,
    ReplyStatus,
    Review,
    ReviewStatus,
    Tenant,
    VoiceProfile,
    VoiceSample,
)
from src.services.google_service import (
    GoogleService,
    decode_oauth_state,
    encode_oauth_state,
    get_google_client,
    reset_mock_google_client,
)
from src.services.ingestion_service import IngestionService, parse_star_rating
from src.services.review_status_machine import (
    InvalidStatusTransitionError,
    ReviewStatusMachine,
    can_transition,
    handle_customer_review_edit,
    transition_review,
)
try:
    from tasks.ingestion_tasks import poll_location_reviews
except ImportError:
    from apps.worker.src.tasks.ingestion_tasks import poll_location_reviews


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

    def _override_get_sync_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_sync_db] = _override_get_sync_db
    test_client = TestClient(app)
    yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def sample_agency_and_tenant(db_session):
    """Seed Agency and Tenant records for test operations."""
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
        settings={},
    )
    db_session.add(tenant)
    db_session.commit()
    db_session.refresh(tenant)
    db_session.refresh(agency)
    return agency, tenant


# ==============================================================================
# 1. OAuth Connect & Callback Flow with Encrypted Tokens
# ==============================================================================

def test_oauth_connect_endpoint(client, sample_agency_and_tenant):
    agency, tenant = sample_agency_and_tenant

    response = client.get(f"/google/connect?tenant_id={tenant.id}")
    assert response.status_code == 200
    data = response.json()

    assert "authorization_url" in data
    assert "state" in data

    auth_url = data["authorization_url"]
    assert "accounts.google.com" in auth_url
    assert "business.manage" in auth_url

    # Verify state parameter decodes to tenant and agency IDs
    state_payload = decode_oauth_state(data["state"])
    assert state_payload["tenant_id"] == str(tenant.id)
    assert state_payload["agency_id"] == str(agency.id)


def test_oauth_connect_nonexistent_tenant(client):
    fake_id = uuid.uuid4()
    response = client.get(f"/google/connect?tenant_id={fake_id}")
    assert response.status_code == 404
    assert f"Tenant '{fake_id}' not found" in response.json()["detail"]


def test_oauth_callback_flow_creates_encrypted_connection(client, db_session, sample_agency_and_tenant):
    agency, tenant = sample_agency_and_tenant

    # Generate valid state
    state = encode_oauth_state(tenant_id=tenant.id, agency_id=agency.id)

    # Call callback endpoint
    response = client.get(f"/google/callback?code=mock_code_123&state={state}")
    assert response.status_code == 200
    data = response.json()

    assert data["status"] == "connected"
    assert data["tenant_id"] == str(tenant.id)
    assert len(data["connections"]) >= 1
    assert len(data["locations"]) >= 1

    # Verify in DB
    conn = (
        db_session.query(GoogleConnection)
        .filter(GoogleConnection.tenant_id == tenant.id)
        .first()
    )
    assert conn is not None
    assert conn.status == "active"
    assert conn.google_account_id.startswith("accounts/")

    # Verify token encryption (AES-256-GCM)
    assert conn.encrypted_refresh_token != ""
    assert conn.encrypted_refresh_token != "mock-refresh-token-for-mock_code_123"

    # Decrypt and verify
    decrypted_refresh = decrypt_token(conn.encrypted_refresh_token)
    assert decrypted_refresh == "mock-refresh-token-for-mock_code_123"

    decrypted_access = decrypt_token(conn.encrypted_access_token)
    assert decrypted_access == "mock-access-token-for-mock_code_123"

    # Verify discovered locations in DB
    locs = db_session.query(Location).filter(Location.tenant_id == tenant.id).all()
    assert len(locs) >= 2
    assert any("loc-downtown" in l.google_location_id for l in locs)


def test_oauth_callback_invalid_state(client):
    response = client.get("/google/callback?code=mock_code&state=invalid_base64_not_json")
    assert response.status_code == 400
    assert "Invalid OAuth state" in response.json()["detail"]


# ==============================================================================
# 2. Location Management Endpoints
# ==============================================================================

def test_locations_list_and_patch(client, db_session, sample_agency_and_tenant):
    agency, tenant = sample_agency_and_tenant

    # Connect Google to populate locations
    state = encode_oauth_state(tenant_id=tenant.id, agency_id=agency.id)
    client.get(f"/google/callback?code=mock_code&state={state}")

    # List locations for tenant
    response = client.get(f"/locations?tenant_id={tenant.id}")
    assert response.status_code == 200
    loc_list = response.json()
    assert len(loc_list) >= 2

    target_loc = loc_list[0]
    loc_id = target_loc["id"]

    # PATCH location
    patch_payload = {
        "name": "Premier Dental - Renovated Downtown",
        "is_active": False,
        "sync_status": "paused",
    }
    patch_resp = client.patch(f"/locations/{loc_id}", json=patch_payload)
    assert patch_resp.status_code == 200
    updated_data = patch_resp.json()
    assert updated_data["name"] == "Premier Dental - Renovated Downtown"
    assert updated_data["is_active"] is False
    assert updated_data["sync_status"] == "paused"

    # Verify persistence in DB
    db_loc = db_session.query(Location).filter(Location.id == uuid.UUID(loc_id)).first()
    assert db_loc.name == "Premier Dental - Renovated Downtown"
    assert db_loc.is_active is False
    assert db_loc.sync_status == "paused"


def test_location_remapping_to_another_tenant(client, db_session, sample_agency_and_tenant):
    agency, tenant_a = sample_agency_and_tenant

    # Create second tenant
    tenant_b = Tenant(
        agency_id=agency.id,
        name="Second Clinic Tenant",
        slug="second-clinic",
    )
    db_session.add(tenant_b)
    db_session.commit()

    # Create a location assigned to tenant_a
    conn = GoogleConnection(
        tenant_id=tenant_a.id,
        google_account_id="accounts/1001",
        account_email="admin@test.com",
        encrypted_access_token=encrypt_token("access"),
        encrypted_refresh_token=encrypt_token("refresh"),
        status="active",
    )
    db_session.add(conn)
    db_session.flush()

    loc = Location(
        tenant_id=tenant_a.id,
        google_connection_id=conn.id,
        google_location_id="accounts/1001/locations/loc-downtown",
        name="Downtown Branch",
        sync_status="discovered",
    )
    db_session.add(loc)
    db_session.commit()

    # Re-map location to tenant_b
    patch_resp = client.patch(f"/locations/{loc.id}", json={"tenant_id": str(tenant_b.id)})
    assert patch_resp.status_code == 200
    assert patch_resp.json()["tenant_id"] == str(tenant_b.id)

    db_session.refresh(loc)
    assert loc.tenant_id == tenant_b.id


# ==============================================================================
# 3. Historical Backfill, Already Replied Detection & Voice Sample Extraction
# ==============================================================================

def test_historical_review_backfill_and_voice_sample_extraction(db_session, sample_agency_and_tenant):
    agency, tenant = sample_agency_and_tenant
    mock_client = reset_mock_google_client()

    conn = GoogleConnection(
        tenant_id=tenant.id,
        google_account_id="accounts/1001",
        account_email="test@premierdental.com",
        encrypted_access_token=encrypt_token("mock-access-token"),
        encrypted_refresh_token=encrypt_token("mock-refresh-token"),
        status="active",
    )
    db_session.add(conn)
    db_session.flush()

    location = Location(
        tenant_id=tenant.id,
        google_connection_id=conn.id,
        google_location_id="accounts/1001/locations/loc-downtown",
        name="Premier Dental - Downtown Clinic",
        sync_status="discovered",
    )
    db_session.add(location)
    db_session.commit()

    service = IngestionService(mock_client, GoogleService(mock_client))
    summary = service.backfill_location(location.id, db_session)

    # 14 C1-C14 seed reviews in mock client
    assert summary["status"] == "success"
    assert summary["total_processed"] == 14
    assert summary["created"] == 14
    assert summary["already_replied"] == 1  # C13 has existing reply

    # Verify review C13 status is already_replied
    c13_review = (
        db_session.query(Review)
        .filter(Review.google_review_id == "c13-already-replied")
        .first()
    )
    assert c13_review is not None
    assert c13_review.status == ReviewStatus.ALREADY_REPLIED
    assert c13_review.has_existing_reply is True

    # Verify other reviews without existing replies are NEW
    c1_review = (
        db_session.query(Review)
        .filter(Review.google_review_id == "c1-positive-praise")
        .first()
    )
    assert c1_review is not None
    assert c1_review.status == ReviewStatus.NEW
    assert c1_review.has_existing_reply is False

    # Verify voice sample was extracted from owner reply
    voice_samples = db_session.query(VoiceSample).filter(VoiceSample.tenant_id == tenant.id).all()
    assert len(voice_samples) == 1
    sample = voice_samples[0]
    assert sample.source == "google_existing"
    assert "Linda" in sample.sample_reply_text
    assert sample.star_rating == 5

    # Verify location metrics updated
    db_session.refresh(location)
    assert location.sync_status == "synced"
    assert location.last_synced_at is not None
    assert location.review_count == 14


# ==============================================================================
# 4. Idempotent Deduplication
# ==============================================================================

def test_idempotent_deduplication(db_session, sample_agency_and_tenant):
    agency, tenant = sample_agency_and_tenant
    mock_client = reset_mock_google_client()

    conn = GoogleConnection(
        tenant_id=tenant.id,
        google_account_id="accounts/1001",
        account_email="test@premierdental.com",
        encrypted_access_token=encrypt_token("mock-token"),
        encrypted_refresh_token=encrypt_token("mock-refresh"),
        status="active",
    )
    db_session.add(conn)
    db_session.flush()

    location = Location(
        tenant_id=tenant.id,
        google_connection_id=conn.id,
        google_location_id="accounts/1001/locations/loc-downtown",
        name="Premier Dental",
    )
    db_session.add(location)
    db_session.commit()

    service = IngestionService(mock_client, GoogleService(mock_client))

    # Initial backfill
    first_run = service.backfill_location(location.id, db_session)
    assert first_run["created"] == 14
    assert first_run["unchanged"] == 0

    total_reviews_after_first = db_session.query(Review).count()
    total_samples_after_first = db_session.query(VoiceSample).count()

    # Second backfill (idempotency test)
    second_run = service.backfill_location(location.id, db_session)
    assert second_run["created"] == 0
    assert second_run["updated"] == 0
    assert second_run["unchanged"] == 14

    # Verify counts remained strictly unchanged
    assert db_session.query(Review).count() == total_reviews_after_first
    assert db_session.query(VoiceSample).count() == total_samples_after_first

    # Third check: single review ingestion idempotency
    c1_raw = next(r for r in C1_C14_SEED_REVIEWS if r["reviewId"] == "c1-positive-praise")
    rev, action = service.ingest_review(db_session, location, c1_raw)
    assert action == "unchanged"


# ==============================================================================
# 5. Customer-Edited Review Handling (Pre-Publish vs Post-Publish)
# ==============================================================================

def test_customer_edited_review_pre_publish_resets_status(db_session, sample_agency_and_tenant):
    """
    If customer edits review while our reply is not yet published
    (e.g., status is new/classified/generated/scheduled with draft reply),
    reset review status to NEW for re-classification and re-generation.
    """
    agency, tenant = sample_agency_and_tenant
    mock_client = reset_mock_google_client()
    service = IngestionService(mock_client, GoogleService(mock_client))

    conn = GoogleConnection(
        tenant_id=tenant.id,
        google_account_id="accounts/1001",
        account_email="test@premierdental.com",
        encrypted_access_token=encrypt_token("tok"),
        encrypted_refresh_token=encrypt_token("ref"),
    )
    db_session.add(conn)
    db_session.flush()

    location = Location(
        tenant_id=tenant.id,
        google_connection_id=conn.id,
        google_location_id="loc-downtown",
        name="Clinic",
    )
    db_session.add(location)
    db_session.flush()

    # Ingest original 5-star review
    orig_review = {
        "reviewId": "rev-edit-test-1",
        "reviewer": {"displayName": "Alice Cooper"},
        "starRating": "FIVE",
        "comment": "Had a fantastic visit! Friendly doctors.",
        "createTime": "2026-11-10T10:00:00Z",
    }
    review, action = service.ingest_review(db_session, location, orig_review)
    db_session.commit()
    assert action == "created"
    assert review.status == ReviewStatus.NEW

    # Progress through status machine to GENERATED and add DRAFT reply
    transition_review(review, ReviewStatus.CLASSIFIED, db=db_session)
    transition_review(review, ReviewStatus.GENERATED, db=db_session)
    reply = Reply(
        tenant_id=tenant.id,
        review_id=review.id,
        reply_text="Thank you Alice! See you soon.",
        status=ReplyStatus.DRAFT,
    )
    db_session.add(reply)
    db_session.commit()
    assert review.status == ReviewStatus.GENERATED

    # Customer edits their review to 2 stars with complaint
    edited_review = {
        "reviewId": "rev-edit-test-1",
        "reviewer": {"displayName": "Alice Cooper"},
        "starRating": "TWO",
        "comment": "UPDATE: The tooth crown fell off after 2 days! Very upset.",
        "createTime": "2026-11-10T10:00:00Z",
        "updateTime": "2026-11-12T15:00:00Z",
    }
    updated_rev, edit_action = service.ingest_review(
        db_session,
        location,
        edited_review,
        event_type="UPDATED_REVIEW",
    )
    db_session.commit()

    assert edit_action == "updated"
    assert updated_rev.star_rating == 2
    assert "tooth crown fell off" in updated_rev.comment

    # Crucial assertion: Pre-publish edit RESETS review status to NEW
    assert updated_rev.status == ReviewStatus.NEW
    assert updated_rev.customer_edited_after_publish is False

    # Pending reply draft should be held
    db_session.refresh(reply)
    assert reply.status == ReplyStatus.HELD


def test_customer_edited_review_post_publish_marks_held_and_flagged(db_session, sample_agency_and_tenant):
    """
    If customer edits review AFTER our reply is already published:
    - Set review status to HELD
    - Flag review with customer_edited_after_publish = True
    - DO NOT auto-edit the reply!
    """
    agency, tenant = sample_agency_and_tenant
    mock_client = reset_mock_google_client()
    service = IngestionService(mock_client, GoogleService(mock_client))

    conn = GoogleConnection(
        tenant_id=tenant.id,
        google_account_id="accounts/1001",
        account_email="test@premierdental.com",
        encrypted_access_token=encrypt_token("tok"),
        encrypted_refresh_token=encrypt_token("ref"),
    )
    db_session.add(conn)
    db_session.flush()

    location = Location(
        tenant_id=tenant.id,
        google_connection_id=conn.id,
        google_location_id="loc-downtown",
        name="Clinic",
    )
    db_session.add(location)
    db_session.flush()

    # Ingest original review
    orig_review = {
        "reviewId": "rev-post-pub-1",
        "reviewer": {"displayName": "Bob Builder"},
        "starRating": "FIVE",
        "comment": "Love the staff here!",
        "createTime": "2026-11-01T12:00:00Z",
    }
    review, action = service.ingest_review(db_session, location, orig_review)
    db_session.commit()

    # Reply has been PUBLISHED
    transition_review(review, ReviewStatus.CLASSIFIED, db=db_session)
    transition_review(review, ReviewStatus.GENERATED, db=db_session)
    transition_review(review, ReviewStatus.GATED, db=db_session)
    transition_review(review, ReviewStatus.SCHEDULED, db=db_session)
    transition_review(review, ReviewStatus.PUBLISHED, db=db_session)

    published_reply = Reply(
        tenant_id=tenant.id,
        review_id=review.id,
        reply_text="Thanks Bob! We appreciate you.",
        status=ReplyStatus.PUBLISHED,
        published_at=datetime.now(timezone.utc),
    )
    db_session.add(published_reply)
    db_session.commit()

    assert review.status == ReviewStatus.PUBLISHED

    # Customer edits review post-publish
    edited_review = {
        "reviewId": "rev-post-pub-1",
        "reviewer": {"displayName": "Bob Builder"},
        "starRating": "ONE",
        "comment": "UPDATE: Billed $500 for a free consultation! Complete fraud.",
        "createTime": "2026-11-01T12:00:00Z",
        "updateTime": "2026-11-18T16:00:00Z",
    }
    updated_rev, edit_action = service.ingest_review(
        db_session,
        location,
        edited_review,
        event_type="UPDATED_REVIEW",
    )
    db_session.commit()

    assert edit_action == "updated"
    assert updated_rev.star_rating == 1

    # Crucial assertions for Post-Publish edits:
    # 1. Status is HELD
    assert updated_rev.status == ReviewStatus.HELD
    # 2. Flagged customer_edited_after_publish
    assert updated_rev.customer_edited_after_publish is True
    # 3. Published reply text was NOT modified
    db_session.refresh(published_reply)
    assert published_reply.reply_text == "Thanks Bob! We appreciate you."
    assert published_reply.status == ReplyStatus.PUBLISHED


# ==============================================================================
# 6. Pub/Sub Webhook Payload Decoding
# ==============================================================================

def test_pubsub_webhook_push_envelope_decoding(client, db_session, sample_agency_and_tenant):
    agency, tenant = sample_agency_and_tenant

    conn = GoogleConnection(
        tenant_id=tenant.id,
        google_account_id="accounts/1001",
        account_email="test@premierdental.com",
        encrypted_access_token=encrypt_token("tok"),
        encrypted_refresh_token=encrypt_token("ref"),
    )
    db_session.add(conn)
    db_session.flush()

    location = Location(
        tenant_id=tenant.id,
        google_connection_id=conn.id,
        google_location_id="accounts/1001/locations/loc-downtown",
        name="Premier Dental Downtown",
    )
    db_session.add(location)
    db_session.commit()

    # Construct Pub/Sub message data
    pubsub_inner_data = {
        "notificationType": "NEW_REVIEW",
        "resource": "accounts/1001/locations/loc-downtown/reviews/pubsub-review-99",
        "review": {
            "reviewId": "pubsub-review-99",
            "reviewer": {"displayName": "Marcus Aurelius"},
            "starRating": "FIVE",
            "comment": "Top notch dental clinic, virtually painless cleaning!",
            "createTime": "2026-11-19T08:00:00Z",
        },
    }
    encoded_data = base64.b64encode(json.dumps(pubsub_inner_data).encode("utf-8")).decode("utf-8")

    envelope = {
        "message": {
            "data": encoded_data,
            "messageId": "msg-12345",
            "publishTime": "2026-11-19T08:00:01Z",
        },
        "subscription": "projects/replypilot/subscriptions/gbp-reviews",
    }

    response = client.post("/google/pubsub", json=envelope)
    assert response.status_code == 200
    res_data = response.json()
    assert res_data["status"] == "success"
    assert res_data["action"] == "created"

    # Verify review was ingested in DB
    ingested = (
        db_session.query(Review)
        .filter(Review.google_review_id == "pubsub-review-99")
        .first()
    )
    assert ingested is not None
    assert ingested.star_rating == 5
    assert ingested.status == ReviewStatus.NEW
    assert "Marcus" in ingested.reviewer_display_name


def test_pubsub_webhook_verification_token(client, db_session, sample_agency_and_tenant):
    envelope = {
        "message": {
            "data": base64.b64encode(b'{"notificationType": "NEW_REVIEW"}').decode("utf-8"),
            "messageId": "msg-1",
        }
    }

    # When PUBSUB_VERIFICATION_TOKEN is set in env
    with patch.dict(os.environ, {"PUBSUB_VERIFICATION_TOKEN": "my-secret-token"}):
        # 1. Missing or wrong token -> 401
        res_fail = client.post("/google/pubsub", json=envelope)
        assert res_fail.status_code == 401

        # 2. Correct token in header -> 200 (processed or ignored)
        res_ok = client.post(
            "/google/pubsub",
            json=envelope,
            headers={"X-Goog-Pubsub-Token": "my-secret-token"},
        )
        assert res_ok.status_code == 200


# ==============================================================================
# 7. Review Status Machine Transitions
# ==============================================================================

def test_review_status_machine_full_happy_path(db_session, sample_agency_and_tenant):
    agency, tenant = sample_agency_and_tenant
    rev = Review(
        tenant_id=tenant.id,
        location_id=uuid.uuid4(),
        google_review_id="sm-test-1",
        reviewer_name="Tester",
        reviewer_display_name="Tester",
        star_rating=5,
        review_created_at=datetime.now(timezone.utc),
        status=ReviewStatus.NEW,
    )

    # new -> classified -> generated -> gated -> scheduled -> published
    assert can_transition(rev.status, ReviewStatus.CLASSIFIED)
    ReviewStatusMachine.transition(rev, ReviewStatus.CLASSIFIED)
    assert rev.status == ReviewStatus.CLASSIFIED

    assert can_transition(rev.status, ReviewStatus.GENERATED)
    ReviewStatusMachine.transition(rev, ReviewStatus.GENERATED)
    assert rev.status == ReviewStatus.GENERATED

    assert can_transition(rev.status, ReviewStatus.GATED)
    ReviewStatusMachine.transition(rev, ReviewStatus.GATED)
    assert rev.status == ReviewStatus.GATED

    assert can_transition(rev.status, ReviewStatus.SCHEDULED)
    ReviewStatusMachine.transition(rev, ReviewStatus.SCHEDULED)
    assert rev.status == ReviewStatus.SCHEDULED

    assert can_transition(rev.status, ReviewStatus.PUBLISHED)
    ReviewStatusMachine.transition(rev, ReviewStatus.PUBLISHED)
    assert rev.status == ReviewStatus.PUBLISHED


def test_review_status_machine_invalid_transitions():
    rev = Review(
        tenant_id=uuid.uuid4(),
        location_id=uuid.uuid4(),
        google_review_id="invalid-test",
        reviewer_name="Tester",
        reviewer_display_name="Tester",
        star_rating=5,
        review_created_at=datetime.now(timezone.utc),
        status=ReviewStatus.ALREADY_REPLIED,
    )

    # ALREADY_REPLIED cannot jump directly to PUBLISHED or SCHEDULED
    assert not can_transition(rev.status, ReviewStatus.PUBLISHED)
    with pytest.raises(InvalidStatusTransitionError):
        ReviewStatusMachine.transition(rev, ReviewStatus.PUBLISHED)

    # NEW cannot jump directly to PUBLISHED without pipeline stages
    rev.status = ReviewStatus.NEW
    assert not can_transition(rev.status, ReviewStatus.PUBLISHED)
    with pytest.raises(InvalidStatusTransitionError):
        ReviewStatusMachine.transition(rev, ReviewStatus.PUBLISHED)


# ==============================================================================
# 8. Polling Task with 429 Exponential Backoff
# ==============================================================================

def test_celery_poll_task_success(db_session, sample_agency_and_tenant):
    agency, tenant = sample_agency_and_tenant
    mock_client = reset_mock_google_client()

    conn = GoogleConnection(
        tenant_id=tenant.id,
        google_account_id="accounts/1001",
        account_email="test@premierdental.com",
        encrypted_access_token=encrypt_token("tok"),
        encrypted_refresh_token=encrypt_token("ref"),
    )
    db_session.add(conn)
    db_session.flush()

    location = Location(
        tenant_id=tenant.id,
        google_connection_id=conn.id,
        google_location_id="accounts/1001/locations/loc-downtown",
        name="Downtown",
    )
    db_session.add(location)
    db_session.commit()

    # Mock SyncSessionLocal across both potential import paths to yield our test db_session
    with patch("apps.worker.src.tasks.ingestion_tasks.SyncSessionLocal", return_value=db_session, create=True), \
         patch("tasks.ingestion_tasks.SyncSessionLocal", return_value=db_session, create=True):
        res = poll_location_reviews.apply(args=[str(location.id), str(tenant.id), 0.0]).get()
        assert res["status"] == "success"
        assert res["total_processed"] == 14


def test_celery_poll_task_429_exponential_backoff(db_session, sample_agency_and_tenant):
    agency, tenant = sample_agency_and_tenant

    conn = GoogleConnection(
        tenant_id=tenant.id,
        google_account_id="accounts/1001",
        account_email="test@premierdental.com",
        encrypted_access_token=encrypt_token("tok"),
        encrypted_refresh_token=encrypt_token("ref"),
    )
    db_session.add(conn)
    db_session.flush()

    location = Location(
        tenant_id=tenant.id,
        google_connection_id=conn.id,
        google_location_id="accounts/1001/locations/loc-downtown",
        name="Downtown",
    )
    db_session.add(location)
    db_session.commit()

    # Mock IngestionService.backfill_location to raise GoogleRateLimitError
    mod = poll_location_reviews.__module__
    with patch(f"{mod}.SyncSessionLocal", return_value=db_session), \
         patch(f"{mod}.IngestionService") as MockServiceClass:

        mock_svc = MagicMock()
        mock_svc.backfill_location.side_effect = GoogleRateLimitError(
            "API Rate limit exceeded",
            retry_after_seconds=30,
        )
        MockServiceClass.return_value = mock_svc

        # Execute celery task with mocked self.retry
        with patch.object(poll_location_reviews, "retry", side_effect=Exception("TaskRetryRaised")) as mock_retry:
            poll_location_reviews.request.retries = 2
            with pytest.raises(Exception, match="TaskRetryRaised"):
                poll_location_reviews(
                    location_id=str(location.id),
                    tenant_id=str(tenant.id),
                    jitter_max_seconds=0.0,
                )

            # Retries = 2 -> backoff countdown = 30 * (2 ** 2) = 120s
            mock_retry.assert_called_once()
            _, kwargs = mock_retry.call_args
            assert kwargs["countdown"] == 120
            assert isinstance(kwargs["exc"], GoogleRateLimitError)
