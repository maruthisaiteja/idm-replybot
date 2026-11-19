"""Initial schema with multi-tenant models, vector columns, and RLS hooks

Revision ID: 0001_initial_schema
Revises: 
Create Date: 2026-11-19 12:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from src.models.base import GUID
from src.models.types import VectorType

# revision identifiers, used by Alembic.
revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    bind = op.get_bind()
    is_postgres = bind.dialect.name == "postgresql"

    # Enable pgvector and uuid extensions if on PostgreSQL
    if is_postgres:
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")
        op.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"')

    # 1. agencies
    op.create_table(
        "agencies",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("slug", sa.String(100), nullable=False),
        sa.Column("settings", sa.JSON(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_agencies_slug", "agencies", ["slug"], unique=True)

    # 2. tenants
    op.create_table(
        "tenants",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("agency_id", GUID(), sa.ForeignKey("agencies.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("slug", sa.String(100), nullable=False),
        sa.Column("industry", sa.String(100), nullable=True),
        sa.Column("timezone", sa.String(50), server_default="UTC", nullable=False),
        sa.Column("website", sa.String(255), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("settings", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_tenants_agency_id", "tenants", ["agency_id"])
    op.create_index("ix_tenants_slug", "tenants", ["slug"])

    # 3. users
    op.create_table(
        "users",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("agency_id", GUID(), sa.ForeignKey("agencies.id", ondelete="CASCADE"), nullable=True),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("role", sa.String(50), server_default="agency_member", nullable=False),
        sa.Column("client_tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="SET NULL"), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_index("ix_users_agency_id", "users", ["agency_id"])
    op.create_index("ix_users_client_tenant_id", "users", ["client_tenant_id"])

    # 4. google_connections
    op.create_table(
        "google_connections",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("google_account_id", sa.String(100), nullable=False),
        sa.Column("account_email", sa.String(255), nullable=False),
        sa.Column("account_name", sa.String(255), nullable=True),
        sa.Column("encrypted_access_token", sa.Text(), nullable=False),
        sa.Column("encrypted_refresh_token", sa.Text(), nullable=False),
        sa.Column("token_uri", sa.String(255), nullable=False),
        sa.Column("scopes", sa.JSON(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(50), server_default="active", nullable=False),
        sa.Column("last_refreshed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_google_connections_tenant_id", "google_connections", ["tenant_id"])
    op.create_index("ix_google_connections_account_id", "google_connections", ["google_account_id"])

    # 5. locations
    op.create_table(
        "locations",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("google_connection_id", GUID(), sa.ForeignKey("google_connections.id", ondelete="CASCADE"), nullable=False),
        sa.Column("google_location_id", sa.String(255), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("store_code", sa.String(100), nullable=True),
        sa.Column("address", sa.JSON(), nullable=False),
        sa.Column("phone_number", sa.String(50), nullable=True),
        sa.Column("timezone", sa.String(50), server_default="UTC", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("sync_status", sa.String(50), server_default="synced", nullable=False),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("average_rating", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_locations_tenant_id", "locations", ["tenant_id"])
    op.create_index("ix_locations_google_connection_id", "locations", ["google_connection_id"])
    op.create_index("ix_locations_google_location_id", "locations", ["google_location_id"])

    # 6. reviews
    op.create_table(
        "reviews",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("location_id", GUID(), sa.ForeignKey("locations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("google_review_id", sa.String(255), nullable=False),
        sa.Column("reviewer_name", sa.String(255), nullable=False),
        sa.Column("reviewer_display_name", sa.String(255), nullable=False),
        sa.Column("reviewer_photo_url", sa.String(500), nullable=True),
        sa.Column("star_rating", sa.Integer(), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("is_starred_only", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("has_existing_reply", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("customer_edited_after_publish", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("review_created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("review_updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(50), server_default="new", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("location_id", "google_review_id", name="uq_location_google_review_id"),
    )
    op.create_index("ix_reviews_tenant_id", "reviews", ["tenant_id"])
    op.create_index("ix_reviews_location_id", "reviews", ["location_id"])
    op.create_index("ix_reviews_google_review_id", "reviews", ["google_review_id"])
    op.create_index("ix_reviews_star_rating", "reviews", ["star_rating"])
    op.create_index("ix_reviews_status", "reviews", ["status"])

    # 7. classifications
    op.create_table(
        "classifications",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("review_id", GUID(), sa.ForeignKey("reviews.id", ondelete="CASCADE"), unique=True, nullable=False),
        sa.Column("sentiment", sa.String(50), nullable=False),
        sa.Column("urgency", sa.String(50), nullable=False),
        sa.Column("topics", sa.JSON(), nullable=False),
        sa.Column("language", sa.String(10), server_default="en", nullable=False),
        sa.Column("confidence_score", sa.Float(), server_default="1.0", nullable=False),
        sa.Column("requires_human_review", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("is_escalated", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("escalation_reason", sa.String(500), nullable=True),
        sa.Column("detected_competitor", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("detected_profanity", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_classifications_tenant_id", "classifications", ["tenant_id"])
    op.create_index("ix_classifications_review_id", "classifications", ["review_id"])

    # 8. replies
    op.create_table(
        "replies",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("review_id", GUID(), sa.ForeignKey("reviews.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("reply_text", sa.Text(), nullable=False),
        sa.Column("status", sa.String(50), server_default="draft", nullable=False),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("google_reply_id", sa.String(255), nullable=True),
        sa.Column("generation_attempt", sa.Integer(), server_default="1", nullable=False),
        sa.Column("similarity_score", sa.Float(), nullable=True),
        sa.Column("similarity_check_passed", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("critic_score", sa.Float(), nullable=True),
        sa.Column("critic_feedback", sa.JSON(), nullable=True),
        sa.Column("created_by_user_id", GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("embedding", VectorType(1536), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_replies_tenant_id", "replies", ["tenant_id"])
    op.create_index("ix_replies_review_id", "replies", ["review_id"])
    op.create_index("ix_replies_status", "replies", ["status"])
    op.create_index("ix_replies_scheduled_for", "replies", ["scheduled_for"])

    # 9. voice_profiles
    op.create_table(
        "voice_profiles",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("location_id", GUID(), sa.ForeignKey("locations.id", ondelete="CASCADE"), nullable=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("tone", sa.String(255), nullable=False),
        sa.Column("formality_level", sa.Integer(), server_default="3", nullable=False),
        sa.Column("emoji_policy", sa.String(50), server_default="minimal", nullable=False),
        sa.Column("sign_off_phrase", sa.String(255), nullable=True),
        sa.Column("special_instructions", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_voice_profiles_tenant_id", "voice_profiles", ["tenant_id"])
    op.create_index("ix_voice_profiles_location_id", "voice_profiles", ["location_id"])

    # 10. voice_samples
    op.create_table(
        "voice_samples",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("voice_profile_id", GUID(), sa.ForeignKey("voice_profiles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sample_review_text", sa.Text(), nullable=False),
        sa.Column("sample_reply_text", sa.Text(), nullable=False),
        sa.Column("star_rating", sa.Integer(), server_default="5", nullable=False),
        sa.Column("source", sa.String(50), server_default="manual", nullable=True),
        sa.Column("notes", sa.String(255), nullable=True),
        sa.Column("embedding", VectorType(1536), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_voice_samples_tenant_id", "voice_samples", ["tenant_id"])
    op.create_index("ix_voice_samples_profile_id", "voice_samples", ["voice_profile_id"])

    # 11. edit_pairs
    op.create_table(
        "edit_pairs",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("review_id", GUID(), sa.ForeignKey("reviews.id", ondelete="CASCADE"), nullable=False),
        sa.Column("reply_id", GUID(), sa.ForeignKey("replies.id", ondelete="CASCADE"), nullable=False),
        sa.Column("editor_user_id", GUID(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("original_reply_text", sa.Text(), nullable=False),
        sa.Column("edited_reply_text", sa.Text(), nullable=False),
        sa.Column("edit_distance", sa.Integer(), nullable=True),
        sa.Column("reason", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_edit_pairs_tenant_id", "edit_pairs", ["tenant_id"])
    op.create_index("ix_edit_pairs_review_id", "edit_pairs", ["review_id"])
    op.create_index("ix_edit_pairs_reply_id", "edit_pairs", ["reply_id"])

    # 12. banned_phrases
    op.create_table(
        "banned_phrases",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("phrase", sa.String(255), nullable=False),
        sa.Column("match_type", sa.String(50), server_default="contains", nullable=False),
        sa.Column("replacement", sa.String(255), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_banned_phrases_tenant_id", "banned_phrases", ["tenant_id"])

    # 13. knowledge_base_entries
    op.create_table(
        "knowledge_base_entries",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("location_id", GUID(), sa.ForeignKey("locations.id", ondelete="CASCADE"), nullable=True),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("category", sa.String(100), server_default="general", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("embedding", VectorType(1536), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_knowledge_base_entries_tenant_id", "knowledge_base_entries", ["tenant_id"])
    op.create_index("ix_knowledge_base_entries_location_id", "knowledge_base_entries", ["location_id"])

    # 14. audit_logs
    op.create_table(
        "audit_logs",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=True),
        sa.Column("user_id", GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("entity_type", sa.String(100), nullable=False),
        sa.Column("entity_id", sa.String(255), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("ip_address", sa.String(50), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_audit_logs_tenant_id", "audit_logs", ["tenant_id"])
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"])
    op.create_index("ix_audit_logs_entity", "audit_logs", ["entity_type", "entity_id"])

    # 15. jobs
    op.create_table(
        "jobs",
        sa.Column("id", GUID(), primary_key=True),
        sa.Column("tenant_id", GUID(), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=True),
        sa.Column("job_type", sa.String(100), nullable=False),
        sa.Column("status", sa.String(50), server_default="pending", nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("result", sa.JSON(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("max_attempts", sa.Integer(), server_default="3", nullable=False),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_jobs_tenant_id", "jobs", ["tenant_id"])
    op.create_index("ix_jobs_type_status", "jobs", ["job_type", "status"])

def downgrade() -> None:
    tables = [
        "jobs",
        "audit_logs",
        "knowledge_base_entries",
        "banned_phrases",
        "edit_pairs",
        "voice_samples",
        "voice_profiles",
        "replies",
        "classifications",
        "reviews",
        "locations",
        "google_connections",
        "users",
        "tenants",
        "agencies",
    ]
    for table in tables:
        op.drop_table(table)
