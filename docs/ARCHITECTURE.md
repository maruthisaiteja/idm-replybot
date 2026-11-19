# ReplyPilot Architecture & System Design

ReplyPilot is an enterprise multi-tenant review response and reputation management platform built for marketing and local SEO agencies. It connects directly to Google Business Profile (GBP), captures customer reviews, analyzes sentiment, urgency, and brand safety, generates tailored, human-sounding replies conditioned on customizable voice profiles and grounded knowledge bases, enforces human-in-the-loop gating, and schedules publication within realistic business hours.

---

## 1. High-Level System Architecture

```mermaid
flowchart TD
    subgraph External ["External Services"]
        GBP["Google Business Profile API"]
        PubSub["Google Cloud Pub/Sub"]
        Claude["Anthropic Claude 3.5 Models"]
    end

    subgraph Ingestion ["Ingestion & Polling"]
        Webhook["FastAPI Pub/Sub Webhook"]
        Poller["Celery Review Poller (15-min jitter)"]
    end

    subgraph CoreEngine ["ReplyPilot Core API & Pipeline"]
        Classifier["AI Review Classifier"]
        Gater{"Human Gating Check"}
        RAG["Knowledge Base & Voice Retriever"]
        Generator["Draft Reply Generator"]
        NoveltyCheck{"Similarity & Novelty Gate"}
        Scheduler["Publishing Window Scheduler"]
    end

    subgraph Storage ["Multi-Tenant Storage"]
        PG[("PostgreSQL 16 + pgvector")]
        Redis[("Redis 7 (Broker & Locks)")]
    end

    subgraph ClientApps ["Presentation Tier"]
        Dashboard["Next.js 14 Dashboard"]
        Worker["Celery Background Worker"]
    end

    PubSub --> Webhook
    GBP --> Poller
    Webhook --> Classifier
    Poller --> Classifier
    Classifier --> Gater
    
    Gater -- "Requires Review (<= 2 stars, Hazard)" --> Dashboard
    Gater -- "Auto-Approved (>= 4 stars, Clean)" --> RAG
    
    RAG --> Generator
    Claude -.-> Classifier
    Claude -.-> Generator
    
    Generator --> NoveltyCheck
    NoveltyCheck -- "Duplicate / High Sim" --> Generator
    NoveltyCheck -- "Novel & Brand Safe" --> Scheduler
    
    Scheduler --> PG
    Worker --> Scheduler
    Worker --> GBP
```

---

## 2. Domain Data Model & Entity Relationships

The schema is built around an **Agency -> Tenant -> Location** hierarchy:
- **Agency**: Marketing/SEO organization with billing and team accounts.
- **Tenant**: Client brand or business entity under the agency. Every tenant-scoped entity carries a strict `tenant_id` foreign key.
- **Location**: Physical GBP storefront or service location managed by a tenant.

