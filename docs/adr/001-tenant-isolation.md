# ADR 001: Multi-Tenant Data Isolation Strategy

## Status
**Accepted** (2026-11-19)

## Context & Problem Statement
ReplyPilot is an enterprise platform catering to marketing and local SEO agencies managing dozens to hundreds of client businesses (tenants), each operating multiple Google Business Profile storefronts (locations).

Customer reviews, generated brand replies, brand voice settings, knowledge base secrets, and OAuth credentials must remain strictly isolated across client tenants. A data leak between tenants is a catastrophic breach of trust and compliance. At the same time, marketing agencies need unified agency-level dashboards, cross-tenant management tools, and efficient background worker scheduling without the infrastructure overhead of managing thousands of distinct database instances.

## Decision Drivers
1. **Security & Strict Isolation**: Zero tolerance for cross-tenant data leakage.
2. **Operational Scalability & Cost**: Capable of supporting hundreds of agencies and thousands of client tenants without connection pool exhaustion.
3. **Developer Ergonomics**: Developers must not have to manually write `WHERE tenant_id = ...` in every query or remember to populate foreign keys manually.
4. **Environment Portability**: Seamless test execution in local developer environments and CI pipelines (SQLite / in-memory) while leveraging advanced security features (PostgreSQL Row-Level Security) in production.
5. **Role-Based Flexibility**: Support for Agency Superadmins (spanning all tenants in their agency) alongside Client Viewers (strictly bound to a single client tenant).

## Considered Options

### Option 1: Database-per-Tenant
* **Description**: Provision a dedicated database for every client tenant.
* **Pros**: Complete physical separation at storage layer.
* **Cons**: Massive connection pool overhead; prohibitively slow schema migrations across thousands of databases; high infrastructure cost; complex agency-level analytics and reporting.

### Option 2: Schema-per-Tenant (PostgreSQL Schemas)
* **Description**: Single database instance, but each tenant has a dedicated PostgreSQL schema (`tenant_xyz.reviews`).
* **Pros**: Logical separation without separate database clusters.
* **Cons**: Alembic migrations across hundreds of schemas become sluggish; connection pooling proxies (e.g., PgBouncer in transaction mode) struggle with dynamic search paths; high schema catalog bloat.

### Option 3: Shared Database with Discriminator (`tenant_id`), Defense-in-Depth Context Enforcement, and PostgreSQL RLS
* **Description**: All tenant-scoped entities include a foreign key `tenant_id`. Data access is guarded across three defensive layers:
  1. **Async Context Variable (`ContextVar`)**: Scopes the execution context to the active tenant.
  2. **Session-Level Criteria Hook (`with_loader_criteria`)**: SQLAlchemy 2.0 ORM intercepts all `SELECT` executions and transparently injects `WHERE tenant_id = :current_tenant_id` for any entity implementing `TenantScopedModelMixin`.
  3. **Repository Base Layer (`BaseRepository`)**: Automatically injects `tenant_id` on insertions, prevents cross-tenant mutations, and raises explicit errors (`TenantAccessDeniedError`, `TenantRequiredError`).
  4. **PostgreSQL Row-Level Security (RLS)**: Production database policies enforce tenant boundary directly at the database engine level based on `app.current_tenant_id` session setting.

## Decision Outcome
**Adopted Option 3 (Shared Database with Multi-Tier Defense-in-Depth).**

### Why this approach won:
- **Zero Query Leaks**: Developers querying models directly through SQLAlchemy cannot accidentally leak cross-tenant data because the session hook applies criteria before execution.
- **Resource Efficiency**: Single database connection pool with standard migrations managed via Alembic.
- **CI/CD Simplicity**: Test suite runs in milliseconds against standard engines without requiring cluster provisioning.

## Consequences & Mitigations

### Positive Consequences
- Transparent filtering on all ORM queries.
- Strict isolation enforced at API boundary via JWT claims validation.
- Background jobs safely switch context using `tenant_context(tenant_id)` context managers.
- Audit logs capture every tenant switch and cross-tenant attempt.

### Negative Consequences & Mitigations
- **Risk of Unscoped Background Tasks**: System-level background workers (e.g., polling all locations) need cross-tenant visibility.
  - *Mitigation*: Explicit opt-in parameter `system_bypass=True` and `execution_options(skip_tenant_filter=True)` is required for system-level queries, and all bypass usages are audited.
- **Raw SQL Queries**: Direct raw SQL bypassing ORM would not trigger SQLAlchemy hooks.
  - *Mitigation*: Application strictly mandates ORM and BaseRepository for all tenant-scoped reads and writes; production PostgreSQL RLS acts as the secondary hardware gate.
