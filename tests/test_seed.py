"""Tests for Database Seeding Script (scripts/seed.py)."""
import os
from pathlib import Path
import pytest
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from scripts.seed import (
    seed_database,
    AGENCY_ID,
    TENANT_APEX_ID,
    TENANT_CHAI_ID,
    LOC_APEX_DOWNTOWN_ID,
    LOC_CHAI_BANJARA_ID,
    RAW_MOCK_REVIEWS,
)
from src.models.agency import Agency
from src.models.tenant import Tenant
from src.models.location import Location
from src.models.voice import VoiceProfile, VoiceSample
from src.models.knowledge_base import KnowledgeBaseEntry
from src.models.banned_phrase import BannedPhrase
from src.models.review import Review
from src.models.classification import Classification
from src.models.reply import Reply
from src.models.edit_pair import EditPair
from src.models.user import User


@pytest.mark.asyncio
async def test_seed_database_execution_and_idempotency(tmp_path: Path):
    """Verify that seed_database seeds all models and can run repeatedly without error."""
    test_db_file = tmp_path / "test_seed.db"
    test_db_url = f"sqlite+aiosqlite:///{test_db_file}"

    # First execution
    success_first = await seed_database(target_url=test_db_url)
    assert success_first is True, "First seed execution must succeed"

    # Verify counts
    engine = create_async_engine(test_db_url, echo=False)
    async_session = async_sessionmaker(bind=engine, expire_on_commit=False)

    async with async_session() as session:
        # Agency
        agencies = (await session.execute(select(Agency).execution_options(skip_tenant_filter=True))).scalars().all()
        assert len(agencies) == 1
        assert agencies[0].id == AGENCY_ID

        # Users
        users = (await session.execute(select(User).execution_options(skip_tenant_filter=True))).scalars().all()
        assert len(users) == 4

        # Tenants (2 distinct tenants)
        tenants = (await session.execute(select(Tenant).execution_options(skip_tenant_filter=True))).scalars().all()
        assert len(tenants) == 2
        tenant_ids = {t.id for t in tenants}
        assert TENANT_APEX_ID in tenant_ids
        assert TENANT_CHAI_ID in tenant_ids

        # Locations (3 locations)
        locations = (await session.execute(select(Location).execution_options(skip_tenant_filter=True))).scalars().all()
        assert len(locations) == 3

        # Voice Profiles (2 profiles)
        vps = (await session.execute(select(VoiceProfile).execution_options(skip_tenant_filter=True))).scalars().all()
        assert len(vps) == 2

        # Voice Samples (7 samples)
        samples = (await session.execute(select(VoiceSample).execution_options(skip_tenant_filter=True))).scalars().all()
        assert len(samples) == 7

        # Knowledge Base entries (9 entries)
        kb_entries = (await session.execute(select(KnowledgeBaseEntry).execution_options(skip_tenant_filter=True))).scalars().all()
        assert len(kb_entries) == 9

        # Banned Phrases (7 phrases)
        banned = (await session.execute(select(BannedPhrase).execution_options(skip_tenant_filter=True))).scalars().all()
        assert len(banned) == 7

        # Reviews (40 mock reviews)
        reviews = (await session.execute(select(Review).execution_options(skip_tenant_filter=True))).scalars().all()
        assert len(reviews) == 40

        # Classifications (40 classifications)
        classifications = (await session.execute(select(Classification).execution_options(skip_tenant_filter=True))).scalars().all()
        assert len(classifications) == 40

        # Replies (40 replies)
        replies = (await session.execute(select(Reply).execution_options(skip_tenant_filter=True))).scalars().all()
        assert len(replies) == 40

        # Edit Pairs (3 pairs)
        edit_pairs = (await session.execute(select(EditPair).execution_options(skip_tenant_filter=True))).scalars().all()
        assert len(edit_pairs) == 3

    await engine.dispose()

    # Second execution (must be 100% idempotent without unique constraint or duplicate errors)
    success_second = await seed_database(target_url=test_db_url)
    assert success_second is True, "Second seed execution must succeed idempotently"

    # Verify counts did not double
    engine2 = create_async_engine(test_db_url, echo=False)
    async_session2 = async_sessionmaker(bind=engine2, expire_on_commit=False)

    async with async_session2() as session2:
        reviews_second = (await session2.execute(select(Review).execution_options(skip_tenant_filter=True))).scalars().all()
        assert len(reviews_second) == 40, "Row count must remain 40 after second run"

    await engine2.dispose()


def test_seed_fixtures_cover_all_cases():
    """Verify that RAW_MOCK_REVIEWS cover all 14 cases (C1 through C14)."""
    assert len(RAW_MOCK_REVIEWS) == 40, "Must have exactly 40 seed reviews"
    cases = {item["case_code"] for item in RAW_MOCK_REVIEWS}
    for c_num in range(1, 15):
        expected_code = f"C{c_num}"
        assert expected_code in cases, f"Case code {expected_code} must be covered in mock reviews"

    # Verify multilingual Indic reviews are included
    languages = {item.get("language") for item in RAW_MOCK_REVIEWS}
    assert "te" in languages, "Telugu script reviews must be present"
    assert "hi" in languages, "Hindi/Hinglish reviews must be present"
