"""
Tenant Isolation Penetration Tests for ReplyPilot.

Verifies:
1. Tenant A cannot read Tenant B's reviews, locations, replies, voice profiles, knowledge base, or audit logs.
2. Tenant A cannot update or delete Tenant B's resources via API or repository.
3. Multi-tenant query leak prevention under concurrent requests.
4. Cross-tenant mutation and injection prevention.
"""

import concurrent.futures
import threading
import uuid
from datetime import datetime, timezone
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool

from src.core.database import Base
from src.core.repository import BaseRepository
from src.core.tenant import (
    configure_tenant_session_listener,
    get_current_tenant_id,
    require_current_tenant_id,
    tenant_context,
    TenantAccessDeniedError,
    TenantRequiredError,
)
from src.models import (
    Agency,
    AuditLog,
    GoogleConnection,
    KnowledgeBaseEntry,
    Location,
    Reply,
    ReplyStatus,
    Review,
    ReviewStatus,
    Tenant,
    VoiceProfile,
    VoiceSample,
)
from src.main import app
from src.core.database import get_sync_db


@pytest.fixture
def session_factory():
    """Create an isolated in-memory SQLite database engine and sessionmaker."""
    engine = create_engine(
        "sqlite:///:memory:",
        echo=False,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    configure_tenant_session_listener(Session)
    return sessionmaker(bind=engine, autoflush=False, autocommit=False)


@pytest.fixture
def isolated_db(session_factory):
    """Yield primary session from session_factory."""
    session = session_factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def multi_tenant_fixture(isolated_db: Session):
    """Seed comprehensive test database with two separate tenants and all resource types."""
    db = isolated_db

    # Create Agency
    agency = Agency(name="Global Growth Agency", slug="global-growth")
    db.add(agency)
    db.commit()

    # Create Tenant A and Tenant B
    tenant_a = Tenant(agency_id=agency.id, name="Acme Dental Corp", slug="acme-dental")
    tenant_b = Tenant(agency_id=agency.id, name="Zenith Law Group", slug="zenith-law")
    db.add_all([tenant_a, tenant_b])
    db.commit()

    # Connections
    conn_a = GoogleConnection(
        tenant_id=tenant_a.id,
        google_account_id="accounts/1001",
        account_name="Acme Dental GBP",
        account_email="acme@dental.example.com",
        encrypted_access_token="enc_token_a",
        encrypted_refresh_token="enc_ref_a",
    )
    conn_b = GoogleConnection(
        tenant_id=tenant_b.id,
        google_account_id="accounts/2001",
        account_name="Zenith Law GBP",
        account_email="zenith@law.example.com",
        encrypted_access_token="enc_token_b",
        encrypted_refresh_token="enc_ref_b",
    )
    db.add_all([conn_a, conn_b])
    db.commit()

    # Locations
    loc_a = Location(
        tenant_id=tenant_a.id,
        google_connection_id=conn_a.id,
        google_location_id="locations/loc-a-1",
        name="Acme Downtown Clinic",
    )
    loc_b = Location(
        tenant_id=tenant_b.id,
        google_connection_id=conn_b.id,
        google_location_id="locations/loc-b-1",
        name="Zenith Midtown Office",
    )
    db.add_all([loc_a, loc_b])
    db.commit()

    # Reviews
    now = datetime.now(timezone.utc)
    review_a = Review(
        tenant_id=tenant_a.id,
        location_id=loc_a.id,
        google_review_id="review_google_a",
        reviewer_name="Alice Wonder",
        reviewer_display_name="Alice Wonder",
        star_rating=5,
        comment="Great dental cleaning with gentle touch!",
        review_created_at=now,
        status=ReviewStatus.NEW,
    )
    review_b = Review(
        tenant_id=tenant_b.id,
        location_id=loc_b.id,
        google_review_id="review_google_b",
        reviewer_name="Bob Builder",
        reviewer_display_name="Bob Builder",
        star_rating=1,
        comment="Legal consultation was disorganized and late.",
        review_created_at=now,
        status=ReviewStatus.HELD,
    )
    db.add_all([review_a, review_b])
    db.commit()

    # Replies
    reply_a = Reply(
        tenant_id=tenant_a.id,
        review_id=review_a.id,
        version=1,
        reply_text="Hi Alice, thank you for your kind words about our dental team!",
        status=ReplyStatus.SCHEDULED,
    )
    reply_b = Reply(
        tenant_id=tenant_b.id,
        review_id=review_b.id,
        version=1,
        reply_text="Hello Bob, we apologize for falling short during your consultation.",
        status=ReplyStatus.HELD,
    )
    db.add_all([reply_a, reply_b])
    db.commit()

    # Voice Profiles
    voice_a = VoiceProfile(
        tenant_id=tenant_a.id,
        name="Acme Dental Caring Voice",
        tone="empathetic, gentle, clinical",
    )
    voice_b = VoiceProfile(
        tenant_id=tenant_b.id,
        name="Zenith Law Authoritative Voice",
        tone="rigorous, formal, measured",
    )
    db.add_all([voice_a, voice_b])
    db.commit()

    # Knowledge Base Entries
    kb_a = KnowledgeBaseEntry(
        tenant_id=tenant_a.id,
        title="Insurance and Sedation Policy",
        content="We accept Delta Dental and offer nitrous oxide sedation.",
        category="services",
    )
    kb_b = KnowledgeBaseEntry(
        tenant_id=tenant_b.id,
        title="Retainer and Retainer Fees",
        content="Standard consultation retainer is $500 applied to initial billing.",
        category="billing",
    )
    db.add_all([kb_a, kb_b])
    db.commit()

    # Audit Logs
    audit_a = AuditLog(
        tenant_id=tenant_a.id,
        action="reply_scheduled",
        entity_type="Reply",
        entity_id=str(reply_a.id),
        details={"tenant": "Acme Dental"},
    )
    audit_b = AuditLog(
        tenant_id=tenant_b.id,
        action="reply_held",
        entity_type="Reply",
        entity_id=str(reply_b.id),
        details={"tenant": "Zenith Law"},
    )
    db.add_all([audit_a, audit_b])
    db.commit()

    return {
        "agency": agency,
        "tenant_a": tenant_a,
        "tenant_b": tenant_b,
        "loc_a": loc_a,
        "loc_b": loc_b,
        "review_a": review_a,
        "review_b": review_b,
        "reply_a": reply_a,
        "reply_b": reply_b,
        "voice_a": voice_a,
        "voice_b": voice_b,
        "kb_a": kb_a,
        "kb_b": kb_b,
        "audit_a": audit_a,
        "audit_b": audit_b,
    }


# ==============================================================================
# 1. READ ISOLATION PENETRATION TESTS (BaseRepository & ORM)
# ==============================================================================

def test_tenant_a_cannot_read_tenant_b_reviews(isolated_db: Session, multi_tenant_fixture):
    """Verify Tenant A context cannot read Tenant B's reviews via repository or session."""
    data = multi_tenant_fixture
    tenant_a_id = data["tenant_a"].id
    review_b_id = data["review_b"].id

    repo = BaseRepository(Review)
    with tenant_context(tenant_a_id):
        # 1. BaseRepository.get by ID
        result = repo.get(isolated_db, review_b_id)
        assert result is None, "Tenant A must NOT be able to read Tenant B's review by ID"

        # 2. BaseRepository.list
        reviews = repo.list(isolated_db)
        assert len(reviews) == 1
        assert reviews[0].id == data["review_a"].id
        assert reviews[0].tenant_id == tenant_a_id

        # 3. Direct ORM query
        orm_reviews = isolated_db.query(Review).all()
        assert len(orm_reviews) == 1
        assert orm_reviews[0].id == data["review_a"].id


def test_tenant_a_cannot_read_tenant_b_locations(isolated_db: Session, multi_tenant_fixture):
    """Verify Tenant A context cannot read Tenant B's locations."""
    data = multi_tenant_fixture
    tenant_a_id = data["tenant_a"].id
    loc_b_id = data["loc_b"].id

    repo = BaseRepository(Location)
    with tenant_context(tenant_a_id):
        assert repo.get(isolated_db, loc_b_id) is None
        locations = repo.list(isolated_db)
        assert len(locations) == 1
        assert locations[0].id == data["loc_a"].id
        assert locations[0].tenant_id == tenant_a_id


def test_tenant_a_cannot_read_tenant_b_replies(isolated_db: Session, multi_tenant_fixture):
    """Verify Tenant A context cannot read Tenant B's replies."""
    data = multi_tenant_fixture
    tenant_a_id = data["tenant_a"].id
    reply_b_id = data["reply_b"].id

    repo = BaseRepository(Reply)
    with tenant_context(tenant_a_id):
        assert repo.get(isolated_db, reply_b_id) is None
        replies = repo.list(isolated_db)
        assert len(replies) == 1
        assert replies[0].id == data["reply_a"].id
        assert replies[0].tenant_id == tenant_a_id


def test_tenant_a_cannot_read_tenant_b_voice_profiles(isolated_db: Session, multi_tenant_fixture):
    """Verify Tenant A context cannot read Tenant B's voice profiles."""
    data = multi_tenant_fixture
    tenant_a_id = data["tenant_a"].id
    voice_b_id = data["voice_b"].id

    repo = BaseRepository(VoiceProfile)
    with tenant_context(tenant_a_id):
        assert repo.get(isolated_db, voice_b_id) is None
        profiles = repo.list(isolated_db)
        assert len(profiles) == 1
        assert profiles[0].id == data["voice_a"].id
        assert profiles[0].tenant_id == tenant_a_id


def test_tenant_a_cannot_read_tenant_b_knowledge_base(isolated_db: Session, multi_tenant_fixture):
    """Verify Tenant A context cannot read Tenant B's knowledge base."""
    data = multi_tenant_fixture
    tenant_a_id = data["tenant_a"].id
    kb_b_id = data["kb_b"].id

    repo = BaseRepository(KnowledgeBaseEntry)
    with tenant_context(tenant_a_id):
        assert repo.get(isolated_db, kb_b_id) is None
        kb_entries = repo.list(isolated_db)
        assert len(kb_entries) == 1
        assert kb_entries[0].id == data["kb_a"].id
        assert kb_entries[0].tenant_id == tenant_a_id


def test_tenant_a_cannot_read_tenant_b_audit_logs(isolated_db: Session, multi_tenant_fixture):
    """Verify Tenant A context cannot read Tenant B's audit logs."""
    data = multi_tenant_fixture
    tenant_a_id = data["tenant_a"].id
    audit_b_id = data["audit_b"].id

    repo = BaseRepository(AuditLog)
    with tenant_context(tenant_a_id):
        assert repo.get(isolated_db, audit_b_id) is None
        logs = repo.list(isolated_db)
        assert len(logs) == 1
        assert logs[0].id == data["audit_a"].id
        assert logs[0].tenant_id == tenant_a_id


# ==============================================================================
# 2. MUTATION ISOLATION PENETRATION TESTS (Update / Delete / Insert)
# ==============================================================================

def test_tenant_a_cannot_update_or_delete_tenant_b_resources(isolated_db: Session, multi_tenant_fixture):
    """Verify Tenant A cannot update or delete any of Tenant B's resources."""
    data = multi_tenant_fixture
    tenant_a_id = data["tenant_a"].id
    review_b = data["review_b"]
    reply_b = data["reply_b"]
    loc_b = data["loc_b"]

    review_repo = BaseRepository(Review)
    reply_repo = BaseRepository(Reply)
    loc_repo = BaseRepository(Location)

    with tenant_context(tenant_a_id):
        # 1. Attempt to update Tenant B's review object
        with pytest.raises(TenantAccessDeniedError):
            review_repo.update(isolated_db, review_b, {"comment": "Hacked comment"})

        # 2. Attempt to delete Tenant B's review by ID
        del_result = review_repo.delete(isolated_db, review_b.id)
        assert del_result is False, "Repository delete should return False for cross-tenant target"

        # 3. Attempt to update Tenant B's reply
        with pytest.raises(TenantAccessDeniedError):
            reply_repo.update(isolated_db, reply_b, {"reply_text": "Hacked reply text"})

        # 4. Attempt to delete Tenant B's reply by ID
        del_reply = reply_repo.delete(isolated_db, reply_b.id)
        assert del_reply is False

        # 5. Attempt to update Tenant B's location
        with pytest.raises(TenantAccessDeniedError):
            loc_repo.update(isolated_db, loc_b, {"name": "Hacked Clinic Name"})

        # 6. Attempt to delete Tenant B's location by ID
        del_loc = loc_repo.delete(isolated_db, loc_b.id)
        assert del_loc is False

    # Verify outside tenant context that Tenant B's resources remain intact and unmodified
    with tenant_context(data["tenant_b"].id):
        unchanged_review = review_repo.get(isolated_db, review_b.id)
        assert unchanged_review is not None
        assert unchanged_review.comment == "Legal consultation was disorganized and late."

        unchanged_reply = reply_repo.get(isolated_db, reply_b.id)
        assert unchanged_reply is not None
        assert "apologize" in unchanged_reply.reply_text


def test_tenant_a_cannot_create_resource_under_tenant_b(isolated_db: Session, multi_tenant_fixture):
    """Verify Tenant A cannot inject resources with Tenant B's tenant_id."""
    data = multi_tenant_fixture
    tenant_a_id = data["tenant_a"].id
    tenant_b_id = data["tenant_b"].id

    review_repo = BaseRepository(Review)
    with tenant_context(tenant_a_id):
        with pytest.raises(TenantAccessDeniedError):
            review_repo.create(
                isolated_db,
                {
                    "tenant_id": tenant_b_id,  # Malicious injection
                    "location_id": data["loc_a"].id,
                    "google_review_id": "malicious_review_123",
                    "reviewer_name": "Attacker",
                    "reviewer_display_name": "Attacker Display",
                    "star_rating": 1,
                    "comment": "Injected comment",
                    "review_created_at": datetime.now(timezone.utc),
                    "status": ReviewStatus.NEW,
                },
            )


# ==============================================================================
# 3. API-LEVEL PENETRATION TESTS (FastAPI TestClient)
# ==============================================================================

def test_api_tenant_isolation_boundary(session_factory, multi_tenant_fixture):
    """Verify HTTP API endpoints reject cross-tenant data requests and mutations."""
    data = multi_tenant_fixture
    tenant_a_id = data["tenant_a"].id
    tenant_b_id = data["tenant_b"].id
    review_b_id = data["review_b"].id
    reply_b_id = data["reply_b"].id
    loc_b_id = data["loc_b"].id

    def _override_get_db():
        s = session_factory()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_sync_db] = _override_get_db
    client = TestClient(app)

    try:
        with tenant_context(tenant_a_id):
            # 1. GET /reviews/{id} for Tenant B's review -> 404
            res = client.get(f"/reviews/{review_b_id}")
            assert res.status_code == 404
            assert f"Review with ID '{review_b_id}' not found" in res.json()["detail"]

            # 2. GET /reviews (list) -> must contain only Tenant A's review
            list_res = client.get("/reviews")
            assert list_res.status_code == 200
            reviews_returned = list_res.json()
            assert len(reviews_returned) == 1
            assert reviews_returned[0]["id"] == str(data["review_a"].id)
            assert reviews_returned[0]["tenant_id"] == str(tenant_a_id)

            # 3. POST /reviews/{id}/regenerate on Tenant B's review -> 404
            regen_res = client.post(f"/reviews/{review_b_id}/regenerate")
            assert regen_res.status_code == 404

            # 4. POST /replies/{id}/approve on Tenant B's reply -> 404
            approve_res = client.post(f"/replies/{reply_b_id}/approve")
            assert approve_res.status_code == 404

            # 5. POST /replies/{id}/skip on Tenant B's reply -> 404
            skip_res = client.post(f"/replies/{reply_b_id}/skip", json={"reason": "Attacker skip"})
            assert skip_res.status_code == 404

            # 6. GET /locations -> only Tenant A locations
            loc_res = client.get("/locations")
            assert loc_res.status_code == 200
            locations_returned = loc_res.json()
            assert len(locations_returned) == 1
            assert locations_returned[0]["id"] == str(data["loc_a"].id)
    finally:
        app.dependency_overrides.clear()


