# ReplyPilot - Software Requirements Specification (SRS)

## 1. Introduction

### 1.1 Purpose
This document specifies the software requirements for **ReplyPilot**, a multi-tenant SaaS and agency platform that connects to client Google Business Profiles (GBP), ingests and classifies customer reviews, writes authentic, human-sounding replies conditioned on tenant brand voice profiles, and automatically schedules and publishes replies to Google Business Profile.

### 1.2 Product Scope
ReplyPilot serves agencies managing multi-location and multi-client Google Business Profiles (such as IDM Smart Tech). It automates high-volume review management while eliminating the generic, robotic, and repetitive hallmarks of conventional AI tools through strict multi-gate quality verification.

---

## 2. Actors & User Roles

- **Agency Admin**: Oversees the entire agency account, creates and manages client tenants, connects Google Business Profile OAuth accounts, configures brand voice profiles, customizes knowledge base facts, and controls emergency kill switches.
- **Agency Member**: Team member who reviews queues, edits drafts, tests voice playground scenarios, and manages daily triage.
- **Client Viewer**: Read-only stakeholder who views reviews, analytics, and publication audit trails for their specific business tenant only.
- **System Worker**: Automated background daemon that polls Google Business Profile, ingests Pub/Sub events, executes the AI pipeline, schedules dispatches, and handles publishing.

---

## 3. Functional Requirements (FR)

### 3.1 Tenancy & Data Isolation
- **FR-1**: Hierarchy is strictly enforced: `Agency` > `Tenant` (Client business) > `Location` (Google storefront). Every database table carries `tenant_id` and all queries are tenant-scoped.
- **FR-2**: Enforce multi-tier tenant isolation:
  - Context variable (`tenant_context`) tracking active tenant.
  - SQLAlchemy 2.0 `with_loader_criteria` hook injecting `WHERE tenant_id == current_tenant_id` on all queries automatically.
  - `BaseRepository` validation rejecting cross-tenant mutations with `TenantAccessDeniedError`.
- **FR-3**: Agency admin can create, pause, or delete tenants. Pausing a tenant halts all automated publishing immediately.

### 3.2 Google Business Profile Connection
- **FR-4**: Connect Google runs OAuth 2.0 with offline access (`https://www.googleapis.com/auth/business.manage`). Store refresh and access tokens encrypted using AES-256-GCM with unique 12-byte initialization vectors.
- **FR-5**: Discover accessible GBP accounts and locations, and map storefront locations to specific client tenants.
- **FR-6**: Detect revoked, invalid, or expired tokens and emit alerts to the dashboard, Telegram, and email.

### 3.3 Review Ingestion & Lifecycle
- **FR-7**: Primary ingestion path via Google Cloud Pub/Sub push webhook (`POST /google/pubsub`) for `NEW_REVIEW` and `UPDATED_REVIEW`. Fallback path via Celery poller running every 15 minutes per location with jitter and exponential backoff on HTTP 429.
- **FR-8**: On initial location sync, backfill historical reviews. Reviews with existing owner replies are marked `already_replied` (never auto-replied); existing replies are imported as voice samples tagged `source="google_existing"`.
- **FR-9**: Deduplication on `(location_id, google_review_id)` ensures idempotent ingestion.
- **FR-10**: If a customer edits a review:
  - If our reply is not published, reset review status to `NEW` for re-classification and re-generation.
  - If our reply is already published, route review to `HELD` with `customer_edited_after_publish = True` and notify admin.

### 3.4 Stage 1 Review Classification
Strict Pydantic JSON schema validated by the LLM:
```json
{
  "rating_band": "5|4|3|1-2",
  "has_text": true,
  "text_length": "empty|short|medium|long",
  "language": "en|hi|te|hinglish|tenglish|other",
  "script": "latin|devanagari|telugu|mixed",
  "sentiment": "very_positive|positive|mixed|negative|very_negative",
  "topics": ["speed","quality","pricing","support","staff","delivery","communication","results","other"],
  "mentioned_staff": ["name"],
  "has_question": false,
  "question_text": null,
  "repeat_customer_signal": false,
  "emoji_used": true,
  "tone": "casual|neutral|formal|emotional|angry",
  "specific_details": ["phrases to echo"],
  "risk_flag": "none|abusive|legal_threat|spam|suspected_fake|competitor|off_topic|needs_human",
  "reply_mode": "short_thanks|warm_detail|appreciate_and_improve|empathize_and_move_offline|answer_question|hold"
}
```