```mermaid
erDiagram
    Agency ||--o{ User : "employs"
    Agency ||--o{ Tenant : "manages"
    Tenant ||--o{ GoogleConnection : "authorizes"
    Tenant ||--o{ Location : "operates"
    Tenant ||--o{ VoiceProfile : "configures"
    Tenant ||--o{ BannedPhrase : "defines"
    Tenant ||--o{ KnowledgeBaseEntry : "maintains"
    Tenant ||--o{ Review : "owns"
    Tenant ||--o{ Reply : "generates"
    Tenant ||--o{ AuditLog : "tracks"
    Tenant ||--o{ Job : "schedules"

    GoogleConnection ||--o{ Location : "links"
    Location ||--o{ Review : "receives"
    Location ||--o{ KnowledgeBaseEntry : "scopes"
    Location ||--o{ VoiceProfile : "customizes"

    Review ||--|| Classification : "categorized by"
    Review ||--o{ Reply : "responded with"
    Review ||--o{ EditPair : "revised by"

    VoiceProfile ||--o{ VoiceSample : "contains"
    Reply ||--o{ EditPair : "revised to"

    Agency {
        uuid id PK
        string name
        string slug UK
        json settings
        boolean is_active
        timestamp created_at
    }

    Tenant {
        uuid id PK
        uuid agency_id FK
        string name
        string slug
        string timezone
        json settings
        boolean is_active
    }

    GoogleConnection {
        uuid id PK
        uuid tenant_id FK
        string google_account_id
        string account_email
        text encrypted_access_token
        text encrypted_refresh_token
        string status
    }

    Location {
        uuid id PK
        uuid tenant_id FK
        uuid google_connection_id FK
        string google_location_id
        string name
        string store_code
        json address
        string timezone
        boolean is_active
    }

    Review {
        uuid id PK
        uuid tenant_id FK
        uuid location_id FK
        string google_review_id
        string reviewer_name
        string reviewer_display_name
        int star_rating
        text comment
        string status
        boolean has_existing_reply
        timestamp review_created_at
    }

    Classification {
        uuid id PK
        uuid tenant_id FK
        uuid review_id FK,UK
        string sentiment
        string urgency
        json topics
        float confidence_score
        boolean requires_human_review
        boolean is_escalated
        boolean detected_competitor
        boolean detected_profanity
    }

    Reply {
        uuid id PK
        uuid tenant_id FK
        uuid review_id FK
        int version
        text reply_text
        string status
        timestamp scheduled_for
        timestamp published_at
        float similarity_score
        vector embedding
    }

    VoiceProfile {
        uuid id PK
        uuid tenant_id FK
        uuid location_id FK
        string name
        string tone
        int formality_level
        string emoji_policy
        string sign_off_phrase
    }
```

---

## 3. Multi-Tenant Isolation Model

ReplyPilot implements a **Three-Tier Defense-in-Depth** multi-tenancy model:

```mermaid
flowchart LR
    subgraph Tier1 ["Tier 1: Request & Context"]
        JWT["JWT Auth Claim (agency_id, tenant_id)"]
        CtxVar["ContextVar (current_tenant_id)"]
    end

    subgraph Tier2 ["Tier 2: Repository & ORM"]
        BaseRepo["BaseRepository (Automatic Filtering & Validation)"]
        ORMHook["SQLAlchemy Session Hook (with_loader_criteria)"]
    end

    subgraph Tier3 ["Tier 3: Database Engine"]
        RLS["PostgreSQL Row-Level Security Policies"]
    end

    JWT --> CtxVar
    CtxVar --> BaseRepo
    BaseRepo --> ORMHook
    ORMHook --> RLS
```

1. **Context Level**:
   - `apps/api/src/core/tenant.py` uses `contextvars.ContextVar` to securely isolate the active `current_tenant_id` across asynchronous coroutines.
   - Context managers `tenant_context(tenant_id)` and `async_tenant_context(tenant_id)` guarantee proper cleanup and restoration of tokens.

2. **ORM Execution Level**:
   - The SQLAlchemy event listener (`configure_tenant_session_listener`) intercepts all ORM executions.
   - For all entities inheriting `TenantScopedModelMixin`, it dynamically applies:
     $$\text{WHERE } \text{entity}.\text{tenant_id} = \text{current\_tenant\_id}$$
   - Any attempt to query models directly without a tenant context or cross-tenant returns empty results unless an authorized system bypass (`system_bypass=True`) is explicitly invoked.

3. **Repository Level**:
   - `BaseRepository` automatically assigns `tenant_id = current_tenant_id` on model creation.
   - Attempting to pass a mismatched `tenant_id` raises `TenantAccessDeniedError`.

---

## 4. Review Processing & Novelty Gate Pipeline