# ==============================================================================
# 4. CONCURRENT REQUESTS LEAK PREVENTION TEST
# ==============================================================================

def test_concurrent_multi_tenant_query_leak_prevention(session_factory, multi_tenant_fixture):
    """
    Verify high-concurrency requests across multiple threads executing simultaneously
    maintain complete context isolation without leaking across threads.
    """
    data = multi_tenant_fixture
    tenant_a_id = data["tenant_a"].id
    tenant_b_id = data["tenant_b"].id
    iterations = 50

    errors: list[str] = []

    def _query_worker(tenant_id: uuid.UUID, expected_review_id: uuid.UUID):
        """Worker executing in a dedicated thread with its own tenant context."""
        thread_session = session_factory()
        try:
            with tenant_context(tenant_id):
                for _ in range(iterations):
                    # Verify context is maintained
                    current = get_current_tenant_id()
                    if current != tenant_id:
                        errors.append(f"ContextVar mismatch: expected {tenant_id}, got {current}")

                    # Query reviews via repository
                    repo = BaseRepository(Review)
                    reviews = repo.list(thread_session)
                    if len(reviews) != 1:
                        errors.append(f"Leak: expected 1 review for tenant {tenant_id}, got {len(reviews)}")
                    elif reviews[0].id != expected_review_id:
                        errors.append(f"Leak: Tenant {tenant_id} received review {reviews[0].id} instead of {expected_review_id}")

                    # Query replies via repository
                    reply_repo = BaseRepository(Reply)
                    replies = reply_repo.list(thread_session)
                    if len(replies) != 1:
                        errors.append(f"Leak: expected 1 reply for tenant {tenant_id}, got {len(replies)}")
                    elif replies[0].tenant_id != tenant_id:
                        errors.append(f"Leak: Tenant {tenant_id} received reply from tenant {replies[0].tenant_id}")
        finally:
            thread_session.close()

    # Launch concurrent worker threads for Tenant A and Tenant B simultaneously
    threads = [
        threading.Thread(target=_query_worker, args=(tenant_a_id, data["review_a"].id)),
        threading.Thread(target=_query_worker, args=(tenant_b_id, data["review_b"].id)),
        threading.Thread(target=_query_worker, args=(tenant_a_id, data["review_a"].id)),
        threading.Thread(target=_query_worker, args=(tenant_b_id, data["review_b"].id)),
    ]

    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert len(errors) == 0, f"Concurrent tenant isolation failures: {errors[:5]}"