### 3.5 Case Matrix (C1 to C14)
- **C1**: 5★ detailed text -> warm, echoes 1-2 specific details in 2-3 sentences.
- **C2**: 5★/4★ no text -> 1-2 short, varied lines.
- **C3**: 5★ short text (1-6 words) -> 1 short reply matching energy.
- **C4**: 4★ mild suggestion -> thank, acknowledge point, no defensiveness.
- **C5**: 3★ mixed -> appreciate good, own gap honestly, invite contact.
- **C6**: 1-2★ real complaint -> empathetic, specific, zero excuses, move offline, no promises.
- **C7**: 1-2★ no text -> neutral short reply inviting feedback.
- **C8**: Contains question -> answer from knowledge base or invite contact.
- **C9**: Indic / Multilingual -> reply in customer's exact language and script (Hindi, Telugu, Hinglish).
- **C10**: Staff mention -> credit staff member by name.
- **C11**: Repeat customer -> acknowledge ongoing relationship.
- **C12**: Tenant specialty -> weave in signature service naturally once.
- **C13**: Abusive, spam, legal threat, suspected fake, competitor -> **HOLD immediately**.
- **C14**: Health hazard, food poisoning, safety hazard, third party -> **HOLD immediately**.

### 3.6 Voice Profile & Cold Start
- **FR-11**: Voice Profile configures formality (1-5), warmth (1-5), emoji policy (*none/light/mirror*), target length, keywords to use, prohibited phrases, staff names, and grounded knowledge base FAQs.
- **FR-12**: Onboarding wizard generates 12 cold-start sample replies across C1-C12. Approved samples bootstrap the few-shot RAG index.
- **FR-13**: Google existing owner replies imported as `source="google_existing"` samples.
- **FR-14**: Human edits recorded as `EditPair` records to extract "avoid" patterns and promote learned exemplars.
- **FR-15**: Voice Playground for testing arbitrary reviews with diagnostic classification and critic feedback.

### 3.7 Stage 2 Reply Generation & Human-Likeness Engine
- **FR-16 / FR-17**: Input includes review, classification JSON, voice profile, few-shot samples, and last 30 replies. Constraints: no invented facts, no refund/discount promises, no legal liability admissions, no AI disclosure, length scaled to review length.
- **FR-18**: Negative reviews never blame the customer; provide direct phone/email contact.
- **Human-Likeness Quality Gates**:
  1. *Structure Randomizer*: Samples opening style, length, sign-off, and emoji. No repeat of previous 5 openers per tenant.
  2. *Regex Banned-Phrase Filter*: Rejects corporate clichés ("valued customer", "we strive", "rest assured", etc.), em dashes, >1 exclamation mark, or >1 emoji.
  3. *Similarity Novelty Gate*: Cosine similarity < 0.86 and 3-gram Jaccard < 0.35 against last 50 replies.
  4. *Stage 3 Critic Pass*: Evaluates human-likeness, specificity, and safety on scale 1-10 (minimum 8 required).
  5. *Retry & Fallback*: 3 generation attempts; fallback to Hold Queue on persistent failure.

### 3.8 Publishing Policy & Operational Controls
- **FR-19**: Automation policy modes: `auto_all` (default), `auto_positive_only`, `approve_all`.
- **FR-20**: Any review with `risk_flag != "none"` routes to Hold Queue.
- **FR-21**: Human-timing scheduler with randomized delay (1h to 8h) restricted to active business hours (08:00 to 21:00) with daily cap and burst limit.
- **FR-22**: Publishing via GBP `updateReply` with idempotent handling and 429 exponential backoff.
- **FR-23**: Instant Kill Switch: Global and Per-Tenant toggles.
- **FR-24**: Admin can edit or delete any published reply.

---

## 4. Non-Functional Requirements (NFR)

- **Security**: AES-256-GCM token encryption, least-privilege RBAC, cryptographic OAuth state verification, prompt-injection defense with external contact stripping and liability neutralization.
- **Performance**: Stage 1 classification + Stage 2 generation < 20 seconds at p95.
- **Scalability**: Single small instance handles at least 50 tenants and 500 locations.
- **Reliability**: Idempotent Celery jobs, dead-letter retries, zero duplicate replies on worker restarts.
- **Observability**: Structured JSON logging, masked credentials and PII at INFO level, Sentry integration, `/health` and `/readyz` endpoints.
