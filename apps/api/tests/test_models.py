from datetime import UTC, datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from src.core.database import Base
from src.models import (
    Agency,
    AuditLog,
    BannedPhrase,
    BannedPhraseMatchType,
    Classification,
    EditPair,
    EmojiPolicy,
    GoogleConnection,
    Job,
    JobStatus,
    KnowledgeBaseEntry,
    Location,
    Reply,
    ReplyStatus,
    Review,
    ReviewStatus,
    Sentiment,
    Tenant,
    Urgency,
    User,
    UserRole,
    VoiceProfile,
    VoiceSample,
)


@pytest.fixture
def session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    SessionFactory = sessionmaker(bind=engine)
    s = SessionFactory()
    try:
        yield s
    finally:
        s.close()

def test_full_domain_models_creation(session: Session):
    # 1. Agency
    agency = Agency(name="Omni Media Group", slug="omni-media")
    session.add(agency)
    session.commit()
    assert agency.id is not None

    # 2. Users (Admin and Member)
    admin_user = User(
        agency_id=agency.id,
        email="admin@omnimeda.com",
        hashed_password="hash",
        full_name="Alice Admin",
        role=UserRole.AGENCY_ADMIN,
    )
    member_user = User(
        agency_id=agency.id,
        email="member@omnimeda.com",
        hashed_password="hash",
        full_name="Bob Member",
        role=UserRole.AGENCY_MEMBER,
    )
    session.add_all([admin_user, member_user])
    session.commit()

    # 3. Tenant
    tenant = Tenant(
        agency_id=agency.id,
        name="Lakeside Cafe",
        slug="lakeside-cafe",
        timezone="America/Chicago",
    )
    session.add(tenant)
    session.commit()
    assert tenant.agency.name == "Omni Media Group"

    # 4. GoogleConnection
    conn = GoogleConnection(
        tenant_id=tenant.id,
        google_account_id="accounts/99901",
        account_email="owner@lakesidecafe.com",
        encrypted_access_token="enc_access",
        encrypted_refresh_token="enc_refresh",
        scopes=["https://www.googleapis.com/auth/business.manage"],
    )
    session.add(conn)
    session.commit()

    # 5. Location
    loc = Location(
        tenant_id=tenant.id,
        google_connection_id=conn.id,
        google_location_id="accounts/99901/locations/loc-01",
        name="Lakeside Cafe - Main Branch",
        address={"street": "123 Lakeview Blvd", "city": "Austin", "state": "TX"},
    )
    session.add(loc)
    session.commit()
    assert loc.google_connection.account_email == "owner@lakesidecafe.com"

    # 6. Review
    now = datetime.now(UTC)
    review = Review(
        tenant_id=tenant.id,
        location_id=loc.id,
        google_review_id="rev-001",
        reviewer_name="John Doe",
        reviewer_display_name="John",
        star_rating=5,
        comment="Incredible avocado toast and warm atmosphere!",
        status=ReviewStatus.NEW,
        review_created_at=now,
    )
    session.add(review)
    session.commit()
    assert review.location.name == "Lakeside Cafe - Main Branch"

    # 7. Classification
    classification = Classification(
        tenant_id=tenant.id,
        review_id=review.id,
        sentiment=Sentiment.POSITIVE,
        urgency=Urgency.LOW,
        topics=["food_quality", "atmosphere"],
        requires_human_review=False,
    )
    session.add(classification)
    session.commit()
    assert review.classification is not None
    assert review.classification.sentiment == Sentiment.POSITIVE

    # 8. Reply
    reply = Reply(
        tenant_id=tenant.id,
        review_id=review.id,
        version=1,
        reply_text="Hi John, thank you so much! We are thrilled you loved the avocado toast.",
        status=ReplyStatus.SCHEDULED,
        scheduled_for=now,
        embedding=[0.12, 0.45, 0.78],
    )
    session.add(reply)
    session.commit()
    assert len(review.replies) == 1
    assert review.replies[0].status == ReplyStatus.SCHEDULED

    # 9. Voice Profile & Voice Sample
    vp = VoiceProfile(
        tenant_id=tenant.id,
        location_id=loc.id,
        name="Friendly Neighborhood Cafe",
        tone="warm, cheerful, appreciative",
        emoji_policy=EmojiPolicy.MINIMAL,
        sign_off_phrase="Warmly, The Lakeside Cafe Team",
    )
    session.add(vp)
    session.commit()

    sample = VoiceSample(
        tenant_id=tenant.id,
        voice_profile_id=vp.id,
        sample_review_text="Best cappuccino in town!",
        sample_reply_text="Thanks so much! We take pride in our roast.",
        star_rating=5,
        embedding=[0.05, 0.15, 0.25],
    )
    session.add(sample)
    session.commit()
    assert len(vp.samples) == 1

    # 10. Edit Pair
    edit_pair = EditPair(
        tenant_id=tenant.id,
        review_id=review.id,
        reply_id=reply.id,
        editor_user_id=member_user.id,
        original_reply_text="Original bot draft",
        edited_reply_text="Refined human edit",
        reason="Added personal touch",
    )
    session.add(edit_pair)
    session.commit()
    assert edit_pair.editor.email == "member@omnimeda.com"

    # 11. Banned Phrase
    banned = BannedPhrase(
        tenant_id=tenant.id,
        phrase="as an ai",
        match_type=BannedPhraseMatchType.CONTAINS,
    )
    session.add(banned)
    session.commit()
    assert banned.is_active is True

    # 12. Knowledge Base Entry
    kb = KnowledgeBaseEntry(
        tenant_id=tenant.id,
        location_id=loc.id,
        title="Parking Instructions",
        content="Free 2-hour parking validated in rear garage.",
        category="parking",
        embedding=[0.1, 0.2, 0.3],
    )
    session.add(kb)
    session.commit()
    assert kb.title == "Parking Instructions"

    # 13. Audit Log
    audit = AuditLog(
        tenant_id=tenant.id,
        user_id=admin_user.id,
        action="reply.published",
        entity_type="reply",
        entity_id=str(reply.id),
        details={"status": "published", "destination": "GBP"},
    )
    session.add(audit)
    session.commit()
    assert audit.user is not None
    assert audit.user.full_name == "Alice Admin"

    # 14. Job
    job = Job(
        tenant_id=tenant.id,
        job_type="poll_reviews",
        status=JobStatus.COMPLETED,
        payload={"location_id": str(loc.id)},
        result={"new_reviews_count": 1},
    )
    session.add(job)
    session.commit()
    assert job.status == JobStatus.COMPLETED