```mermaid
sequenceDiagram
    autonumber
    actor Customer as Google Customer
    participant GBP as Google Business Profile
    participant Worker as ReplyPilot Ingestion
    participant AI as AI Engine (Claude / Mock)
    participant DB as Postgres & pgvector
    participant Agency as Agency Dashboard

    Customer->>GBP: Leaves Review (1 to 5 Stars)
    GBP-->>Worker: Pub/Sub Webhook Notification
    Worker->>GBP: GET /reviews/{reviewId}
    Worker->>DB: Save Review (Status: NEW)
    
    Worker->>AI: Classify Review (Sentiment, Urgency, Gating)
    AI-->>Worker: Classification Result
    Worker->>DB: Save Classification (Status: CLASSIFIED)

    alt Requires Human Review (<= 2 stars, profanity, hazard)
        Worker->>DB: Update Review (Status: GATED)
        Worker->>Agency: Notify Team for Manual Approval
        Agency->>Worker: Human Approves / Edits Reply
    else Auto-Approved (>= 4 stars, clean)
        Worker->>DB: Fetch KnowledgeBase & VoiceProfile
        loop Novelty Validation (Up to 3 Attempts)
            Worker->>AI: Generate Draft Reply
            Worker->>DB: Compare Embedding & 3-Gram Jaccard vs Past Replies
            Note over Worker,DB: Reject if Cosine >= 0.86 OR Jaccard >= 0.35 OR Prefix Matches
        end
        Worker->>DB: Save Reply (Status: SCHEDULED)
    end

    Worker->>Worker: Calculate Publishing Time (1-8h Jitter, Active Hours 08:00-21:00)
    Note over Worker: Wait until scheduled_for
    Worker->>GBP: PUT /reviews/{reviewId}/reply
    GBP-->>Worker: 200 OK
    Worker->>DB: Update Status to PUBLISHED
```

---

## 5. Google Business Profile Test Cases (C1–C14)

The test harness and mock client (`packages/google/src/replypilot_google/mock_client.py`) pre-seed and validate the complete canonical spectrum of customer reviews:

| Code | Scenario | Star Rating | AI Classification | Urgency | Gating Behavior |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **C1** | Detailed praise & staff shout-out | 5 | Positive | Low | Auto-approved, personalized reply |
| **C2** | Short review ("Great service!") | 5 | Positive | Low | Auto-approved, varied concise reply |
| **C3** | Positive with minor constructive critique | 4 | Positive | Low | Auto-approved, acknowledges feedback |
| **C4** | Neutral / mixed review | 3 | Neutral | Medium | Held for review / custom apology |
| **C5** | Service delay / long wait time | 2 | Negative | High | Gated for human review |
| **C6** | Pricing / billing surprise dispute | 1 | Negative | High | Gated for management review |
| **C7** | Serious health / safety / food poisoning | 1 | Negative | Critical | **Emergency Gating**, offline phone prompt |
| **C8** | Star-only 1-star (no comment) | 1 | Negative | High | Gated, standardized reach-out reply |
| **C9** | Star-only 5-star (no comment) | 5 | Positive | Low | Auto-approved warm thank-you |
| **C10** | Suspected competitor / fake review | 1 | Negative | High | Gated, neutral inquiry & audit log |
| **C11** | Multi-lingual review (Spanish) | 5 | Positive | Low | Auto-approved, replies in Spanish |
| **C12** | Profanity / aggressive insults | 1 | Negative | High | Gated, profanity scrubbed in logs |
| **C13** | Review with existing owner response | 5 | Positive | Low | Detected as `already_replied`, skipped |
| **C14** | Edited / updated customer review | 4 | Positive | Medium | Ingests update, adjusts reply if needed |

---

## 6. Security, Encryption & RBAC

1. **Token Encryption**:
   - Google OAuth refresh tokens and sensitive API keys are encrypted at rest using **AES-256-GCM**.
   - A unique 12-byte cryptographic initialization vector (nonce) is generated per encryption operation and prepended to the ciphertext.
   - Master key is supplied via `TOKEN_ENCRYPTION_KEY` environment variable.

2. **Role-Based Access Control (RBAC)**:
   - `agency_admin`: Unrestricted administrative control across the agency, user invites, client tenant creation, and billing.
   - `agency_member`: Review management, tone configuration, knowledge base updates, and manual reply approvals across assigned agency tenants.
   - `client_viewer`: Restricted strictly to a single tenant dashboard via `client_tenant_id` claim; read-only review and performance insights.

3. **Publishing Safety & Rate Caps**:
   - Enforces max 50 replies per location per day.
   - Enforces burst limit of max 5 replies within any 10-minute sliding window.
   - Local active hours window (08:00 to 21:00 in location's timezone) ensures responses are never dispatched in the middle of the night.
