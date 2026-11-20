#!/usr/bin/env python3
"""
ReplyPilot - Production Database Reset & Clean Real Setup
Wipes all mock/synthetic data (Apex Dental, Chai Point, fake reviews)
and initializes the clean production database for IDM Smart Tech.
"""
from __future__ import annotations
import asyncio
import os
import sys
from pathlib import Path

current_dir = Path(__file__).resolve().parent
repo_root = current_dir.parent

for search_path in [
    repo_root / "apps" / "api",
    repo_root / "packages" / "google" / "src",
    repo_root / "packages" / "ai" / "src",
    repo_root,
]:
    if search_path.exists() and str(search_path) not in sys.path:
        sys.path.insert(0, str(search_path))

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from src.core.database import Base
from src.core.auth import UserRole
from src.core.security import hash_password
from src.models.types import EmojiPolicy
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
from src.models.audit_log import AuditLog
from src.models.job import Job

DB_URL = "sqlite+aiosqlite:///./replypilot_dev.db"

async def purge_and_setup_production():
    print("=" * 70)
    print("🧹 WIPING ALL MOCK / SYNTHETIC DATA & INITIALIZING IDM SMART TECH")
    print("=" * 70)

    engine = create_async_engine(DB_URL, echo=False)
    async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session() as session:
        # Step 1: Wipe all tables in order
        print("\n[1/3] Purging all mock data from database...")
        for model in [
            Reply,
            Classification,
            Review,
            EditPair,
            VoiceSample,
            VoiceProfile,
            BannedPhrase,
            KnowledgeBaseEntry,
            Location,
            GoogleConnection,
            Tenant,
            User,
            Agency,
            AuditLog,
            Job,
        ]:
            await session.execute(delete(model))
        await session.commit()
        print("   ✓ All mock reviews, fake tenants, and dummy data permanently purged.")

        # Step 2: Create Real Agency & Admin User
        print("\n[2/3] Initializing real Agency & Owner User...")
        agency = Agency(
            id="10000000-0000-0000-0000-000000000001",
            name="IDM Smart Tech",
            slug="idm-smart-tech",
            settings={"indic_multilingual": True, "auto_pilot": True, "critic_gate": True, "rag_kb": True},
        )
        session.add(agency)

        admin_user = User(
            id="20000000-0000-0000-0000-000000000001",
            agency_id=agency.id,
            email="maruthisaiteja9@gmail.com",
            hashed_password=hash_password("idmsmarttech2026!"),
            full_name="Maruthi Sai Teja",
            role=UserRole.AGENCY_ADMIN,
            is_active=True,
        )
        session.add(admin_user)

        # Step 3: Create Real Production Tenant for IDM Smart Tech
        print("\n[3/3] Setting up real business tenant: IDM Smart Tech...")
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
                "publishing_policy": "auto_all",
                "min_star_auto_reply": 1,
                "human_gating_threshold": 1,
                "delay_window_hours_min": 1.0,
                "delay_window_hours_max": 3.0,
                "active_hours_start": "08:30",
                "active_hours_end": "21:00",
                "daily_reply_cap": 50,
                "burst_limit_10min": 5,
                "kill_switch_active": False,
            },
        )
        session.add(tenant)

        # Real Voice Profile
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
        session.add(voice_profile)

        # Real Knowledge Base Entries
        kb_entries = [
            KnowledgeBaseEntry(
                id="50000000-0000-0000-0000-000000000001",
                tenant_id=tenant.id,
                category="services",
                title="Core Services & Solutions",
                content="IDM Smart Tech provides end-to-end digital solutions: Custom Web Development, Mobile Apps (iOS/Android), SEO & Local Search Optimization, Performance Marketing, Social Media Marketing, and Cloud Solutions.",
            ),
            KnowledgeBaseEntry(
                id="50000000-0000-0000-0000-000000000002",
                tenant_id=tenant.id,
                category="contact",
                title="Business Contact & Support",
                content="Official Support Email: maruthisaiteja9@gmail.com | Business Hours: Monday to Saturday, 9:00 AM to 7:00 PM IST.",
            ),
            KnowledgeBaseEntry(
                id="50000000-0000-0000-0000-000000000003",
                tenant_id=tenant.id,
                category="consultation",
                title="Project Consultations & Inquiries",
                content="Clients can schedule discovery calls and project consultations directly via https://idmsmarttech.com or by emailing the technical team.",
            ),
        ]
        session.add_all(kb_entries)

        # Real Banned Phrases (corporate clichés)
        for phrase in [
            "valued customer",
            "we sincerely appreciate",
            "thank you for taking the time",
            "your feedback is important",
            "rest assured",
            "we strive",
            "do not hesitate to",
        ]:
            session.add(BannedPhrase(
                tenant_id=tenant.id,
                phrase=phrase,
                match_type="contains",
                is_active=True,
            ))

        await session.commit()

    print("\n" + "=" * 70)
    print("🎉 CLEAN SLATE COMPLETED!")
    print(f"   ✓ Primary Agency  : {agency.name}")
    print(f"   ✓ Owner / Admin   : {admin_user.full_name} ({admin_user.email})")
    print(f"   ✓ Business Tenant : {tenant.name} ({tenant.industry})")
    print(f"   ✓ Policy Mode     : {tenant.settings['publishing_policy']} (100% automated)")
    print(f"   ✓ Reviews in DB   : 0 (Ready for live Google sync)")
    print("=" * 70 + "\n")

if __name__ == "__main__":
    asyncio.run(purge_and_setup_production())
