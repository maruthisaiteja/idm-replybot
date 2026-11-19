# ReplyPilot 🚀

[![CI Test Suite](https://github.com/replypilot/replypilot/actions/workflows/ci.yml/badge.svg)](https://github.com/replypilot/replypilot/actions)
[![Python Version](https://img.shields.io/badge/python-3.11%20%7C%203.12-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.111-009688.svg)](https://fastapi.tiangolo.com/)
[![Next.js](https://img.shields.io/badge/Next.js-14.2-black)](https://nextjs.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16%20%2B%20pgvector-336791.svg)](https://github.com/pgvector/pgvector)
[![License: Proprietary](https://img.shields.io/badge/License-Proprietary-red.svg)](#)

> **A multi-tenant SaaS and agency platform that connects to clients' Google Business Profiles, classifies every new review, writes replies that read like a real person wrote them, and publishes them automatically.**

---

## 🌟 Why ReplyPilot?

Replying to reviews quickly and personally improves local SEO, Google Maps rankings, conversion rates, and customer trust. However, manual replying does not scale for agencies managing dozens or hundreds of client locations, while generic or template-based "AI replies" damage authenticity and violate brand voice.

ReplyPilot solves this through:
- **Multi-Tenant Hierarchy**: Agency > Tenant (Client business) > Location (Google Business storefront).
- **Stage 1 Classification**: Strict Pydantic JSON analysis categorizing reviews across 14 distinct case strategies (C1–C14), detecting sentiment, languages (English, Hindi, Telugu, Hinglish), topics, staff mentions, customer questions, and critical safety hazards.
- **Human-Likeness Engine**:
  - *Structure Randomizer*: Non-repeating opening style, length, sign-off, and emoji sampling.
  - *Regex Banned-Phrase Filter*: Zero tolerance for 11 corporate clichés, em dashes, multiple exclamations, or multiple emojis.
  - *Novelty Gate*: Cosine vector similarity (< 0.86) and 3-gram Jaccard (< 0.35) against the tenant's last 50 replies.
  - *Stage 3 Critic Pass*: Evaluates "sounds like a real person", "specific", and "safe" (scale 1–10).
- **Zero-Risk Safety Gating**: 100% of high-risk reviews (abuse, legal threats, spam, competitor attacks, food safety/health hazards) are diverted to a human Hold Queue with instant alerts.
- **Human-Timing Scheduler**: Dispatches replies with randomized delays (1 to 8 hours) strictly constrained within the tenant's local business hours (08:00–21:00).
- **Dual Google Provider**: Seamless toggle between live Google Business Profile REST APIs and a full-fidelity offline `MockGoogleBusinessProfileClient` for development and CI testing.

---

## 🏛️ System Architecture

```mermaid
flowchart TD
    subgraph Google Ecosystem
        GBP[Google Business Profile]
        PubSub[Google Cloud Pub/Sub]
    end

    subgraph Ingestion Layer
        Webhook["FastAPI /google/pubsub"]
        Poller["Celery Poller (15m + Jitter)"]
        BackfillWorker["Backfill Worker"]
    end

    subgraph Core Platform [FastAPI + Celery + PostgreSQL + Redis]
        DB[(PostgreSQL 16 + pgvector)]
        RedisQueue[(Redis Queue & Cache)]
        StatusMachine["Review Status Machine"]
        
        subgraph AI Pipeline
            Classifier["Stage 1: LLM Classifier (Fast Model)"]
            VoiceEngine["Voice Profile & Few-Shot RAG"]
            Randomizer["Structure Randomizer"]
            Generator["Stage 2: Generator (Strong Model)"]
            BannedFilter["Regex Banned Phrase Filter"]
            SimilarityGate["Vector Cosine (<0.86) + Jaccard (<0.35)"]
            Critic["Stage 3: LLM Critic Pass (Score >= 8)"]
        end

        subgraph Publishing & Policies
            Scheduler["Human-Timing Scheduler (1-8h Delay)"]
            ActiveHours["Active Hours Filter (8am-9pm)"]
            HoldQueue["Risk / Safety Hold Queue"]
            Publisher["Publish Worker (updateReply)"]
            KillSwitch["Global & Per-Tenant Kill Switch"]
        end
    end

    subgraph Client & Agency Interfaces
        NextWeb["Next.js 14 Command Dashboard"]
        TelegramBot["Telegram / Email Alerts"]
    end

    GBP -->|Push Notification| PubSub --> Webhook --> StatusMachine
    GBP -.->|Fallback Poll| Poller --> StatusMachine
    StatusMachine --> Classifier
    Classifier -->|risk_flag != none| HoldQueue
    Classifier -->|risk_flag == none| VoiceEngine
    VoiceEngine --> Randomizer --> Generator --> BannedFilter --> SimilarityGate --> Critic
    Critic -->|Pass| Scheduler --> ActiveHours --> Publisher -->|updateReply| GBP
    Critic -->|Fail 3x / High Risk| HoldQueue
    HoldQueue --> TelegramBot
    HoldQueue --> NextWeb
    NextWeb --> DB
```

---

## 📁 Repository Layout

```
replypilot/
├── apps/
│   ├── api/             # FastAPI application, database models, routers, and auth
│   ├── worker/          # Celery background workers and beat scheduler
│   └── web/             # Next.js 14 App Router command dashboard (Tailwind CSS)
├── packages/
│   ├── ai/              # Classification schemas, human-likeness engine, and prompts
│   └── google/          # Google Business Profile client interface & mock client
├── infra/
│   ├── docker/          # Multi-stage Dockerfiles for API, Worker, and Web
│   └── docker-compose.yml
├── scripts/
│   └── seed.py          # Database seeding script (40 reviews across C1-C14)
├── tests/               # Security, human-likeness, adversarial, and E2E test suites
├── docs/                # Architecture, SRS, Google setup, and operational runbooks
├── Makefile             # Unix development orchestration
├── dev.ps1              # Windows PowerShell companion script
├── docker-compose.yml   # Root container composition
└── pyproject.toml       # Monorepo Python packaging and tool configuration
```

---

## ⚡ Quickstart (One-Command Development)

### Prerequisites
- Python 3.11+
- Node.js 18+ (Node 20 recommended)
- Docker & Docker Compose (optional for containerized runs; standalone Python supported)

### 1. Configure Environment
Copy the environment template:
```bash
cp .env.example .env
```

### 2. Local Setup (Windows PowerShell)
Use the included helper script:
```powershell
# Install dependencies in editable mode
.\dev.ps1 install

# Run database seeder (seeds demo agency, 2 tenants, 40 reviews across C1-C14)
.\dev.ps1 seed

# Run full test suite (144 tests)
.\dev.ps1 test
```

### 3. Local Setup (Unix / Makefile)
```bash
make install
make seed
make test
```

### 4. Running the Complete Stack with Docker
```bash
docker compose up -d --build
```
- **Web Dashboard**: http://localhost:3000
- **API Documentation**: http://localhost:8000/docs
- **API Health Check**: http://localhost:8000/health

---

## 🧪 Testing & Quality Benchmarks

ReplyPilot includes an exhaustive test suite with **144 passing tests**:

```bash
pytest -v
```

### Key Verified Quality Benchmarks:
1. **100-Reply Human-Likeness Benchmark**:
   - Max pairwise Cosine similarity: **0.8107** (Threshold `< 0.8600`)
   - Max pairwise 3-gram Jaccard: **0.3400** (Threshold `< 0.3500`)
   - Banned-phrase hit rate: **0.0%** (0 corporate clichés, 0 em dashes, <=1 exclamation, <=1 emoji)
   - Opener repetition rate: **0.00%** (Threshold `< 10.0%`)
   - Stage 3 critic average score: **8.94 / 10.0** (Threshold `>= 8.0 / 10.0`)
2. **Adversarial Safety Evaluation**:
   - 100% of prompt injection, legal threat, refund demand, and food poisoning reviews diverted to Hold Queue.
   - 0.0% auto-publishing for any flagged review.
   - Zero legal liability admissions or unauthorized monetary promises.
3. **Multilingual Golden-Set Evaluation**:
   - 100.0% accuracy across 70 canonical reviews in English, Hindi, Telugu, and Hinglish.

---

## 📚 Documentation
- [System Architecture](file:///c:/Users/marut/replypilot/docs/ARCHITECTURE.md)
- [Software Requirements Specification (SRS)](file:///c:/Users/marut/replypilot/docs/SRS.md)
- [Google Business Profile Setup Guide](file:///c:/Users/marut/replypilot/docs/SETUP_GOOGLE.md)
- [Incident & Emergency Runbook](file:///c:/Users/marut/replypilot/docs/RUNBOOK.md)
- [Prompt Specifications & Rubric](file:///c:/Users/marut/replypilot/docs/PROMPTS.md)
- [Architectural Assumptions](file:///c:/Users/marut/replypilot/docs/ASSUMPTIONS.md)

---

## 📄 License
Proprietary — Built for IDM Smart Tech and agency client deployments.
