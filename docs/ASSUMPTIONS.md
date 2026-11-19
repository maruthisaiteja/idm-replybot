# ReplyPilot - Architectural & Technical Assumptions

This document records sensible defaults, design decisions, and Google Business Profile API deviations documented per the project specification.

## 1. Google Business Profile (GBP) API & Notifications
1. **API Endpoints**:
   - Reviews listing: `GET https://mybusiness.googleapis.com/v4/accounts/{accountId}/locations/{locationId}/reviews`
   - Review reply (update/create): `PUT https://mybusiness.googleapis.com/v4/accounts/{accountId}/locations/{locationId}/reviews/{reviewId}/reply`
   - Review reply delete: `DELETE https://mybusiness.googleapis.com/v4/accounts/{accountId}/locations/{locationId}/reviews/{reviewId}/reply`
   - Notifications registration: `PUT https://mybusinessnotifications.googleapis.com/v1/accounts/{accountId}/notificationSetting` with `{"pubsubTopic": "...", "notificationTypes": ["NEW_REVIEW", "UPDATED_REVIEW"]}`
2. **Pub/Sub Notification Payload**:
   - Notifications from `mybusiness-api-pubsub@system.gserviceaccount.com` deliver a base64 encoded payload in `message.data`.
   - The payload contains event type (`NEW_REVIEW` or `UPDATED_REVIEW`), location resource name, and review resource name.
   - ReplyPilot decodes the payload, fetches full review details via `reviews.get` or the reviews endpoint, and initiates the ingestion pipeline.
3. **Quotas & Rate Limits**:
   - Standard GBP API rate limit is approximately 300 requests/min per project.
   - For review polling, ReplyPilot polls every 15 minutes per location with random jitter (+/- 60s) and exponential backoff on HTTP 429.
   - Publishing enforces a per-location daily cap (default: 50 replies/day) and burst limit (max 5 replies within 10 minutes) to avoid triggering spam filters.

## 2. Multi-Tenancy & Data Isolation
1. **Hierarchy**: `Agency` -> `Tenant` (Client business) -> `Location` (GBP Location).
2. **Isolation Model**:
   - Every tenant-scoped entity carries `tenant_id` (UUID foreign key).
   - In PostgreSQL, queries are filtered by repository-level decorators/base classes and session context variables (`current_tenant_id`).
   - SQLite is supported in local/test environments with matching repository filtering logic and vector calculation fallbacks.
   - RLS (Row Level Security) SQL migration is provided for PostgreSQL production environments.

## 3. Token Encryption & Security
1. **Encryption Standard**: Refresh tokens and sensitive credentials stored in `google_connections` are encrypted using AES-256-GCM.
2. **Key Derivation**: The 32-byte key is read from the `TOKEN_ENCRYPTION_KEY` environment variable (base64-encoded). A unique 12-byte IV/nonce is generated per encryption operation and prepended to the ciphertext.
3. **Logging & Privacy**: Full review text and reviewer PII are masked at INFO log levels; reviewer names in generated replies are restricted to first name only when natural.

## 4. AI & Human-Likeness Engine
1. **Model Fallback**:
   - When `ANTHROPIC_API_KEY` is present, Claude models (`MODEL_CLASSIFY`, `MODEL_GENERATE`, `MODEL_CRITIC`) are used.
   - For offline testing, CI, and local development without active Anthropic quota, a deterministic mock LLM provider is built-in, supporting complete end-to-end classification, generation, and critique.
2. **Embedding & Similarity**:
   - PostgreSQL uses `pgvector` for vector cosine similarity comparison.
   - Fallback cosine similarity using numpy/pure-Python cosine math is provided for unit test suites and in-memory test setups.
   - Thresholds: Cosine similarity >= 0.86 OR 3-gram Jaccard >= 0.35 OR first 4 words identical triggers a regeneration (up to 3 attempts).
3. **Publishing Window**:
   - Default random delay: 1 to 8 hours.
   - Local active hours default: 08:00 to 21:00 in tenant's configured timezone. If the scheduled time falls outside active hours, it is automatically postponed to the next morning window.
