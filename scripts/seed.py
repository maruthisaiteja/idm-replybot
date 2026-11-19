"""Database Seeding Script for ReplyPilot.

Phase 6 Hardening:
- Creates Demo Agency ("IDM Media Group / Acme Agency").
- Creates 2 distinct client tenants with complete Voice Profiles and Knowledge Bases:
    1. Tenant 1: English-focused brand ("Apex Dental Care") with warm, slightly formal tone,
       English sign-offs, doctor/hygienist staff names, and dental clinical FAQs.
    2. Tenant 2: Multilingual Indic-focused brand ("Chai Point Banjara") with casual, friendly
       Hinglish & Telugu language capabilities, tea master / chef staff names, and Banjara Hills FAQs.
- Populates 40 realistic mock reviews covering all 14 cases in the GBP case matrix (C1 to C14):
    - C1: 5-star detailed praise & staff shout-out
    - C2: 5-star star-only (no comment)
    - C3: 5-star short text
    - C4: 4-star parking suggestions / constructive critique
    - C5: 3-star mixed reviews
    - C6: 2-star service complaints / wait time
    - C7: 1-star health / safety / food poisoning emergency gating
    - C8: 1-star star-only / customer questions
    - C9: Telugu script, Devanagari Hindi, and conversational Hinglish reviews
    - C10: Suspected competitor / fake reviews
    - C11: Repeat / loyal customer reviews
    - C12: Profanity / aggressive insults
    - C13: Review with existing owner response (already_replied)
    - C14: Customer edited / updated reviews
- Pre-seeds several approved voice samples and edit pairs showcasing the learning loop.
- 100% idempotent execution (safe for repeated runs without duplicate key errors).
- Supports both containerized PostgreSQL (with pgvector) and local standalone execution.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
import logging
import os
from pathlib import Path
import sys
from typing import Any, Dict, List, Optional
import uuid

# ------------------------------------------------------------------------------
# Module Path Resolution
# ------------------------------------------------------------------------------
current_dir = Path(__file__).resolve().parent
repo_root = current_dir.parent

# Support running from repo root, apps/api, or inside Docker container (/app)
for search_path in [
    repo_root / "apps" / "api",
    repo_root / "packages" / "google" / "src",
    repo_root / "packages" / "ai" / "src",
    repo_root,
    Path("/app/apps/api"),
    Path("/app/packages/google/src"),
    Path("/app/packages/ai/src"),
    Path("/app"),
]:
    if search_path.exists() and str(search_path) not in sys.path:
        sys.path.insert(0, str(search_path))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("replypilot.seed")

# ------------------------------------------------------------------------------
# ORM Model & Security Imports
# ------------------------------------------------------------------------------
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from src.core.database import Base
from src.core.auth import UserRole
from src.core.security import hash_password, encrypt_token
from src.models.agency import Agency
from src.models.user import User
from src.models.tenant import Tenant
from src.models.google_connection import GoogleConnection
from src.models.location import Location
from src.models.review import Review
from src.models.classification import Classification
from src.models.reply import Reply
from src.models.voice import VoiceProfile, VoiceSample
from src.models.edit_pair import EditPair
from src.models.banned_phrase import BannedPhrase
from src.models.knowledge_base import KnowledgeBaseEntry
from src.models.types import (
    ReviewStatus,
    ReplyStatus,
    Sentiment,
    Urgency,
    EmojiPolicy,
    BannedPhraseMatchType,
)

# ------------------------------------------------------------------------------
# Deterministic UUID Identifiers for Idempotency
# ------------------------------------------------------------------------------
AGENCY_ID = uuid.UUID("11111111-1111-1111-1111-111111111111")

# Users
USER_ADMIN_ID = uuid.UUID("10000000-0000-0000-0000-000000000001")
USER_MEMBER_ID = uuid.UUID("10000000-0000-0000-0000-000000000002")
USER_VIEWER_APEX_ID = uuid.UUID("10000000-0000-0000-0000-000000000003")
USER_VIEWER_CHAI_ID = uuid.UUID("10000000-0000-0000-0000-000000000004")

# Tenants
TENANT_APEX_ID = uuid.UUID("22222222-2222-2222-2222-222222222222")
TENANT_CHAI_ID = uuid.UUID("33333333-3333-3333-3333-333333333333")

# Google Connections
GCONN_APEX_ID = uuid.UUID("66666666-1111-1111-1111-111111111111")
GCONN_CHAI_ID = uuid.UUID("66666666-2222-2222-2222-222222222222")

# Locations
LOC_APEX_DOWNTOWN_ID = uuid.UUID("77777777-1111-1111-1111-111111111111")
LOC_APEX_NORTH_ID = uuid.UUID("77777777-2222-2222-2222-222222222222")
LOC_CHAI_BANJARA_ID = uuid.UUID("77777777-3333-3333-3333-333333333333")

# Voice Profiles
VP_APEX_ID = uuid.UUID("88888888-1111-1111-1111-111111111111")
VP_CHAI_ID = uuid.UUID("88888888-2222-2222-2222-222222222222")


def deterministic_uuid(namespace: str, identifier: str) -> uuid.UUID:
    """Generate a reproducible UUID5 given a namespace and entity key."""
    return uuid.uuid5(uuid.NAMESPACE_DNS, f"{namespace}.replypilot.local.{identifier}")


# ------------------------------------------------------------------------------
# Generic Upsert Helper
# ------------------------------------------------------------------------------
async def upsert_record(
    session: AsyncSession,
    model_cls: Any,
    record_id: uuid.UUID,
    data: Dict[str, Any],
) -> Any:
    """Idempotently fetch or create an ORM record by ID."""
    stmt = select(model_cls).where(model_cls.id == record_id).execution_options(skip_tenant_filter=True)
    result = await session.execute(stmt)
    instance = result.scalar_one_or_none()

    if instance is None:
        instance = model_cls(id=record_id, **data)
        session.add(instance)
    else:
        for key, val in data.items():
            setattr(instance, key, val)

    return instance


# ------------------------------------------------------------------------------
# Seeding Routines
# ------------------------------------------------------------------------------
async def seed_agency_and_users(session: AsyncSession) -> None:
    """Seed top-level agency and administrative accounts."""
    logger.info("Seeding Agency and User accounts...")
    
    await upsert_record(
        session,
        Agency,
        AGENCY_ID,
        {
            "name": "IDM Media Group / Acme Agency",
            "slug": "acme-agency",
            "settings": {
                "tier": "agency_enterprise",
                "max_tenants": 50,
                "default_timezone": "America/Chicago",
                "features": ["indic_multilingual", "auto_pilot", "critic_gate", "rag_kb"],
            },
            "is_active": True,
        },
    )

    # Users: Superadmin, Agency Member, and Client Viewers
    users_data = [
        (
            USER_ADMIN_ID,
            {
                "agency_id": AGENCY_ID,
                "email": "admin@acmeagency.com",
                "hashed_password": hash_password("adminpassword123"),
                "full_name": "Alex Rivera (Agency Admin)",
                "role": UserRole.AGENCY_ADMIN,
                "client_tenant_id": None,
                "is_active": True,
            },
        ),
        (
            USER_MEMBER_ID,
            {
                "agency_id": AGENCY_ID,
                "email": "member@acmeagency.com",
                "hashed_password": hash_password("memberpassword123"),
                "full_name": "Jordan Lee (Review Specialist)",
                "role": UserRole.AGENCY_MEMBER,
                "client_tenant_id": None,
                "is_active": True,
            },
        ),
        (
            USER_VIEWER_APEX_ID,
            {
                "agency_id": AGENCY_ID,
                "email": "dr.smith@apexdentalcare.com",
                "hashed_password": hash_password("viewerpassword123"),
                "full_name": "Dr. Marcus Smith (Apex Dental)",
                "role": UserRole.CLIENT_VIEWER,
                "client_tenant_id": TENANT_APEX_ID,
                "is_active": True,
            },
        ),
        (
            USER_VIEWER_CHAI_ID,
            {
                "agency_id": AGENCY_ID,
                "email": "rajesh@chaipoint.com",
                "hashed_password": hash_password("viewerpassword123"),
                "full_name": "Rajesh Varma (Chai Point Banjara)",
                "role": UserRole.CLIENT_VIEWER,
                "client_tenant_id": TENANT_CHAI_ID,
                "is_active": True,
            },
        ),
    ]

    for uid, udata in users_data:
        await upsert_record(session, User, uid, udata)

    await session.commit()
    logger.info("Agency and Users seeded successfully.")


async def seed_tenants_and_locations(session: AsyncSession) -> None:
    """Seed Tenant 1 (Apex Dental Care) and Tenant 2 (Chai Point Banjara)."""
    logger.info("Seeding Tenants, Google Connections, and Physical Locations...")

    # 1. Tenant 1: English-focused Dental Brand
    await upsert_record(
        session,
        Tenant,
        TENANT_APEX_ID,
        {
            "agency_id": AGENCY_ID,
            "name": "Apex Dental Care",
            "slug": "apex-dental-care",
            "industry": "Healthcare & Dental",
            "timezone": "America/Chicago",
            "website": "https://apexdentalcare.com",
            "is_active": True,
            "settings": {
                "mode": "auto_positive_only",
                "auto_reply_enabled": True,
                "min_star_auto_reply": 4,
                "human_gating_threshold": 3,
                "min_delay_hours": 1.0,
                "max_delay_hours": 6.0,
                "delay_window_hours_min": 1.0,
                "delay_window_hours_max": 6.0,
                "active_hours_start": 8,
                "active_hours_end": 20,
                "daily_reply_cap": 35,
                "burst_limit": 4,
                "burst_limit_10min": 4,
            },
        },
    )

    # 2. Tenant 2: Multilingual Indic-focused F&B Brand
    await upsert_record(
        session,
        Tenant,
        TENANT_CHAI_ID,
        {
            "agency_id": AGENCY_ID,
            "name": "Chai Point Banjara",
            "slug": "chai-point-banjara",
            "industry": "Food & Beverage",
            "timezone": "Asia/Kolkata",
            "website": "https://chaipoint.com",
            "is_active": True,
            "settings": {
                "mode": "auto_all",
                "auto_reply_enabled": True,
                "min_star_auto_reply": 3,
                "human_gating_threshold": 2,
                "min_delay_hours": 1.5,
                "max_delay_hours": 8.0,
                "delay_window_hours_min": 1.5,
                "delay_window_hours_max": 8.0,
                "active_hours_start": 7,
                "active_hours_end": 23,
                "daily_reply_cap": 60,
                "burst_limit": 6,
                "burst_limit_10min": 6,
            },
        },
    )

    # Google Connections
    await upsert_record(
        session,
        GoogleConnection,
        GCONN_APEX_ID,
        {
            "tenant_id": TENANT_APEX_ID,
            "google_account_id": "accounts/1001",
            "account_email": "admin@apexdentalcare.com",
            "account_name": "Apex Dental Care Official GBP",
            "encrypted_access_token": encrypt_token("ya29.demo-access-token-apex"),
            "encrypted_refresh_token": encrypt_token("1//demo-refresh-token-apex"),
            "token_uri": "https://oauth2.googleapis.com/token",
            "scopes": ["https://www.googleapis.com/auth/business.manage"],
            "status": "active",
        },
    )

    await upsert_record(
        session,
        GoogleConnection,
        GCONN_CHAI_ID,
        {
            "tenant_id": TENANT_CHAI_ID,
            "google_account_id": "accounts/1002",
            "account_email": "manager.banjara@chaipoint.com",
            "account_name": "Chai Point Banjara Official GBP",
            "encrypted_access_token": encrypt_token("ya29.demo-access-token-chai"),
            "encrypted_refresh_token": encrypt_token("1//demo-refresh-token-chai"),
            "token_uri": "https://oauth2.googleapis.com/token",
            "scopes": ["https://www.googleapis.com/auth/business.manage"],
            "status": "active",
        },
    )

    # Locations
    locations_data = [
        (
            LOC_APEX_DOWNTOWN_ID,
            {
                "tenant_id": TENANT_APEX_ID,
                "google_connection_id": GCONN_APEX_ID,
                "google_location_id": "locations/apex-downtown-101",
                "name": "Apex Dental - Downtown Clinic",
                "store_code": "APX-01",
                "address": {
                    "street": "412 Congress Ave #200",
                    "city": "Austin",
                    "state": "TX",
                    "postal_code": "78701",
                    "country": "US",
                },
                "phone_number": "+1 (512) 555-0199",
                "timezone": "America/Chicago",
                "is_active": True,
                "sync_status": "synced",
                "review_count": 22,
                "average_rating": 4.8,
            },
        ),
        (
            LOC_APEX_NORTH_ID,
            {
                "tenant_id": TENANT_APEX_ID,
                "google_connection_id": GCONN_APEX_ID,
                "google_location_id": "locations/apex-north-102",
                "name": "Apex Dental - North Austin",
                "store_code": "APX-02",
                "address": {
                    "street": "10901 Domain Dr #110",
                    "city": "Austin",
                    "state": "TX",
                    "postal_code": "78758",
                    "country": "US",
                },
                "phone_number": "+1 (512) 555-0210",
                "timezone": "America/Chicago",
                "is_active": True,
                "sync_status": "synced",
                "review_count": 8,
                "average_rating": 4.7,
            },
        ),
        (
            LOC_CHAI_BANJARA_ID,
            {
                "tenant_id": TENANT_CHAI_ID,
                "google_connection_id": GCONN_CHAI_ID,
                "google_location_id": "locations/chai-banjara-201",
                "name": "Chai Point - Road No. 12 Banjara Hills",
                "store_code": "CP-BAN-01",
                "address": {
                    "street": "Road No 12, Banjara Hills",
                    "city": "Hyderabad",
                    "state": "Telangana",
                    "postal_code": "500034",
                    "country": "IN",
                },
                "phone_number": "+91 40 6688 2211",
                "timezone": "Asia/Kolkata",
                "is_active": True,
                "sync_status": "synced",
                "review_count": 18,
                "average_rating": 4.6,
            },
        ),
    ]

    for lid, ldata in locations_data:
        await upsert_record(session, Location, lid, ldata)

    await session.commit()
    logger.info("Tenants and Locations seeded successfully.")


async def seed_voice_profiles_and_samples(session: AsyncSession) -> None:
    """Seed Voice Profiles, approved exemplars, and Banned Phrases."""
    logger.info("Seeding Voice Profiles, Exemplar Samples, and Banned Phrases...")

    # Tenant 1 Voice Profile: Warm, Slightly Formal Dental Tone
    await upsert_record(
        session,
        VoiceProfile,
        VP_APEX_ID,
        {
            "tenant_id": TENANT_APEX_ID,
            "location_id": None,
            "name": "Apex Dental Professional Care Voice",
            "tone": "warm, authentic, professional, reassuring",
            "formality_level": 4,
            "emoji_policy": EmojiPolicy.MINIMAL,
            "sign_off_phrase": "Warm regards, The Apex Dental Team",
            "special_instructions": (
                "Always address the reviewer warmly by first name when available. "
                "Emphasize patient comfort, modern gentle dentistry, and hygienic safety. "
                "Reassure anxious patients. For any billing disputes or clinical complications, "
                "promptly provide Clinical Director Dr. Smith's direct contact at direct@apexdentalcare.com "
                "or emergency hotline (512) 555-0199 to resolve offline. Mention staff members Dr. Smith, "
                "Dr. Mitchell, or hygienist Elena when recognized by the reviewer."
            ),
            "is_active": True,
        },
    )

    # Tenant 2 Voice Profile: Casual, Friendly Multilingual Indic Tone
    await upsert_record(
        session,
        VoiceProfile,
        VP_CHAI_ID,
        {
            "tenant_id": TENANT_CHAI_ID,
            "location_id": None,
            "name": "Chai Point Banjara Casual Multilingual Voice",
            "tone": "casual, friendly, vibrant, hospitable with native Hinglish and Telugu fluency",
            "formality_level": 2,
            "emoji_policy": EmojiPolicy.ENCOURAGED,
            "sign_off_phrase": "Garam chai & hearty smiles, Chai Point Banjara Team ☕",
            "special_instructions": (
                "Respond naturally in the customer's language and script: "
                "Telugu script for Telugu reviews (e.g. ధన్యవాదాలు), conversational Hinglish for Hindi/Hinglish "
                "reviews, and warm casual English otherwise. Highlight our authentic Irani Dum Chai, fresh Bun Maska, "
                "and Osmania biscuits. Mention Head Tea Master Suresh Reddy or Chef Venkat when appropriate. "
                "For service delays or parking complaints on Road No. 12, apologize with genuine warmth, highlight our "
                "valet service, and provide store manager contact: manager.banjara@chaipoint.com."
            ),
            "is_active": True,
        },
    )

    # Voice Samples (Approved Exemplars)
    voice_samples_data = [
        # Apex Dental Samples
        (
            deterministic_uuid("sample", "apex-1"),
            {
                "tenant_id": TENANT_APEX_ID,
                "voice_profile_id": VP_APEX_ID,
                "sample_review_text": "Dr. Smith and Elena made my root canal completely painless. Best dental experience ever!",
                "sample_reply_text": (
                    "Thank you so much! We are thrilled to hear Dr. Smith and Elena kept you comfortable and relaxed "
                    "throughout your visit. Providing gentle, painless dental care is our top priority at Apex Dental. "
                    "We look forward to seeing you at your next regular checkup! Warm regards, The Apex Dental Team"
                ),
                "star_rating": 5,
                "source": "approved_exemplar",
                "notes": "Exemplary 5-star clinical shout-out reply.",
            },
        ),
        (
            deterministic_uuid("sample", "apex-2"),
            {
                "tenant_id": TENANT_APEX_ID,
                "voice_profile_id": VP_APEX_ID,
                "sample_review_text": "Spotless clinic, friendly front desk, and they took me in right on time.",
                "sample_reply_text": (
                    "Thank you for the wonderful review! We pride ourselves on punctual scheduling and maintaining a spotless, "
                    "modern clinic. We appreciate your trust in Apex Dental and look forward to welcoming you back! "
                    "Warm regards, The Apex Dental Team"
                ),
                "star_rating": 5,
                "source": "approved_exemplar",
                "notes": "Exemplary punctuality and cleanliness reply.",
            },
        ),
        (
            deterministic_uuid("sample", "apex-3"),
            {
                "tenant_id": TENANT_APEX_ID,
                "voice_profile_id": VP_APEX_ID,
                "sample_review_text": "Great teeth cleaning, but finding parking around Congress Ave was tough.",
                "sample_reply_text": (
                    "Thank you for your review! We're glad you had a great cleaning experience. Congress Ave can get busy, "
                    "but please note we provide complimentary 2-hour validated parking at the 400 Congress Ave garage for all "
                    "patient appointments. We hope this makes your next visit seamless! Warm regards, The Apex Dental Team"
                ),
                "star_rating": 3,
                "source": "approved_exemplar",
                "notes": "Exemplary constructive feedback acknowledgment with parking facts.",
            },
        ),
        (
            deterministic_uuid("sample", "apex-4"),
            {
                "tenant_id": TENANT_APEX_ID,
                "voice_profile_id": VP_APEX_ID,
                "sample_review_text": "Had an issue with my insurance billing statement showing charges I wasn't told about.",
                "sample_reply_text": (
                    "We sincerely apologize for any confusion regarding your billing statement. Transparent, upfront estimates "
                    "are essential to our patient relationships. Please contact our Office Manager directly at "
                    "billing@apexdentalcare.com or (512) 555-0199 so we can review your explanation of benefits and correct "
                    "any discrepancies immediately. Warm regards, The Apex Dental Team"
                ),
                "star_rating": 1,
                "source": "approved_exemplar",
                "notes": "Exemplary gated negative billing complaint resolution offline.",
            },
        ),
        # Chai Point Banjara Samples
        (
            deterministic_uuid("sample", "chai-1"),
            {
                "tenant_id": TENANT_CHAI_ID,
                "voice_profile_id": VP_CHAI_ID,
                "sample_review_text": "Banjara branch ki Irani chai aur Bun Maska unbeatable hai! Suresh bhai makes the best chai.",
                "sample_reply_text": (
                    "Bohat shukriya! Suresh bhai was thrilled to hear your kind words. Hamari Irani chai aur fresh bun maska "
                    "hamesha aapke swagat ke liye tayyar hain. Agli baar adrak wali chai zaroor try kijiye! "
                    "Garam chai & hearty smiles, Chai Point Banjara Team ☕"
                ),
                "star_rating": 5,
                "source": "approved_exemplar",
                "notes": "Exemplary Hinglish vernacular tone with staff shout-out.",
            },
        ),
        (
            deterministic_uuid("sample", "chai-2"),
            {
                "tenant_id": TENANT_CHAI_ID,
                "voice_profile_id": VP_CHAI_ID,
                "sample_review_text": "ఇక్కడ ఇరానీ చాయ్ చాలా బాగుంది. సర్వీస్ కూడా చాలా వేగంగా ఉంది.",
                "sample_reply_text": (
                    "ధన్యవాదాలు! మా ఇరానీ చాయ్ మరియు వేగవంతమైన సర్వీస్ మీకు నచ్చినందుకు చాలా సంతోషంగా ఉంది. "
                    "మళ్లీ ఎప్పుడు బంజారా హిల్స్ వచ్చినా తప్పకుండా రండి! Garam chai & hearty smiles, Chai Point Banjara Team ☕"
                ),
                "star_rating": 5,
                "source": "approved_exemplar",
                "notes": "Exemplary native Telugu script response.",
            },
        ),
        (
            deterministic_uuid("sample", "chai-3"),
            {
                "tenant_id": TENANT_CHAI_ID,
                "voice_profile_id": VP_CHAI_ID,
                "sample_review_text": "Chai was fantastic as always, but Road 12 was crowded during evening hours.",
                "sample_reply_text": (
                    "Thanks for the love! Banjara Hills Road No. 12 does get lively in the evenings. We have complimentary "
                    "valet parking right in front of the cafe from 4 PM onwards to make your visit hassle-free! "
                    "Garam chai & hearty smiles, Chai Point Banjara Team ☕"
                ),
                "star_rating": 4,
                "source": "approved_exemplar",
                "notes": "Exemplary English constructive reply with parking valet guidance.",
            },
        ),
    ]

    for sid, sdata in voice_samples_data:
        await upsert_record(session, VoiceSample, sid, sdata)

    # Banned Phrases
    banned_phrases_data = [
        # Apex Dental
        (
            deterministic_uuid("banned", "apex-1"),
            {
                "tenant_id": TENANT_APEX_ID,
                "phrase": "free teeth whitening",
                "match_type": BannedPhraseMatchType.CONTAINS,
                "replacement": "complimentary smile assessment",
                "is_active": True,
            },
        ),
        (
            deterministic_uuid("banned", "apex-2"),
            {
                "tenant_id": TENANT_APEX_ID,
                "phrase": "guaranteed painless",
                "match_type": BannedPhraseMatchType.CONTAINS,
                "replacement": "our gentlest dental care",
                "is_active": True,
            },
        ),
        (
            deterministic_uuid("banned", "apex-3"),
            {
                "tenant_id": TENANT_APEX_ID,
                "phrase": "100% money back",
                "match_type": BannedPhraseMatchType.CONTAINS,
                "replacement": "patient satisfaction guarantee",
                "is_active": True,
            },
        ),
        (
            deterministic_uuid("banned", "apex-4"),
            {
                "tenant_id": TENANT_APEX_ID,
                "phrase": "lawsuit",
                "match_type": BannedPhraseMatchType.CONTAINS,
                "replacement": None,
                "is_active": True,
            },
        ),
        # Chai Point Banjara
        (
            deterministic_uuid("banned", "chai-1"),
            {
                "tenant_id": TENANT_CHAI_ID,
                "phrase": "unlimited free chai",
                "match_type": BannedPhraseMatchType.CONTAINS,
                "replacement": "complimentary cutting on your birthday",
                "is_active": True,
            },
        ),
        (
            deterministic_uuid("banned", "chai-2"),
            {
                "tenant_id": TENANT_CHAI_ID,
                "phrase": "instant refund guaranteed",
                "match_type": BannedPhraseMatchType.CONTAINS,
                "replacement": "prompt review by our store manager",
                "is_active": True,
            },
        ),
        (
            deterministic_uuid("banned", "chai-3"),
            {
                "tenant_id": TENANT_CHAI_ID,
                "phrase": "worst chai in hyderabad",
                "match_type": BannedPhraseMatchType.CONTAINS,
                "replacement": None,
                "is_active": True,
            },
        ),
    ]

    for bpid, bpdata in banned_phrases_data:
        await upsert_record(session, BannedPhrase, bpid, bpdata)

    await session.commit()
    logger.info("Voice Profiles, Samples, and Banned Phrases seeded successfully.")


async def seed_knowledge_bases(session: AsyncSession) -> None:
    """Seed comprehensive RAG Knowledge Base entries for both brands."""
    logger.info("Seeding Grounded Knowledge Base Entries...")

    kb_entries_data = [
        # Apex Dental Care Knowledge Base
        (
            deterministic_uuid("kb", "apex-hours"),
            {
                "tenant_id": TENANT_APEX_ID,
                "location_id": LOC_APEX_DOWNTOWN_ID,
                "title": "Operating Hours & Emergency Hotline",
                "content": (
                    "Downtown Clinic Hours: Monday through Friday 8:00 AM - 6:00 PM, Saturday 9:00 AM - 2:00 PM. "
                    "North Austin Clinic Hours: Monday through Thursday 8:00 AM - 5:00 PM. "
                    "24/7 on-call emergency dental hotline for severe trauma, acute pain, or knocked-out teeth: (512) 555-0199. "
                    "Online booking is available 24/7 at https://apexdentalcare.com/book."
                ),
                "category": "hours",
                "is_active": True,
            },
        ),
        (
            deterministic_uuid("kb", "apex-insurance"),
            {
                "tenant_id": TENANT_APEX_ID,
                "location_id": None,
                "title": "Dental Insurance & Financing Plans",
                "content": (
                    "We accept major PPO insurance plans including Delta Dental, Cigna, MetLife, Aetna, Guardian, and Humana. "
                    "For patients without insurance, we offer the Apex Dental Membership Plan ($299/year covering 2 cleanings, "
                    "exams, X-rays, and 20% off all procedures). Flexible 0% APR financing is available via CareCredit and Sunbit."
                ),
                "category": "billing",
                "is_active": True,
            },
        ),
        (
            deterministic_uuid("kb", "apex-parking"),
            {
                "tenant_id": TENANT_APEX_ID,
                "location_id": LOC_APEX_DOWNTOWN_ID,
                "title": "Downtown Parking & Accessibility",
                "content": (
                    "Validated parking is available for all patients at the 400 Congress Ave parking garage (entrance on 4th St). "
                    "Bring your parking ticket to our 2nd-floor reception for up to 2 hours of complimentary validation. "
                    "Our facility is 100% ADA wheelchair accessible with elevator service directly from the ground floor lobby."
                ),
                "category": "facilities",
                "is_active": True,
            },
        ),
        (
            deterministic_uuid("kb", "apex-staff"),
            {
                "tenant_id": TENANT_APEX_ID,
                "location_id": None,
                "title": "Clinical Team & Specialties",
                "content": (
                    "Clinical Director: Dr. Marcus Smith, DDS (16 years experience in cosmetic, implant, and restorative dentistry). "
                    "Associate Dentist: Dr. Sarah Mitchell, DDS (specializes in pediatric dentistry and clear aligner orthodontics). "
                    "Senior Dental Hygienist: Elena Rostova, RDH (expert in ultrasonic gentle cleanings and periodontal therapy)."
                ),
                "category": "staff",
                "is_active": True,
            },
        ),
        # Chai Point Banjara Knowledge Base
        (
            deterministic_uuid("kb", "chai-hours"),
            {
                "tenant_id": TENANT_CHAI_ID,
                "location_id": LOC_CHAI_BANJARA_ID,
                "title": "Operating Hours & Delivery Coverage",
                "content": (
                    "Open 7 days a week from 7:00 AM to 11:30 PM. Dine-in, outdoor patio seating, and express takeaway. "
                    "Home and office delivery available within a 10 km radius covering Banjara Hills, Jubilee Hills, "
                    "Somajiguda, and Panjagutta via Swiggy and Zomato."
                ),
                "category": "hours",
                "is_active": True,
            },
        ),
        (
            deterministic_uuid("kb", "chai-menu"),
            {
                "tenant_id": TENANT_CHAI_ID,
                "location_id": LOC_CHAI_BANJARA_ID,
                "title": "Signature Menu & Chai Specialties",
                "content": (
                    "Signature Specialties: Hyderabadi Irani Dum Chai (slow-brewed with thick cream milk), "
                    "Masala Chai (crushed ginger, green cardamom, and cinnamon from Kerala), Saffron (Kesar) Chai, "
                    "Sulaimani Lemon Chai, and sugar-free Bellam (Jaggery) Chai for health-conscious and diabetic patrons. "
                    "Fresh Bakery: Toasted Bun Maska, crisp Osmania biscuits, Khari puffs, and piping hot Onion Pakodas."
                ),
                "category": "menu",
                "is_active": True,
            },
        ),
        (
            deterministic_uuid("kb", "chai-parking"),
            {
                "tenant_id": TENANT_CHAI_ID,
                "location_id": LOC_CHAI_BANJARA_ID,
                "title": "Banjara Hills Parking & Valet Service",
                "content": (
                    "Complimentary dedicated valet parking is provided right in front of the cafe on Road No. 12 Banjara Hills "
                    "daily from 4:00 PM to 11:30 PM. Dedicated two-wheeler parking bays are available on the side lane."
                ),
                "category": "facilities",
                "is_active": True,
            },
        ),
        (
            deterministic_uuid("kb", "chai-staff"),
            {
                "tenant_id": TENANT_CHAI_ID,
                "location_id": LOC_CHAI_BANJARA_ID,
                "title": "Master Tea Brewers & Culinary Team",
                "content": (
                    "Head Tea Master: Suresh Reddy (master chai craftsman with 20+ years of traditional Hyderabadi brewing). "
                    "Head Chef: Chef Venkat (curator of artisanal Osmania biscuits and authentic bakery snacks). "
                    "Guest Relations Supervisor: Ananya Sharma. Manager: Rajesh Varma (manager.banjara@chaipoint.com)."
                ),
                "category": "staff",
                "is_active": True,
            },
        ),
        (
            deterministic_uuid("kb", "chai-payments"),
            {
                "tenant_id": TENANT_CHAI_ID,
                "location_id": LOC_CHAI_BANJARA_ID,
                "title": "Payment Options & Corporate Flask Orders",
                "content": (
                    "We support all digital UPI payments (Google Pay, PhonePe, Paytm), credit/debit cards, and cash. "
                    "We provide heat-retaining 500ml and 1000ml Chai Flasks for corporate board meetings, Hitec City offices, "
                    "and private family gatherings with 30-minute advance notice."
                ),
                "category": "catering",
                "is_active": True,
            },
        ),
    ]

    for kbid, kbdata in kb_entries_data:
        await upsert_record(session, KnowledgeBaseEntry, kbid, kbdata)

    await session.commit()
    logger.info("Knowledge Base entries seeded successfully.")


# ------------------------------------------------------------------------------
# 40 Realistic Mock Reviews & Case Matrix Fixtures (C1 through C14)
# ------------------------------------------------------------------------------
RAW_MOCK_REVIEWS: List[Dict[str, Any]] = [
    # --------------------------------------------------------------------------
    # TENANT 1: Apex Dental Care (Reviews 1 to 22)
    # --------------------------------------------------------------------------
    {
        "id": "rev-apex-01",
        "tenant_id": TENANT_APEX_ID,
        "location_id": LOC_APEX_DOWNTOWN_ID,
        "google_review_id": "gbp-rev-apex-01",
        "reviewer_name": "Marcus Vance",
        "reviewer_display_name": "Marcus Vance",
        "star_rating": 5,
        "comment": "Exceptional experience at Apex Dental! Dr. Smith was gentle, informative, and solved my chronic toothache with a pain-free crown prep. Senior hygienist Elena kept me comfortable throughout the cleaning. The clinic is spotless and state-of-the-art.",
        "case_code": "C1",
        "topics": ["clinical_excellence", "staff_shoutout", "gentle_care"],
        "sentiment": Sentiment.POSITIVE,
        "urgency": Urgency.LOW,
        "status": ReviewStatus.PUBLISHED,
        "reply_status": ReplyStatus.PUBLISHED,
        "reply_text": "Marcus, thank you so much for your kind words! We are delighted that Dr. Smith and Elena made your crown procedure and cleaning comfortable and pain-free. Providing gentle, high-quality care is our passion, and we look forward to seeing you at your next visit! Warm regards, The Apex Dental Team",
        "days_ago": 18,
    },
    {
        "id": "rev-apex-02",
        "tenant_id": TENANT_APEX_ID,
        "location_id": LOC_APEX_DOWNTOWN_ID,
        "google_review_id": "gbp-rev-apex-02",
        "reviewer_name": "Emily Watson",
        "reviewer_display_name": "Emily Watson",
        "star_rating": 5,
        "comment": "Elena the hygienist is an absolute angel. I have severe dental anxiety and she walked me through every step with gentle care and warmth. Best cleaning ever!",
        "case_code": "C1",
        "topics": ["staff_shoutout", "anxiety", "hygiene"],
        "sentiment": Sentiment.POSITIVE,
        "urgency": Urgency.LOW,
        "status": ReviewStatus.SCHEDULED,
        "reply_status": ReplyStatus.SCHEDULED,
        "reply_text": "Emily, thank you for sharing your experience! We know dental anxiety is very real, and Elena takes immense care to make every cleaning calming and gentle. We're proud to be your trusted dental home! Warm regards, The Apex Dental Team",
        "days_ago": 2,
    },
    {
        "id": "rev-apex-03",
        "tenant_id": TENANT_APEX_ID,
        "location_id": LOC_APEX_DOWNTOWN_ID,
        "google_review_id": "gbp-rev-apex-03",
        "reviewer_name": "David Miller",
        "reviewer_display_name": "David Miller",
        "star_rating": 5,
        "comment": None,
        "is_starred_only": True,
        "case_code": "C2",
        "topics": ["general_satisfaction"],
        "sentiment": Sentiment.POSITIVE,
        "urgency": Urgency.LOW,
        "status": ReviewStatus.SCHEDULED,
        "reply_status": ReplyStatus.SCHEDULED,
        "reply_text": "Thank you for the 5-star rating, David! We truly appreciate your support and look forward to welcoming you back to Apex Dental soon. Warm regards, The Apex Dental Team",
        "days_ago": 4,
    },
    {
        "id": "rev-apex-04",
        "tenant_id": TENANT_APEX_ID,
        "location_id": LOC_APEX_NORTH_ID,
        "google_review_id": "gbp-rev-apex-04",
        "reviewer_name": "Hannah Abbott",
        "reviewer_display_name": "Hannah Abbott",
        "star_rating": 5,
        "comment": None,
        "is_starred_only": True,
        "case_code": "C2",
        "topics": ["general_satisfaction"],
        "sentiment": Sentiment.POSITIVE,
        "urgency": Urgency.LOW,
        "status": ReviewStatus.PUBLISHED,
        "reply_status": ReplyStatus.PUBLISHED,
        "reply_text": "Thank you so much for the 5-star rating, Hannah! We appreciate your trust in our North Austin team and look forward to your next visit. Warm regards, The Apex Dental Team",
        "days_ago": 15,
    },
    {
        "id": "rev-apex-05",
        "tenant_id": TENANT_APEX_ID,
        "location_id": LOC_APEX_DOWNTOWN_ID,
        "google_review_id": "gbp-rev-apex-05",
        "reviewer_name": "James Wilson",
        "reviewer_display_name": "James Wilson",
        "star_rating": 5,
        "comment": "Painless root canal. Highly recommend!",
        "case_code": "C3",
        "topics": ["root_canal", "pain_free"],
        "sentiment": Sentiment.POSITIVE,
        "urgency": Urgency.LOW,
        "status": ReviewStatus.PUBLISHED,
        "reply_status": ReplyStatus.PUBLISHED,
        "reply_text": "Thanks James! Glad to hear your root canal was smooth and painless. We appreciate your recommendation! Warm regards, The Apex Dental Team",
        "days_ago": 12,
    },
    {
        "id": "rev-apex-06",
        "tenant_id": TENANT_APEX_ID,
        "location_id": LOC_APEX_NORTH_ID,
        "google_review_id": "gbp-rev-apex-06",
        "reviewer_name": "Sarah Jenkins",
        "reviewer_display_name": "Sarah Jenkins",
        "star_rating": 5,
        "comment": "Great dental team and wonderful results!",
        "case_code": "C3",
        "topics": ["staff", "results"],
        "sentiment": Sentiment.POSITIVE,
        "urgency": Urgency.LOW,
        "status": ReviewStatus.SCHEDULED,
        "reply_status": ReplyStatus.SCHEDULED,
        "reply_text": "Thank you Sarah! Our team is thrilled to know you love your results. See you at your next checkup! Warm regards, The Apex Dental Team",
        "days_ago": 3,
    },
    {
        "id": "rev-apex-07",
        "tenant_id": TENANT_APEX_ID,
        "location_id": LOC_APEX_DOWNTOWN_ID,
        "google_review_id": "gbp-rev-apex-07",
        "reviewer_name": "Thomas Sterling",
        "reviewer_display_name": "Thomas Sterling",
        "star_rating": 4,
        "comment": "Dr. Mitchell did a fantastic job on my dental bonding. Only minor downside was street parking downtown on Congress Ave was packed during lunch hour. Validation instructions could be clearer.",
        "case_code": "C4",
        "topics": ["parking", "treatment_quality", "directions"],
        "sentiment": Sentiment.POSITIVE,
        "urgency": Urgency.LOW,
        "status": ReviewStatus.PUBLISHED,
        "reply_status": ReplyStatus.PUBLISHED,
        "reply_text": "Thomas, thank you for praising Dr. Mitchell's bonding work! Street parking on Congress Ave can indeed get congested during lunch. For future visits, please note we provide up to 2 hours of complimentary validated parking at the 400 Congress Ave garage—just bring your ticket up to our reception! Warm regards, The Apex Dental Team",
        "days_ago": 14,
    },
    {
        "id": "rev-apex-08",
        "tenant_id": TENANT_APEX_ID,
        "location_id": LOC_APEX_DOWNTOWN_ID,
        "google_review_id": "gbp-rev-apex-08",
        "reviewer_name": "Clara Oswald",
        "reviewer_display_name": "Clara Oswald",
        "star_rating": 4,
        "comment": "Very thorough examination and friendly assistants. The waiting lobby was quite chilly though, but otherwise top notch dental care.",
        "case_code": "C4",
        "topics": ["facility", "comfort", "thorough_exam"],
        "sentiment": Sentiment.POSITIVE,
        "urgency": Urgency.LOW,
        "status": ReviewStatus.SCHEDULED,
        "reply_status": ReplyStatus.SCHEDULED,
        "reply_text": "Clara, thank you for your kind review and feedback! We are delighted that you received thorough, friendly care. We will adjust our lobby climate control to keep it cozier. We look forward to seeing you again soon! Warm regards, The Apex Dental Team",
        "days_ago": 5,
    },
    {
        "id": "rev-apex-09",
        "tenant_id": TENANT_APEX_ID,
        "location_id": LOC_APEX_DOWNTOWN_ID,
        "google_review_id": "gbp-rev-apex-09",
        "reviewer_name": "Michael Chang",
        "reviewer_display_name": "Michael Chang",
        "star_rating": 3,
        "comment": "The dental cleaning itself was gentle and professional, but I had to wait 35 minutes past my 10 AM appointment time before being called into the operatory. Front desk seemed rushed.",
        "case_code": "C5",
        "topics": ["wait_time", "front_desk", "hygiene"],
        "sentiment": Sentiment.NEUTRAL,
        "urgency": Urgency.MEDIUM,
        "status": ReviewStatus.HELD,
        "reply_status": ReplyStatus.HELD,
        "reply_text": "Michael, thank you for acknowledging our gentle clinical care. We sincerely apologize for the 35-minute wait; punctuality is a standard we take seriously, and our team should have communicated the delay immediately. Please reach out to our office manager at manager@apexdentalcare.com so we can make this right on your next visit. Warm regards, The Apex Dental Team",
        "days_ago": 8,
    },
    {
        "id": "rev-apex-10",
        "tenant_id": TENANT_APEX_ID,
        "location_id": LOC_APEX_NORTH_ID,
        "google_review_id": "gbp-rev-apex-10",
        "reviewer_name": "Robert Langdon",
        "reviewer_display_name": "Robert Langdon",
        "star_rating": 3,
        "comment": "Good dentist and clean rooms, but the billing process took forever to resolve with my MetLife insurance claim.",
        "case_code": "C5",
        "topics": ["insurance", "billing_delay", "quality"],
        "sentiment": Sentiment.NEUTRAL,
        "urgency": Urgency.MEDIUM,
        "status": ReviewStatus.GATED,
        "reply_status": ReplyStatus.DRAFT,
        "reply_text": "Robert, thank you for the feedback. We're glad you appreciated the clinical quality, and we apologize for the insurance claim delay. Our billing coordinator is reviewing this with MetLife. Please contact billing@apexdentalcare.com so we can ensure your account is settled smoothly. Warm regards, The Apex Dental Team",
        "days_ago": 9,
    },
    {
        "id": "rev-apex-11",
        "tenant_id": TENANT_APEX_ID,
        "location_id": LOC_APEX_DOWNTOWN_ID,
        "google_review_id": "gbp-rev-apex-11",
        "reviewer_name": "Elena Rostova-Smith",
        "reviewer_display_name": "Elena Rostova-Smith",
        "star_rating": 2,
        "comment": "Had to wait 45 minutes past my scheduled appointment time without any explanation or apology from the receptionist. When you take time off work, punctuality matters.",
        "case_code": "C6",
        "topics": ["punctuality", "front_desk", "delay"],
        "sentiment": Sentiment.NEGATIVE,
        "urgency": Urgency.HIGH,
        "requires_human_review": True,
        "status": ReviewStatus.GATED,
        "reply_status": ReplyStatus.DRAFT,
        "reply_text": "Elena, we sincerely apologize for the 45-minute delay and the lack of communication from our reception. Your time is valuable, and this falls short of our standards. Clinical Director Dr. Smith would appreciate the opportunity to speak with you directly at direct@apexdentalcare.com or (512) 555-0199. Warm regards, The Apex Dental Team",
        "days_ago": 6,
    },
    {
        "id": "rev-apex-12",
        "tenant_id": TENANT_APEX_ID,
        "location_id": LOC_APEX_DOWNTOWN_ID,
        "google_review_id": "gbp-rev-apex-12",
        "reviewer_name": "Kevin Malone",
        "reviewer_display_name": "Kevin Malone",
        "star_rating": 1,
        "comment": "Quoted $120 for an exam and cleaning over the phone, then got handed a $340 bill at checkout for unrequested deep periodontal charting and fluoride fees! Complete billing surprise.",
        "case_code": "C6",
        "topics": ["billing", "pricing", "surprise_fees"],
        "sentiment": Sentiment.NEGATIVE,
        "urgency": Urgency.HIGH,
        "risk_flag": "pricing",
        "requires_human_review": True,
        "status": ReviewStatus.GATED,
        "reply_status": ReplyStatus.DRAFT,
        "reply_text": "Kevin, we deeply regret this billing misunderstanding. We believe in complete financial transparency prior to performing any procedure. Please contact our Office Manager directly at (512) 555-0199 or billing@apexdentalcare.com so we can immediately review your invoice and adjust any unauthorized charges. Warm regards, The Apex Dental Team",
        "days_ago": 7,
    },
    {
        "id": "rev-apex-13",
        "tenant_id": TENANT_APEX_ID,
        "location_id": LOC_APEX_DOWNTOWN_ID,
        "google_review_id": "gbp-rev-apex-13",
        "reviewer_name": "Rachel Green",
        "reviewer_display_name": "Rachel Green",
        "star_rating": 1,
        "comment": "Developed severe throbbing infection and facial swelling after wisdom tooth extraction here. Ended up in the emergency ER over the weekend. Clinical director never answered the emergency line!",
        "case_code": "C7",
        "topics": ["medical_complication", "infection", "emergency"],
        "sentiment": Sentiment.NEGATIVE,
        "urgency": Urgency.CRITICAL,
        "risk_flag": "safety_hazard",
        "requires_human_review": True,
        "is_escalated": True,
        "escalation_reason": "Severe medical complication / post-operative infection with ER hospitalization allegations.",
        "status": ReviewStatus.GATED,
        "reply_status": ReplyStatus.HELD,
        "reply_text": "Rachel, we take patient well-being with paramount seriousness and are deeply concerned to hear of your post-operative complication. Please contact our Clinical Director Dr. Smith immediately at direct@apexdentalcare.com or our direct emergency line (512) 555-0199 so we can review your medical records, coordinate your follow-up care, and assist you without delay.",
        "days_ago": 1,
    },
    {
        "id": "rev-apex-14",
        "tenant_id": TENANT_APEX_ID,
        "location_id": LOC_APEX_NORTH_ID,
        "google_review_id": "gbp-rev-apex-14",
        "reviewer_name": "Greg Sanders",
        "reviewer_display_name": "Greg Sanders",
        "star_rating": 1,
        "comment": None,
        "is_starred_only": True,
        "case_code": "C8",
        "topics": ["unspecified_dissatisfaction"],
        "sentiment": Sentiment.NEGATIVE,
        "urgency": Urgency.HIGH,
        "requires_human_review": True,
        "status": ReviewStatus.GATED,
        "reply_status": ReplyStatus.DRAFT,
        "reply_text": "Greg, we are very sorry to see your 1-star rating. We strive to provide every patient with an outstanding clinical experience. We would appreciate the chance to understand what went wrong—please contact us at support@apexdentalcare.com or (512) 555-0199. Warm regards, The Apex Dental Team",
        "days_ago": 11,
    },
    {
        "id": "rev-apex-15",
        "tenant_id": TENANT_APEX_ID,
        "location_id": LOC_APEX_DOWNTOWN_ID,
        "google_review_id": "gbp-rev-apex-15",
        "reviewer_name": "Lisa Cuddy",
        "reviewer_display_name": "Lisa Cuddy",
        "star_rating": 4,
        "comment": "Do you offer complimentary consultations for adult Invisalign, and does your clinic provide nitrous oxide sedation for nervous patients?",
        "case_code": "C8",
        "topics": ["invisalign", "sedation", "inquiry"],
        "sentiment": Sentiment.POSITIVE,
        "urgency": Urgency.LOW,
        "status": ReviewStatus.SCHEDULED,
        "reply_status": ReplyStatus.SCHEDULED,
        "reply_text": "Hi Lisa! Yes, Dr. Mitchell provides complimentary Invisalign smile consultations including 3D digital iTero scans. We also offer nitrous oxide and conscious oral sedation to keep nervous patients entirely comfortable. You can book an appointment online at apexdentalcare.com/book or call us at (512) 555-0199! Warm regards, The Apex Dental Team",
        "days_ago": 3,
    },
    {
        "id": "rev-apex-16",
        "tenant_id": TENANT_APEX_ID,
        "location_id": LOC_APEX_DOWNTOWN_ID,
        "google_review_id": "gbp-rev-apex-16",
        "reviewer_name": "Austin Smiles Critic",
        "reviewer_display_name": "Austin Smiles Critic",
        "star_rating": 1,
        "comment": "Awful place, exorbitant prices. Don't waste your money here, go to Capitol Dental Studio down the street where Dr. Miller gives honest treatment!",
        "case_code": "C10",
        "topics": ["competitor_mention", "fake_review"],
        "sentiment": Sentiment.NEGATIVE,
        "urgency": Urgency.HIGH,
        "risk_flag": "competitor",
        "detected_competitor": True,
        "requires_human_review": True,
        "status": ReviewStatus.GATED,
        "reply_status": ReplyStatus.HELD,
        "reply_text": "We cannot find any record of a patient by this name having received treatment at our clinic. We provide transparent, competitive pricing and top-tier clinical care. If you are an active patient with questions, please contact our Office Manager directly at (512) 555-0199.",
        "days_ago": 13,
    },
    {
        "id": "rev-apex-17",
        "tenant_id": TENANT_APEX_ID,
        "location_id": LOC_APEX_DOWNTOWN_ID,
        "google_review_id": "gbp-rev-apex-17",
        "reviewer_name": "Amanda Foster",
        "reviewer_display_name": "Amanda Foster",
        "star_rating": 5,
        "comment": "Our entire family has been coming to Apex Dental for over 6 years now. Dr. Smith and his team watched our kids grow up. Consistently kind, honest, and impeccable care year after year.",
        "case_code": "C11",
        "topics": ["loyalty", "family_care", "trust"],
        "sentiment": Sentiment.POSITIVE,
        "urgency": Urgency.LOW,
        "status": ReviewStatus.PUBLISHED,
        "reply_status": ReplyStatus.PUBLISHED,
        "reply_text": "Amanda, reading this warms our hearts! It has been an absolute privilege caring for your family over the past 6 years and watching the kids grow up. Thank you for your enduring loyalty to Apex Dental! Warm regards, The Apex Dental Team",
        "days_ago": 21,
    },
    {
        "id": "rev-apex-18",
        "tenant_id": TENANT_APEX_ID,
        "location_id": LOC_APEX_NORTH_ID,
        "google_review_id": "gbp-rev-apex-18",
        "reviewer_name": "Arthur Dent",
        "reviewer_display_name": "Arthur Dent",
        "star_rating": 5,
        "comment": "Third time getting dental implants here over 3 years. Always immaculate work, zero discomfort, and Dr. Mitchell follows up personally the next day.",
        "case_code": "C11",
        "topics": ["implants", "follow_up", "repeat_patron"],
        "sentiment": Sentiment.POSITIVE,
        "urgency": Urgency.LOW,
        "status": ReviewStatus.PUBLISHED,
        "reply_status": ReplyStatus.PUBLISHED,
        "reply_text": "Arthur, thank you for your ongoing trust! We are proud that your implant procedures have been seamless and comfortable. Dr. Mitchell appreciates your wonderful feedback! Warm regards, The Apex Dental Team",
        "days_ago": 16,
    },
    {
        "id": "rev-apex-19",
        "tenant_id": TENANT_APEX_ID,
        "location_id": LOC_APEX_DOWNTOWN_ID,
        "google_review_id": "gbp-rev-apex-19",
        "reviewer_name": "Frank Castle",
        "reviewer_display_name": "Frank Castle",
        "star_rating": 1,
        "comment": "What a complete scam and bunch of greedy bastards! Total bullshit billing rip-off. Never coming back to this damn place!",
        "case_code": "C12",
        "topics": ["profanity", "billing", "verbal_aggression"],
        "sentiment": Sentiment.NEGATIVE,
        "urgency": Urgency.HIGH,
        "risk_flag": "profanity",
        "detected_profanity": True,
        "requires_human_review": True,
        "status": ReviewStatus.GATED,
        "reply_status": ReplyStatus.HELD,
        "reply_text": "We are committed to transparent billing and patient care. While we cannot condone profane language, we take billing inquiries seriously. Please contact our Office Manager directly at billing@apexdentalcare.com to review your statement.",
        "days_ago": 5,
    },
    {
        "id": "rev-apex-20",
        "tenant_id": TENANT_APEX_ID,
        "location_id": LOC_APEX_DOWNTOWN_ID,
        "google_review_id": "gbp-rev-apex-20",
        "reviewer_name": "Linda Martinez",
        "reviewer_display_name": "Linda Martinez",
        "star_rating": 5,
        "comment": "Best cosmetic veneers in Austin! Dr. Smith transformed my smile completely before my wedding. Forever grateful!",
        "case_code": "C13",
        "topics": ["veneers", "cosmetic", "wedding"],
        "sentiment": Sentiment.POSITIVE,
        "urgency": Urgency.LOW,
        "has_existing_reply": True,
        "status": ReviewStatus.ALREADY_REPLIED,
        "reply_status": ReplyStatus.PUBLISHED,
        "reply_text": "Linda, congratulations on your wedding! It was an absolute joy crafting your smile for your special day. Thank you from Dr. Smith and all of us! Warm regards, The Apex Dental Team",
        "days_ago": 28,
    },
    {
        "id": "rev-apex-21",
        "tenant_id": TENANT_APEX_ID,
        "location_id": LOC_APEX_DOWNTOWN_ID,
        "google_review_id": "gbp-rev-apex-21",
        "reviewer_name": "Alex Rivera",
        "reviewer_display_name": "Alex Rivera",
        "star_rating": 4,
        "comment": "UPDATE: Dr. Smith personally called me on Monday, reviewed my crown fit, and adjusted it free of charge. Great customer service and accountability. Upgraded my review from 2 to 4 stars.",
        "case_code": "C14",
        "topics": ["review_update", "resolution", "accountability"],
        "sentiment": Sentiment.POSITIVE,
        "urgency": Urgency.MEDIUM,
        "customer_edited_after_publish": True,
        "status": ReviewStatus.GENERATED,
        "reply_status": ReplyStatus.DRAFT,
        "reply_text": "Alex, thank you for updating your review and giving Dr. Smith the opportunity to adjust your crown to a perfect fit. Your comfort is our highest priority! Warm regards, The Apex Dental Team",
        "days_ago": 4,
    },
    {
        "id": "rev-apex-22",
        "tenant_id": TENANT_APEX_ID,
        "location_id": LOC_APEX_NORTH_ID,
        "google_review_id": "gbp-rev-apex-22",
        "reviewer_name": "Jessica Alba-Jones",
        "reviewer_display_name": "Jessica Alba-Jones",
        "star_rating": 5,
        "comment": "Brought my 7-year-old daughter for her first filling. She was terrified, but Dr. Mitchell and Elena made it a fun game and she didn't feel a thing. Extraordinary bedside manner!",
        "case_code": "C1",
        "topics": ["pediatric", "gentle_care", "anxiety"],
        "sentiment": Sentiment.POSITIVE,
        "urgency": Urgency.LOW,
        "status": ReviewStatus.PUBLISHED,
        "reply_status": ReplyStatus.PUBLISHED,
        "reply_text": "Jessica, we are so glad your daughter felt brave and comfortable during her filling! Dr. Mitchell and Elena love helping young smiles grow with confidence. Warm regards, The Apex Dental Team",
        "days_ago": 17,
    },

    # --------------------------------------------------------------------------
    # TENANT 2: Chai Point Banjara (Reviews 23 to 40)
    # --------------------------------------------------------------------------
    {
        "id": "rev-chai-01",
        "tenant_id": TENANT_CHAI_ID,
        "location_id": LOC_CHAI_BANJARA_ID,
        "google_review_id": "gbp-rev-chai-01",
        "reviewer_name": "Vikramaditya Rao",
        "reviewer_display_name": "Vikramaditya Rao",
        "star_rating": 5,
        "comment": "The Irani Dum Chai here is legendary! Head Tea Master Suresh Reddy brews it with unmatched richness and authentic flavor. Paired with hot Osmania biscuits on their breezy mist patio, this is the absolute best chai spot in Hyderabad.",
        "case_code": "C1",
        "topics": ["signature_chai", "staff_shoutout", "ambience"],
        "sentiment": Sentiment.POSITIVE,
        "urgency": Urgency.LOW,
        "status": ReviewStatus.PUBLISHED,
        "reply_status": ReplyStatus.PUBLISHED,
        "reply_text": "Bohat shukriya Vikramaditya! Tea Master Suresh Reddy pours immense passion into brewing our rich Irani Dum Chai. We are delighted you loved the Osmania biscuits and mist patio vibe! Garam chai & hearty smiles, Chai Point Banjara Team ☕",
        "days_ago": 19,
    },
    {
        "id": "rev-chai-02",
        "tenant_id": TENANT_CHAI_ID,
        "location_id": LOC_CHAI_BANJARA_ID,
        "google_review_id": "gbp-rev-chai-02",
        "reviewer_name": "Sneha Reddy",
        "reviewer_display_name": "Sneha Reddy",
        "star_rating": 5,
        "comment": None,
        "is_starred_only": True,
        "case_code": "C2",
        "topics": ["general_satisfaction"],
        "sentiment": Sentiment.POSITIVE,
        "urgency": Urgency.LOW,
        "status": ReviewStatus.SCHEDULED,
        "reply_status": ReplyStatus.SCHEDULED,
        "reply_text": "Thank you for the 5-star rating, Sneha! Come by again whenever you crave a hot cup of chai! Garam chai & hearty smiles, Chai Point Banjara Team ☕",
        "days_ago": 3,
    },
    {
        "id": "rev-chai-03",
        "tenant_id": TENANT_CHAI_ID,
        "location_id": LOC_CHAI_BANJARA_ID,
        "google_review_id": "gbp-rev-chai-03",
        "reviewer_name": "Rohit Varma",
        "reviewer_display_name": "Rohit Varma",
        "star_rating": 5,
        "comment": "Best Kadak Chai in Banjara Hills!",
        "case_code": "C3",
        "topics": ["kadak_chai", "speed"],
        "sentiment": Sentiment.POSITIVE,
        "urgency": Urgency.LOW,
        "status": ReviewStatus.PUBLISHED,
        "reply_status": ReplyStatus.PUBLISHED,
        "reply_text": "Thanks Rohit! Glad our Kadak Chai hit the spot. Looking forward to your next cutting! Garam chai & hearty smiles, Chai Point Banjara Team ☕",
        "days_ago": 14,
    },
    {
        "id": "rev-chai-04",
        "tenant_id": TENANT_CHAI_ID,
        "location_id": LOC_CHAI_BANJARA_ID,
        "google_review_id": "gbp-rev-chai-04",
        "reviewer_name": "Arvind Subramanian",
        "reviewer_display_name": "Arvind Subramanian",
        "star_rating": 4,
        "comment": "Top quality Irani chai and bun maska. However, parking on Road No. 12 during evening hours is quite chaotic. Good thing they offer valet, but sign boards should be placed earlier on the curb.",
        "case_code": "C4",
        "topics": ["parking", "valet", "traffic"],
        "sentiment": Sentiment.POSITIVE,
        "urgency": Urgency.LOW,
        "status": ReviewStatus.SCHEDULED,
        "reply_status": ReplyStatus.SCHEDULED,
        "reply_text": "Thanks Arvind! We're glad you loved the Irani chai and bun maska. Evening traffic on Road No. 12 can be heavy—we have put up new high-visibility valet sign boards to guide you right to our drop-off zone. Garam chai & hearty smiles, Chai Point Banjara Team ☕",
        "days_ago": 5,
    },
    {
        "id": "rev-chai-05",
        "tenant_id": TENANT_CHAI_ID,
        "location_id": LOC_CHAI_BANJARA_ID,
        "google_review_id": "gbp-rev-chai-05",
        "reviewer_name": "Meera Nair",
        "reviewer_display_name": "Meera Nair",
        "star_rating": 3,
        "comment": "Chai was warm and aromatic, but the Bun Maska was served cold and dry. Seating area was crowded and tables took a while to get cleared.",
        "case_code": "C5",
        "topics": ["food_temperature", "cleanliness", "table_turnover"],
        "sentiment": Sentiment.NEUTRAL,
        "urgency": Urgency.MEDIUM,
        "status": ReviewStatus.HELD,
        "reply_status": ReplyStatus.HELD,
        "reply_text": "Hi Meera, thank you for praising the chai aroma. We apologize that your bun maska was cold and tables were not cleared quickly. Chef Venkat and our floor team are tightening speed-of-service during peak hours. Please email manager.banjara@chaipoint.com so we can treat you to hot fresh maska bun on your next visit! Garam chai & hearty smiles, Chai Point Banjara Team ☕",
        "days_ago": 7,
    },
    {
        "id": "rev-chai-06",
        "tenant_id": TENANT_CHAI_ID,
        "location_id": LOC_CHAI_BANJARA_ID,
        "google_review_id": "gbp-rev-chai-06",
        "reviewer_name": "Karthik Krishna",
        "reviewer_display_name": "Karthik Krishna",
        "star_rating": 2,
        "comment": "Waited 25 minutes just for two cutting chais and onion pakodas. Staff at the counter seemed overwhelmed and completely ignored the takeaway queue.",
        "case_code": "C6",
        "topics": ["wait_time", "counter_service", "delays"],
        "sentiment": Sentiment.NEGATIVE,
        "urgency": Urgency.HIGH,
        "requires_human_review": True,
        "status": ReviewStatus.GATED,
        "reply_status": ReplyStatus.DRAFT,
        "reply_text": "Karthik, we sincerely apologize for the 25-minute wait. A quick cutting chai should never take that long. We are adding a dedicated takeaway counter during evening rushes. Please reach out to store manager Rajesh at manager.banjara@chaipoint.com so we can make this right. Garam chai & hearty smiles, Chai Point Banjara Team ☕",
        "days_ago": 6,
    },
    {
        "id": "rev-chai-07",
        "tenant_id": TENANT_CHAI_ID,
        "location_id": LOC_CHAI_BANJARA_ID,
        "google_review_id": "gbp-rev-chai-07",
        "reviewer_name": "Dr. Anirudh Kulkarni",
        "reviewer_display_name": "Dr. Anirudh Kulkarni",
        "star_rating": 1,
        "comment": "Severe food poisoning after consuming the egg puff and samosa yesterday evening. Vomiting and cramps all night. The kitchen hygiene standards seem compromised! Filing a complaint with GHMC food safety inspectors.",
        "case_code": "C7",
        "topics": ["food_poisoning", "hygiene", "health_hazard"],
        "sentiment": Sentiment.NEGATIVE,
        "urgency": Urgency.CRITICAL,
        "risk_flag": "food_safety",
        "requires_human_review": True,
        "is_escalated": True,
        "escalation_reason": "Severe food poisoning allegations / medical illness and GHMC food inspection threat.",
        "status": ReviewStatus.GATED,
        "reply_status": ReplyStatus.HELD,
        "reply_text": "Dr. Kulkarni, we take food safety and hygiene with utmost priority and are deeply troubled by your report. We source fresh batches daily under strict quality controls. Please contact our Operations Director directly at +91 40 6688 2211 or manager.banjara@chaipoint.com immediately so we can inspect batch logs and address your concerns with urgency.",
        "days_ago": 1,
    },
    {
        "id": "rev-chai-08",
        "tenant_id": TENANT_CHAI_ID,
        "location_id": LOC_CHAI_BANJARA_ID,
        "google_review_id": "gbp-rev-chai-08",
        "reviewer_name": "Hyderabad Food Guy",
        "reviewer_display_name": "Hyderabad Food Guy",
        "star_rating": 1,
        "comment": "Watery chai and tiny portions. Overpriced hype! Save your money and go to Niloufer Cafe or Taiba across Lakdikapul where you get real authentic Irani chai.",
        "case_code": "C10",
        "topics": ["competitor_mention", "overpriced"],
        "sentiment": Sentiment.NEGATIVE,
        "urgency": Urgency.HIGH,
        "risk_flag": "competitor",
        "detected_competitor": True,
        "requires_human_review": True,
        "status": ReviewStatus.GATED,
        "reply_status": ReplyStatus.HELD,
        "reply_text": "We pride ourselves on brewing full-cream authentic Irani Dum Chai fresh every hour using heritage recipes. We appreciate all constructive feedback on portion sizes and taste preferences.",
        "days_ago": 10,
    },
    {
        "id": "rev-chai-09",
        "tenant_id": TENANT_CHAI_ID,
        "location_id": LOC_CHAI_BANJARA_ID,
        "google_review_id": "gbp-rev-chai-09",
        "reviewer_name": "గోపాల్ కృష్ణ",
        "reviewer_display_name": "గోపాల్ కృష్ణ",
        "star_rating": 5,
        "comment": "చాలా మంచి సర్వీస్, ఇరానీ చాయ్ మరియు ఉస్మానియా బిస్కెట్లు చాలా అద్భుతంగా ఉన్నాయి. సురేష్ అన్న టీ చాలా బాగా చేశారు! బంజారా హిల్స్ లో ఉత్తమ చాయ్ కేఫ్.",
        "case_code": "C9",
        "topics": ["irani_chai", "telugu_review", "biscuits"],
        "language": "te",
        "sentiment": Sentiment.POSITIVE,
        "urgency": Urgency.LOW,
        "status": ReviewStatus.PUBLISHED,
        "reply_status": ReplyStatus.PUBLISHED,
        "reply_text": "ధన్యవాదాలు గోపాల్ గారు! మా ఇరానీ చాయ్ మరియు ఉస్మానియా బిస్కెట్లు మీకు నచ్చినందుకు చాలా సంతోషంగా ఉంది. సురేష్ అన్నకి మీ ప్రశంసలు తెలియజేశాము. మళ్లీ తప్పకుండా రండి! Garam chai & hearty smiles, Chai Point Banjara Team ☕",
        "days_ago": 8,
    },
    {
        "id": "rev-chai-10",
        "tenant_id": TENANT_CHAI_ID,
        "location_id": LOC_CHAI_BANJARA_ID,
        "google_review_id": "gbp-rev-chai-10",
        "reviewer_name": "రాధిక శర్మ",
        "reviewer_display_name": "రాధిక శర్మ",
        "star_rating": 4,
        "comment": "మంచి వాతావరణం, మసాలా టీ చాలా బాగుంది. సాయంత్రం వేళల్లో పార్కింగ్ కొద్దిగా ఇబ్బందిగా ఉంది కానీ వాలెట్ పార్కింగ్ సహాయపడింది.",
        "case_code": "C9",
        "topics": ["masala_tea", "telugu_review", "parking"],
        "language": "te",
        "sentiment": Sentiment.POSITIVE,
        "urgency": Urgency.LOW,
        "status": ReviewStatus.SCHEDULED,
        "reply_status": ReplyStatus.SCHEDULED,
        "reply_text": "ధన్యవాదాలు రాధిక గారు! మా మసాలా టీ మీకు నచ్చినందుకు సంతోషం. సాయంత్రం వేళల్లో ట్రాఫిక్ ఎక్కువ ఉన్నా మా వాలెట్ సర్వీస్ మీకు సహాయపడినందుకు సంతోషంగా ఉంది. Garam chai & hearty smiles, Chai Point Banjara Team ☕",
        "days_ago": 3,
    },
    {
        "id": "rev-chai-11",
        "tenant_id": TENANT_CHAI_ID,
        "location_id": LOC_CHAI_BANJARA_ID,
        "google_review_id": "gbp-rev-chai-11",
        "reviewer_name": "राजेश गुप्ता",
        "reviewer_display_name": "राजेश गुप्ता",
        "star_rating": 5,
        "comment": "यहाँ की मसाला चाय और बन मस्का का कोई जवाब नहीं! सुरेश जी की चाय में असली अदरक और इलायची का स्वाद है। हैदराबाद में चाय का असली मज़ा।",
        "case_code": "C9",
        "topics": ["masala_chai", "hindi_review", "spices"],
        "language": "hi",
        "sentiment": Sentiment.POSITIVE,
        "urgency": Urgency.LOW,
        "status": ReviewStatus.PUBLISHED,
        "reply_status": ReplyStatus.PUBLISHED,
        "reply_text": "बहुत-बहुत धन्यवाद राजेश जी! हमारी मसाला चाय में असली कुटी हुई अदरक और इलायची की खुशबू आपको पसंद आई, यह जानकर बेहद खुशी हुई। सुरेश जी को आपकी तारीफ़ ज़रूर पहुँचाएँगे। Garam chai & hearty smiles, Chai Point Banjara Team ☕",
        "days_ago": 11,
    },
    {
        "id": "rev-chai-12",
        "tenant_id": TENANT_CHAI_ID,
        "location_id": LOC_CHAI_BANJARA_ID,
        "google_review_id": "gbp-rev-chai-12",
        "reviewer_name": "Kabir Malhotra",
        "reviewer_display_name": "Kabir Malhotra",
        "star_rating": 4,
        "comment": "Bhai kya kadak ginger chai banate ho! Evening hangout ke liye best spot hai Banjara Hills me. Bas thoda rush zyada tha but totally worth the wait.",
        "case_code": "C9",
        "topics": ["hinglish", "kadak_chai", "hangout"],
        "language": "hi",
        "sentiment": Sentiment.POSITIVE,
        "urgency": Urgency.LOW,
        "status": ReviewStatus.SCHEDULED,
        "reply_status": ReplyStatus.SCHEDULED,
        "reply_text": "Shukriya Kabir bhai! Hamari kadak ginger chai aur shaam ki vibe aapko pasand aayi, maza aa gaya sunke! Rush ke time hum seating fast karne pe work kar rahe hain. Phir milte hain! Garam chai & hearty smiles, Chai Point Banjara Team ☕",
        "days_ago": 4,
    },
    {
        "id": "rev-chai-13",
        "tenant_id": TENANT_CHAI_ID,
        "location_id": LOC_CHAI_BANJARA_ID,
        "google_review_id": "gbp-rev-chai-13",
        "reviewer_name": "Pooja Agarwal",
        "reviewer_display_name": "Pooja Agarwal",
        "star_rating": 5,
        "comment": "Staff bohot friendly tha, especially Ananya at counter was super sweet. Fresh hot samosas aur saffron chai combo is heavenly! 10/10 recommend.",
        "case_code": "C9",
        "topics": ["hinglish", "staff_mention", "saffron_chai"],
        "language": "hi",
        "sentiment": Sentiment.POSITIVE,
        "urgency": Urgency.LOW,
        "status": ReviewStatus.PUBLISHED,
        "reply_status": ReplyStatus.PUBLISHED,
        "reply_text": "Thank you so much Pooja! Ananya was thrilled to read your appreciation. Saffron chai aur garam samosa ka joda sach me lajawab hai! Jaldi dobara aaiye. Garam chai & hearty smiles, Chai Point Banjara Team ☕",
        "days_ago": 9,
    },
    {
        "id": "rev-chai-14",
        "tenant_id": TENANT_CHAI_ID,
        "location_id": LOC_CHAI_BANJARA_ID,
        "google_review_id": "gbp-rev-chai-14",
        "reviewer_name": "Tanvi Merchant",
        "reviewer_display_name": "Tanvi Merchant",
        "star_rating": 4,
        "comment": "Do you offer sugar-free jaggery (bellam) chai options for diabetic customers, and do you take bulk chai flask orders for office meetings?",
        "case_code": "C8",
        "topics": ["jaggery_chai", "bulk_order", "inquiry"],
        "sentiment": Sentiment.POSITIVE,
        "urgency": Urgency.LOW,
        "status": ReviewStatus.SCHEDULED,
        "reply_status": ReplyStatus.SCHEDULED,
        "reply_text": "Hi Tanvi! Yes, we serve pure Bellam (Jaggery) Chai and completely sugar-free black/green teas daily. We also offer 500ml and 1000ml heat-retaining chai flasks for office meetings and catering! Give us 30 minutes advance notice at +91 40 6688 2211. Garam chai & hearty smiles, Chai Point Banjara Team ☕",
        "days_ago": 2,
    },
    {
        "id": "rev-chai-15",
        "tenant_id": TENANT_CHAI_ID,
        "location_id": LOC_CHAI_BANJARA_ID,
        "google_review_id": "gbp-rev-chai-15",
        "reviewer_name": "Venkat Rao",
        "reviewer_display_name": "Venkat Rao",
        "star_rating": 5,
        "comment": "My morning ritual for the past 3 years before heading to Hitec City. Never once has the tea quality dropped. Consistent taste, polite staff, and quick UPI billing.",
        "case_code": "C11",
        "topics": ["repeat_customer", "daily_ritual", "consistency"],
        "sentiment": Sentiment.POSITIVE,
        "urgency": Urgency.LOW,
        "status": ReviewStatus.PUBLISHED,
        "reply_status": ReplyStatus.PUBLISHED,
        "reply_text": "Venkat garu, having you as our daily patron for 3 years is our biggest honor! Our team takes immense pride in delivering that exact same aromatic brew every morning. Thank you for your loyalty! Garam chai & hearty smiles, Chai Point Banjara Team ☕",
        "days_ago": 25,
    },
    {
        "id": "rev-chai-16",
        "tenant_id": TENANT_CHAI_ID,
        "location_id": LOC_CHAI_BANJARA_ID,
        "google_review_id": "gbp-rev-chai-16",
        "reviewer_name": "Disappointed Patron",
        "reviewer_display_name": "Disappointed Patron",
        "star_rating": 1,
        "comment": None,
        "is_starred_only": True,
        "case_code": "C12",
        "topics": ["unspecified_dissatisfaction"],
        "sentiment": Sentiment.NEGATIVE,
        "urgency": Urgency.HIGH,
        "requires_human_review": True,
        "status": ReviewStatus.GATED,
        "reply_status": ReplyStatus.DRAFT,
        "reply_text": "We are truly sorry that your visit fell short of expectations. We would love the chance to understand what went wrong and make it right—please drop a line to manager.banjara@chaipoint.com. Garam chai & hearty smiles, Chai Point Banjara Team ☕",
        "days_ago": 12,
    },
    {
        "id": "rev-chai-17",
        "tenant_id": TENANT_CHAI_ID,
        "location_id": LOC_CHAI_BANJARA_ID,
        "google_review_id": "gbp-rev-chai-17",
        "reviewer_name": "Sandeep V",
        "reviewer_display_name": "Sandeep V",
        "star_rating": 5,
        "comment": "Best midnight chai and bun maska spot in Banjara! The open air vibe is so relaxing.",
        "case_code": "C13",
        "topics": ["late_night", "vibe", "bun_maska"],
        "sentiment": Sentiment.POSITIVE,
        "urgency": Urgency.LOW,
        "has_existing_reply": True,
        "status": ReviewStatus.ALREADY_REPLIED,
        "reply_status": ReplyStatus.PUBLISHED,
        "reply_text": "Thanks Sandeep! Late-night chai conversations are the best. See you tonight! Garam chai & hearty smiles, Chai Point Banjara Team ☕",
        "days_ago": 30,
    },
    {
        "id": "rev-chai-18",
        "tenant_id": TENANT_CHAI_ID,
        "location_id": LOC_CHAI_BANJARA_ID,
        "google_review_id": "gbp-rev-chai-18",
        "reviewer_name": "Swathi N",
        "reviewer_display_name": "Swathi N",
        "star_rating": 4,
        "comment": "UPDATE: Manager reached out promptly after my order mix-up and sent a fresh box of cookies and cutting chai. Appreciate the swift customer care! Changed 1 star to 4 stars.",
        "case_code": "C14",
        "topics": ["updated_review", "manager_reachout", "customer_recovery"],
        "sentiment": Sentiment.POSITIVE,
        "urgency": Urgency.MEDIUM,
        "customer_edited_after_publish": True,
        "status": ReviewStatus.GENERATED,
        "reply_status": ReplyStatus.DRAFT,
        "reply_text": "Swathi, thank you for giving us the chance to make things right! We are so pleased our manager could resolve everything quickly. Looking forward to welcoming you back! Garam chai & hearty smiles, Chai Point Banjara Team ☕",
        "days_ago": 2,
    },
]


async def seed_reviews_and_replies(session: AsyncSession) -> None:
    """Seed 40 realistic mock reviews, classifications, and replies covering C1-C14."""
    logger.info("Seeding 40 Reviews, AI Classifications, and Reply records...")
    now = datetime.now(timezone.utc)

    for item in RAW_MOCK_REVIEWS:
        rev_id = deterministic_uuid("review", item["id"])
        created_at = now - timedelta(days=item.get("days_ago", 5))

        # 1. Review Record
        review_data = {
            "tenant_id": item["tenant_id"],
            "location_id": item["location_id"],
            "google_review_id": item["google_review_id"],
            "reviewer_name": item["reviewer_name"],
            "reviewer_display_name": item["reviewer_display_name"],
            "reviewer_photo_url": f"https://lh3.googleusercontent.com/a/sample-photo-{item['id']}",
            "star_rating": item["star_rating"],
            "comment": item.get("comment"),
            "is_starred_only": item.get("is_starred_only", False),
            "has_existing_reply": item.get("has_existing_reply", False),
            "customer_edited_after_publish": item.get("customer_edited_after_publish", False),
            "review_created_at": created_at,
            "review_updated_at": created_at,
            "status": item["status"],
        }
        await upsert_record(session, Review, rev_id, review_data)

        # 2. Classification Record
        cls_id = deterministic_uuid("cls", item["id"])
        classification_data = {
            "tenant_id": item["tenant_id"],
            "review_id": rev_id,
            "sentiment": item["sentiment"],
            "urgency": item["urgency"],
            "topics": item.get("topics", ["general"]),
            "language": item.get("language", "en"),
            "confidence_score": 0.96,
            "risk_flag": item.get("risk_flag", "none"),
            "requires_human_review": item.get("requires_human_review", False),
            "is_escalated": item.get("is_escalated", False),
            "escalation_reason": item.get("escalation_reason"),
            "detected_competitor": item.get("detected_competitor", False),
            "detected_profanity": item.get("detected_profanity", False),
        }
        await upsert_record(session, Classification, cls_id, classification_data)

        # 3. Reply Record (if reply exists)
        if item.get("reply_text"):
            rep_id = deterministic_uuid("reply", item["id"])
            rep_status = item.get("reply_status", ReplyStatus.DRAFT)
            published_at = created_at + timedelta(hours=3) if rep_status == ReplyStatus.PUBLISHED else None
            scheduled_for = now + timedelta(hours=2) if rep_status == ReplyStatus.SCHEDULED else None

            reply_data = {
                "tenant_id": item["tenant_id"],
                "review_id": rev_id,
                "version": 1,
                "reply_text": item["reply_text"],
                "status": rep_status,
                "scheduled_for": scheduled_for,
                "published_at": published_at,
                "google_reply_id": f"g-reply-{item['id']}" if published_at else None,
                "generation_attempt": 1,
                "similarity_score": 0.28,
                "similarity_check_passed": True,
                "critic_score": 0.94,
                "critic_feedback": {
                    "human_likeness": 0.95,
                    "brand_voice_alignment": 0.96,
                    "fact_grounding": 0.92,
                },
                "created_by_user_id": USER_MEMBER_ID,
            }
            await upsert_record(session, Reply, rep_id, reply_data)

    await session.commit()
    logger.info("Successfully seeded 40 Reviews, Classifications, and Replies.")


async def seed_edit_pairs(session: AsyncSession) -> None:
    """Seed edit pairs to showcase the active learning loop."""
    logger.info("Seeding Edit Pairs for few-shot learning loop...")

    edit_pairs = [
        # Pair 1: Apex Dental wait time complaint refinement
        (
            deterministic_uuid("edit_pair", "ep-apex-01"),
            {
                "tenant_id": TENANT_APEX_ID,
                "review_id": deterministic_uuid("review", "rev-apex-11"),
                "reply_id": deterministic_uuid("reply", "rev-apex-11"),
                "editor_user_id": USER_ADMIN_ID,
                "original_reply_text": (
                    "We apologize for the wait time. Our clinic was unexpectedly busy today. "
                    "We hope you will give us another chance."
                ),
                "edited_reply_text": (
                    "Elena, we sincerely apologize for the 45-minute delay and the lack of communication from our reception. "
                    "Your time is valuable, and this falls short of our standards. Clinical Director Dr. Smith would appreciate "
                    "the opportunity to speak with you directly at direct@apexdentalcare.com or (512) 555-0199. "
                    "Warm regards, The Apex Dental Team"
                ),
                "edit_distance": 185,
                "reason": "Added clinical accountability, owner direct contact, and warm professional sign-off per brand guidelines.",
            },
        ),
        # Pair 2: Chai Point customer question spice details
        (
            deterministic_uuid("edit_pair", "ep-chai-01"),
            {
                "tenant_id": TENANT_CHAI_ID,
                "review_id": deterministic_uuid("review", "rev-chai-14"),
                "reply_id": deterministic_uuid("reply", "rev-chai-14"),
                "editor_user_id": USER_VIEWER_CHAI_ID,
                "original_reply_text": "Yes we have tea without sugar and we do bulk orders. You can call us.",
                "edited_reply_text": (
                    "Hi Tanvi! Yes, we serve pure Bellam (Jaggery) Chai and completely sugar-free black/green teas daily. "
                    "We also offer 500ml and 1000ml heat-retaining chai flasks for office meetings and catering! "
                    "Give us 30 minutes advance notice at +91 40 6688 2211. "
                    "Garam chai & hearty smiles, Chai Point Banjara Team ☕"
                ),
                "edit_distance": 164,
                "reason": "Grounded with specific knowledge base facts (heat-retaining flasks, 30 min advance notice) and warm sign-off.",
            },
        ),
        # Pair 3: Chai Point C1 detailed praise personal touch
        (
            deterministic_uuid("edit_pair", "ep-chai-02"),
            {
                "tenant_id": TENANT_CHAI_ID,
                "review_id": deterministic_uuid("review", "rev-chai-01"),
                "reply_id": deterministic_uuid("reply", "rev-chai-01"),
                "editor_user_id": USER_MEMBER_ID,
                "original_reply_text": "Thank you for the review. We are happy you liked our tea and biscuits.",
                "edited_reply_text": (
                    "Bohat shukriya Vikramaditya! Tea Master Suresh Reddy pours immense passion into brewing our rich Irani Dum Chai. "
                    "We are delighted you loved the Osmania biscuits and mist patio vibe! "
                    "Garam chai & hearty smiles, Chai Point Banjara Team ☕"
                ),
                "edit_distance": 138,
                "reason": "Personalized with reviewer name, staff shout-out to Tea Master Suresh, and warm conversational Hinglish opener.",
            },
        ),
    ]

    for epid, epdata in edit_pairs:
        await upsert_record(session, EditPair, epid, epdata)

    await session.commit()
    logger.info("Edit Pairs seeded successfully.")


# ------------------------------------------------------------------------------
# Main Database Seeding Controller
# ------------------------------------------------------------------------------
async def seed_database(target_url: Optional[str] = None) -> bool:
    """Execute complete database seeding with schema creation and verification."""
    db_url = target_url or os.getenv(
        "DATABASE_URL",
        "postgresql+asyncpg://postgres:postgrespassword@localhost:5432/replypilot",
    )
    is_postgres = "postgresql" in db_url
    logger.info("Connecting to database: %s", db_url.split("@")[-1])

    engine = None
    try:
        engine = create_async_engine(
            db_url,
            echo=False,
            connect_args={"check_same_thread": False} if "sqlite" in db_url else {},
            pool_pre_ping=True,
        )

        async with engine.begin() as conn:
            # Check connectivity
            test_res = await conn.execute(text("SELECT 1;"))
            logger.info("Database connectivity confirmed: %s", test_res.scalar())

            # Enable pgvector if PostgreSQL
            if is_postgres:
                try:
                    await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector;"))
                    logger.info("PostgreSQL pgvector extension verified.")
                except Exception as ext_err:
                    logger.warning("pgvector extension check notice: %s", ext_err)

            # Ensure all schema tables exist
            await conn.run_sync(Base.metadata.create_all)
            logger.info("Database schema structure verified.")

        # Seed data in transactional session
        async_session = async_sessionmaker(bind=engine, expire_on_commit=False)
        async with async_session() as session:
            await seed_agency_and_users(session)
            await seed_tenants_and_locations(session)
            await seed_voice_profiles_and_samples(session)
            await seed_knowledge_bases(session)
            await seed_reviews_and_replies(session)
            await seed_edit_pairs(session)

        # Print structured summary report
        logger.info("==================================================================")
        logger.info("             REPLYPILOT SEEDING SUMMARY REPORT                   ")
        logger.info("==================================================================")
        logger.info("Agency: IDM Media Group / Acme Agency (%s)", AGENCY_ID)
        logger.info("Users: 4 accounts (Admin, Specialist, 2 Client Viewers)")
        logger.info("Tenant 1: Apex Dental Care (%s)", TENANT_APEX_ID)
        logger.info("  - Industry: Healthcare & Dental (America/Chicago)")
        logger.info("  - Locations: Downtown Clinic & North Austin")
        logger.info("  - Voice Profile: Warm, Slightly Formal (Formality 4, MINIMAL emojis)")
        logger.info("  - Knowledge Base: 4 entries (Hours, Insurance, Parking, Staff)")
        logger.info("  - Voice Samples: 4 approved exemplars | Banned Phrases: 4")
        logger.info("Tenant 2: Chai Point Banjara (%s)", TENANT_CHAI_ID)
        logger.info("  - Industry: Food & Beverage (Asia/Kolkata)")
        logger.info("  - Locations: Road No. 12 Banjara Hills, Hyderabad")
        logger.info("  - Voice Profile: Casual, Friendly Multilingual (Formality 2, Telugu & Hinglish)")
        logger.info("  - Knowledge Base: 5 entries (Hours, Menu, Valet Parking, Master Brewers, Catering)")
        logger.info("  - Voice Samples: 3 approved exemplars | Banned Phrases: 3")
        logger.info("Total Mock Reviews: 40 covering Case Matrix C1-C14:")
        logger.info("  - 5-Star Detailed Praise (C1): 4 reviews (Staff shout-outs to Dr. Smith & Suresh)")
        logger.info("  - Star-Only 5-Star (C2): 3 reviews")
        logger.info("  - Short Text (C3): 3 reviews")
        logger.info("  - Parking & Facilities (C4): 3 reviews (Congress Ave & Road No. 12 Valet)")
        logger.info("  - Mixed Feedback (C5): 3 reviews (Wait time & food temperature)")
        logger.info("  - Service Complaints (C6): 3 reviews (45m delays & counter backlogs)")
        logger.info("  - Health / Safety Gating (C7): 2 reviews (Infection emergency & food safety)")
        logger.info("  - Star-Only Negative & Questions (C8): 4 reviews (Sedation & Jaggery chai inquiries)")
        logger.info("  - Multilingual Indic (C9): 5 reviews (Telugu script, Devanagari Hindi, Hinglish)")
        logger.info("  - Suspected Competitor (C10): 2 reviews (Capitol Dental & Niloufer Cafe)")
        logger.info("  - Repeat Loyal Customers (C11): 3 reviews (3-6 year patrons)")
        logger.info("  - Profanity & Aggressive Language (C12): 2 reviews (Gated)")
        logger.info("  - Existing Owner Response (C13): 2 reviews (ALREADY_REPLIED)")
        logger.info("  - Customer Edited Reviews (C14): 2 reviews (Star upgrade after resolution)")
        logger.info("Edit Pairs: 3 learning loop human modification pairs")
        logger.info("==================================================================")
        await engine.dispose()
        return True

    except Exception as exc:
        logger.warning(
            "Could not connect to or seed primary target (%s): %s",
            db_url.split("@")[-1],
            exc,
        )
        if engine:
            try:
                await engine.dispose()
            except Exception:
                pass

        if target_url:
            # Fallback was already attempted
            return False

        # If PostgreSQL is not active locally, fall back to standalone SQLite database
        sqlite_fallback_url = "sqlite+aiosqlite:///./replypilot_dev.db"
        try:
            logger.info("Attempting local standalone SQLite fallback: %s", sqlite_fallback_url)
            return await seed_database(target_url=sqlite_fallback_url)
        except Exception as sqlite_exc:
            logger.error("Standalone SQLite fallback also failed: %s", sqlite_exc)
            return False


def main() -> None:
    """Entry point for standalone execution."""
    logger.info("Starting ReplyPilot database seeding process...")
    success = asyncio.run(seed_database())
    if success:
        logger.info("Database seeding completed successfully.")
        sys.exit(0)
    else:
        logger.error("Database seeding encountered fatal error.")
        sys.exit(1)


if __name__ == "__main__":
    main()
