# Specialist Output Examples — Pre-Implementation Review (Sprint 4B)

**Purpose:** Validate planned v2 specialist schemas against a real discovery package before implementation.  
**Reference scenario:** [AI-Powered Civil Estimation SaaS](./MANUAL_REVIEW_CIVIL_ESTIMATION.md)  
**Discovery source:** `docs/reports/civil_estimation_discovery.json` (run `6ed3d23b-5138-4b56-ba28-46835c4a77c7`)  
**Schema design:** [SPRINT4A_DESIGN.md](./SPRINT4A_DESIGN.md) §5–§6  

**Note:** JSON below is **illustrative** — hand-authored to show intended shape, traceability, and artifact fan-out. It was not produced by live specialist LLM calls (not implemented yet).

---

## Reference scenario summary

| Discovery input | Civil Estimation value |
|-----------------|------------------------|
| Domain | `construction_tech` · B2B SaaS |
| Complexity | High · 16–20 weeks |
| Architect stack | React · Node.js · PostgreSQL |
| Services | `estimation_service`, `user_management_service`, `data_import_service`, `rate_library_service`, `quote_comparison_service` |
| User stories | US-001 … US-005 (BoQ import, takeoff, rates, quotes, RBAC) |
| NFRs | 99.5% uptime, sub-5s recalc, SOC2, tenant isolation |
| Gaps in discovery | Multi-currency, margin/contingency, ERP export — specialists should **not** invent these unless prompts allow explicit “stretch” FRs |

**Traceability matrix (discovery → specialists)**

| Story | Backend | Frontend | QA |
|-------|---------|----------|-----|
| US-001 BoQ import | `POST /v1/boq/import` | `boq-import` screen | Matrix + import E2E |
| US-002 Takeoff | `POST /v1/estimates/{id}/takeoff` | `estimate-workspace` flow | Calculation integration tests |
| US-003 Rate library | `GET /v1/rates` | `rate-library` screen | Regional data cases |
| US-004 Quote compare | `POST /v1/quotes/compare` | `quote-comparison` screen | Audit log cases |
| US-005 RBAC | `PATCH /v1/users/{id}/role` | `admin-roles` screen | Security + auth cases |

---

## Backend Lead

### 1. Expected JSON output (`BackendLeadOutput` v2)

```json
{
  "api_summary": "REST API for multi-tenant civil estimation: BoQ ingestion, AI-assisted takeoff, regional rate application, subcontractor quote analysis, and RBAC. All tenant-scoped resources live under /v1 with JWT bearer auth. Write paths that affect bids are idempotent where noted.",
  "endpoints": [
    {
      "method": "POST",
      "path": "/v1/boq/import",
      "description": "Upload PDF or Excel BoQ; returns parsed line items and validation errors.",
      "auth_required": true,
      "idempotent": false,
      "related_story_ids": ["US-001"]
    },
    {
      "method": "GET",
      "path": "/v1/boq/{import_id}",
      "description": "Retrieve parsed BoQ and extraction status for review.",
      "auth_required": true,
      "idempotent": false,
      "related_story_ids": ["US-001"]
    },
    {
      "method": "POST",
      "path": "/v1/estimates/{estimate_id}/takeoff",
      "description": "Run quantity takeoff on linked drawings; returns calculated quantities.",
      "auth_required": true,
      "idempotent": false,
      "related_story_ids": ["US-002"]
    },
    {
      "method": "PATCH",
      "path": "/v1/estimates/{estimate_id}/line-items",
      "description": "Estimator edits quantities before finalize.",
      "auth_required": true,
      "idempotent": false,
      "related_story_ids": ["US-002"]
    },
    {
      "method": "GET",
      "path": "/v1/rates",
      "description": "List material and labor rates for project region.",
      "auth_required": true,
      "idempotent": false,
      "related_story_ids": ["US-003"]
    },
    {
      "method": "POST",
      "path": "/v1/quotes/compare",
      "description": "Submit subcontractor quotes; returns comparative analysis.",
      "auth_required": true,
      "idempotent": true,
      "related_story_ids": ["US-004"]
    },
    {
      "method": "POST",
      "path": "/v1/estimates/{estimate_id}/recalculate",
      "description": "Recalculate estimate totals after rate or quantity changes (target sub-5s for medium BoQ).",
      "auth_required": true,
      "idempotent": true,
      "related_story_ids": ["US-002", "US-003"]
    },
    {
      "method": "PATCH",
      "path": "/v1/users/{user_id}/role",
      "description": "Admin assigns role; enforces tenant RBAC.",
      "auth_required": true,
      "idempotent": false,
      "related_story_ids": ["US-005"]
    }
  ],
  "service_design": [
    {
      "name": "data_import_service",
      "responsibility": "BoQ file parsing, validation, persistence of import jobs",
      "interfaces": ["REST API", "internal queue for async PDF parse"]
    },
    {
      "name": "estimation_service",
      "responsibility": "Takeoff orchestration, line items, recalculation engine",
      "interfaces": ["REST API"]
    },
    {
      "name": "rate_library_service",
      "responsibility": "Regional material/labor rates versioned per tenant branch",
      "interfaces": ["REST API"]
    },
    {
      "name": "quote_comparison_service",
      "responsibility": "Quote ingestion, comparison metrics, selection audit events",
      "interfaces": ["REST API"]
    },
    {
      "name": "user_management_service",
      "responsibility": "AuthN, RBAC, tenant isolation, audit log writes",
      "interfaces": ["REST API"]
    }
  ],
  "domain_models": [
    {
      "name": "Tenant",
      "description": "Construction firm branch; isolation boundary for all data",
      "key_attributes": ["id", "name", "region_code", "settings"],
      "relationships": ["has many Projects", "has many Users"]
    },
    {
      "name": "Project",
      "description": "Estimation engagement with location and currency",
      "key_attributes": ["id", "tenant_id", "name", "status", "region_code"],
      "relationships": ["has many Estimates", "has many BoQImports"]
    },
    {
      "name": "BoQImport",
      "description": "Uploaded BoQ file and parsed line items",
      "key_attributes": ["id", "project_id", "source_format", "status", "parsed_at"],
      "relationships": ["belongs to Project", "has many BoQLineItems"]
    },
    {
      "name": "Estimate",
      "description": "Cost estimate aggregate with takeoff state",
      "key_attributes": ["id", "project_id", "version", "total_cost", "locked_at"],
      "relationships": ["has many EstimateLineItems", "has many QuoteComparisons"]
    },
    {
      "name": "AuditEvent",
      "description": "Immutable log for bid decisions and admin actions",
      "key_attributes": ["id", "tenant_id", "actor_id", "action", "payload", "created_at"],
      "relationships": ["belongs to Tenant"]
    }
  ],
  "repository_structure": [
    {
      "path": "src/modules/tenancy",
      "responsibility": "Tenant context middleware and row-level scope helpers",
      "owns_entities": ["Tenant"]
    },
    {
      "path": "src/modules/boq",
      "responsibility": "Import parsers (PDF/Excel), BoQ repositories",
      "owns_entities": ["BoQImport", "BoQLineItem"]
    },
    {
      "path": "src/modules/estimation",
      "responsibility": "Takeoff jobs, line items, recalculation",
      "owns_entities": ["Estimate", "EstimateLineItem"]
    },
    {
      "path": "src/modules/rates",
      "responsibility": "Rate tables and regional lookups",
      "owns_entities": ["MaterialRate", "LaborRate"]
    },
    {
      "path": "src/modules/quotes",
      "responsibility": "Subcontractor quote comparison",
      "owns_entities": ["QuoteComparison", "SubcontractorQuote"]
    },
    {
      "path": "src/modules/identity",
      "responsibility": "Users, roles, JWT, audit writes",
      "owns_entities": ["User", "Role", "AuditEvent"]
    }
  ],
  "migration_plan": [
    {
      "order": 1,
      "name": "core_tenancy_and_identity",
      "description": "Create tenants, users, roles, audit_events with RLS policies",
      "tables_affected": ["tenants", "users", "roles", "user_roles", "audit_events"]
    },
    {
      "order": 2,
      "name": "projects_and_boq",
      "description": "Projects, boq_imports, boq_line_items with tenant FK",
      "tables_affected": ["projects", "boq_imports", "boq_line_items"]
    },
    {
      "order": 3,
      "name": "estimation_and_rates",
      "description": "Estimates, line items, material_rates, labor_rates",
      "tables_affected": ["estimates", "estimate_line_items", "material_rates", "labor_rates"]
    },
    {
      "order": 4,
      "name": "quotes_and_indexes",
      "description": "Quote comparison tables; performance indexes for recalculate query path",
      "tables_affected": ["quote_comparisons", "subcontractor_quotes"]
    }
  ],
  "authentication_strategy": "JWT access tokens (15m) with refresh rotation; tenant_id and roles embedded in claims; admin-only routes for US-005; all estimation routes scoped by tenant_id from token.",
  "data_flow_summary": "React client → API gateway (TLS) → Node.js services → PostgreSQL (tenant-scoped). BoQ PDF parse async via queue. Recalculate reads line items + rate tables in single transaction. Audit events written synchronously on quote selection and role changes.",
  "backend_roadmap": [
    {
      "name": "Phase 1 — Foundation",
      "goals": ["Tenancy + auth", "BoQ import API", "Basic estimate CRUD"],
      "duration_weeks": 6
    },
    {
      "name": "Phase 2 — Estimation core",
      "goals": ["Takeoff integration", "Rate library", "Recalculate perf tuning"],
      "duration_weeks": 6
    },
    {
      "name": "Phase 3 — Quotes & hardening",
      "goals": ["Quote comparison", "Audit completeness", "SOC2 control hooks"],
      "duration_weeks": 4
    }
  ]
}
```

**Schema usefulness check**

| Question | Answer |
|----------|--------|
| Can engineering start API design? | Yes — paths, methods, story IDs present |
| Aligns with architect services? | Yes — 1:1 service mapping |
| Supports DB work? | Yes — entities + ordered migrations |
| Fills discovery gaps safely? | Partial — multi-currency/ERP still absent (OK for MVP) |

---

### 2. Example artifact — API Specification (`api_spec`)

```markdown
# API Specification — Civil Estimation SaaS

REST API for multi-tenant civil estimation: BoQ ingestion, AI-assisted takeoff,
regional rate application, subcontractor quote analysis, and RBAC.

## Authentication

JWT bearer; tenant-scoped. Admin routes require `role:admin`.

## Endpoints

| Method | Path | Description | Stories |
|--------|------|-------------|---------|
| POST | /v1/boq/import | Upload PDF/Excel BoQ | US-001 |
| GET | /v1/boq/{import_id} | Parsed BoQ status | US-001 |
| POST | /v1/estimates/{estimate_id}/takeoff | Run quantity takeoff | US-002 |
| PATCH | /v1/estimates/{estimate_id}/line-items | Edit quantities | US-002 |
| GET | /v1/rates | Regional material/labor rates | US-003 |
| POST | /v1/quotes/compare | Compare subcontractor quotes | US-004 |
| POST | /v1/estimates/{estimate_id}/recalculate | Recalc totals (sub-5s NFR) | US-002, US-003 |
| PATCH | /v1/users/{user_id}/role | Assign RBAC role | US-005 |
```

*(Additional artifacts: `service_design`, `domain_model`, `repository_structure`, `database_migration_plan`, `backend_roadmap` — generated from sibling JSON fields by builders.)*

---

### 3. Validation criteria (Backend Lead)

| Layer | Rule | Civil example pass? |
|-------|------|---------------------|
| L1 Pydantic | All required fields; types match v2 schema | Yes |
| L2 Counts | `endpoints` ≥ 5; `domain_models` ≥ 3; `migration_plan` ≥ 2 | 8 / 5 / 4 |
| L2 Traceability | Each US-001,002,004,005 (high/critical) has ≥1 endpoint | Yes |
| L2 Architect | All 5 architect `services` in `service_design` | Yes |
| L2 Migration | `tables_affected` ⊆ entity names | Yes |
| L3 Artifacts | 6 artifact types non-empty markdown | Expected after builders |
| Gate score | `api_coverage`, `service_alignment`, … avg ≥ 4.0 | Target |

---

### 4. Common failure modes (Backend Lead)

| Mode | Symptom | Civil scenario risk | Prevention |
|------|---------|---------------------|------------|
| God endpoint | Single `/v1/estimate` does everything | High — many features in idea | Cap ~20 routes; service_design split |
| Story orphan | US-003 has no API | Medium | Prompt: high/critical → endpoint table |
| Service drift | `order-service` not in architect list | Medium | FORBIDDEN names + architect JSON in prompt |
| v1 schema habits | Flat `service_boundaries: string[]` only | High (current v1) | STRICT JSON + forbidden v1-only shapes |
| Migration chaos | Tables not in domain_models | Medium | L2 subset check |
| Over-scoping | ERP webhooks in MVP | High (idea mentions ERP) | Prompt: only upstream FRs |
| Wrong stack | FastAPI when architect said Node | Low here | Read `tech_stack.backend` |
| Token blow-up | 40 endpoints listed | Medium | max endpoints in prompt by tier |

---

### 5. Cost estimate (Backend Lead)

| Input component | Est. tokens |
|-----------------|-------------|
| System prompt (v1.1 STRICT JSON) | ~1,400 |
| Upstream planner + BA + architect + DB design | ~2,200 |
| User wrapper | ~150 |
| **Prompt subtotal** | **~3,750** |
| Completion (8 endpoints, 5 entities, 4 migrations, roadmaps) | ~900–1,200 |
| **Total** | **~4,650–4,950** |

| Model | Est. cost (USD) |
|-------|-----------------|
| gpt-4o-mini | **$0.0010–$0.0012** |
| gpt-4o | **$0.012–$0.015** |

*Adds to Civil discovery baseline **8,041 tokens / $0.0021** ([MANUAL_REVIEW_CIVIL_ESTIMATION.md](./MANUAL_REVIEW_CIVIL_ESTIMATION.md)).*

---

## Frontend Lead

### 1. Expected JSON output (`FrontendLeadOutput` v2)

```json
{
  "ux_principles": "Estimator-first, mobile-tolerant desktop UX: minimize clicks from BoQ upload to approved bid. Progressive disclosure for AI takeoff confidence scores. WCAG 2.1 AA for forms, tables, and status alerts.",
  "design_system_notes": "React + Tailwind; data-dense tables for BoQ line items; shadcn primitives for dialogs and uploads; tenant branding via CSS variables per branch.",
  "page_inventory": [
    {
      "id": "dashboard",
      "name": "Project Dashboard",
      "route": "/projects",
      "primary_role": "project_manager",
      "related_story_ids": []
    },
    {
      "id": "boq-import",
      "name": "BoQ Import",
      "route": "/projects/:projectId/boq/import",
      "primary_role": "chief_estimator",
      "related_story_ids": ["US-001"]
    },
    {
      "id": "estimate-workspace",
      "name": "Estimate Workspace",
      "route": "/projects/:projectId/estimates/:estimateId",
      "primary_role": "quantity_surveyor",
      "related_story_ids": ["US-002", "US-003"]
    },
    {
      "id": "rate-library",
      "name": "Regional Rate Library",
      "route": "/rates",
      "primary_role": "project_manager",
      "related_story_ids": ["US-003"]
    },
    {
      "id": "quote-comparison",
      "name": "Subcontractor Quote Comparison",
      "route": "/projects/:projectId/quotes/compare",
      "primary_role": "chief_estimator",
      "related_story_ids": ["US-004"]
    },
    {
      "id": "admin-roles",
      "name": "User & Role Administration",
      "route": "/admin/users",
      "primary_role": "admin",
      "related_story_ids": ["US-005"]
    }
  ],
  "user_flows": [
    {
      "id": "flow-boq-to-estimate",
      "name": "Import BoQ and open estimate",
      "steps": [
        "Open project dashboard",
        "Navigate to BoQ Import",
        "Upload PDF or Excel",
        "Review parsed line items",
        "Confirm import and open Estimate Workspace"
      ],
      "entry_screen_id": "boq-import",
      "related_story_ids": ["US-001"]
    },
    {
      "id": "flow-takeoff-recalc",
      "name": "Takeoff, edit, recalculate",
      "steps": [
        "Open Estimate Workspace",
        "Run automated takeoff",
        "Edit line item quantities",
        "Apply regional rates",
        "Trigger recalculate and review totals"
      ],
      "entry_screen_id": "estimate-workspace",
      "related_story_ids": ["US-002", "US-003"]
    },
    {
      "id": "flow-quote-selection",
      "name": "Compare and select subcontractor quote",
      "steps": [
        "Enter quote comparison screen",
        "Input subcontractor quotes",
        "Review comparison table",
        "Select winning quote",
        "Confirm audit log acknowledgment"
      ],
      "entry_screen_id": "quote-comparison",
      "related_story_ids": ["US-004"]
    }
  ],
  "component_hierarchy": [
    {
      "name": "AppShell",
      "parent": null,
      "responsibility": "Layout, nav, tenant context, auth guard"
    },
    {
      "name": "ProjectLayout",
      "parent": "AppShell",
      "responsibility": "Project-scoped tabs and breadcrumbs"
    },
    {
      "name": "BoqUploadPanel",
      "parent": "ProjectLayout",
      "responsibility": "Drag-drop upload, parse progress, error list"
    },
    {
      "name": "EstimateGrid",
      "parent": "ProjectLayout",
      "responsibility": "Editable line items, takeoff status badges"
    },
    {
      "name": "RateLibraryTable",
      "parent": "AppShell",
      "responsibility": "Filterable rates by region"
    },
    {
      "name": "QuoteComparisonMatrix",
      "parent": "ProjectLayout",
      "responsibility": "Side-by-side quote metrics"
    },
    {
      "name": "RoleAdminTable",
      "parent": "AppShell",
      "responsibility": "User role assignment (admin only)"
    }
  ],
  "state_management_strategy": "TanStack Query for server state (estimates, rates, quotes) with tenant-scoped query keys; React Hook Form for BoQ upload and line edits; Zustand for ephemeral UI (selected line, comparison filters). Optimistic updates disabled on recalculate and quote selection.",
  "api_consumption_plan": [
    {
      "screen_or_flow_id": "boq-import",
      "endpoints_used": ["POST /v1/boq/import", "GET /v1/boq/{import_id}"],
      "caching_notes": "Poll import status every 2s until complete; no cache on upload POST"
    },
    {
      "screen_or_flow_id": "estimate-workspace",
      "endpoints_used": [
        "POST /v1/estimates/{id}/takeoff",
        "PATCH /v1/estimates/{id}/line-items",
        "POST /v1/estimates/{id}/recalculate",
        "GET /v1/rates"
      ],
      "caching_notes": "Stale estimate query invalidated after PATCH and recalculate"
    },
    {
      "screen_or_flow_id": "quote-comparison",
      "endpoints_used": ["POST /v1/quotes/compare"],
      "caching_notes": "Compare results cached per quote set hash for session"
    },
    {
      "screen_or_flow_id": "admin-roles",
      "endpoints_used": ["PATCH /v1/users/{user_id}/role"],
      "caching_notes": "Invalidate user list on success"
    }
  ],
  "frontend_roadmap": [
    {
      "name": "Sprint A — Shell & import",
      "goals": ["AppShell", "BoQ import UI", "Parse status UX"],
      "duration_weeks": 4
    },
    {
      "name": "Sprint B — Estimate workspace",
      "goals": ["Estimate grid", "Takeoff trigger", "Recalculate feedback (<5s indicator)"],
      "duration_weeks": 4
    },
    {
      "name": "Sprint C — Quotes & admin",
      "goals": ["Quote comparison matrix", "RBAC admin", "Audit toast patterns"],
      "duration_weeks": 3
    }
  ]
}
```

**Schema usefulness check**

| Question | Answer |
|----------|--------|
| Can FE squad plan sprints? | Yes — pages, flows, roadmap |
| Tied to BE contracts? | Yes — `api_consumption_plan` paths match Backend example |
| Covers all high stories? | US-001–005 mapped |

---

### 2. Example artifact — Page Inventory (`page_inventory`)

```markdown
# Page Inventory — Civil Estimation SaaS

| ID | Route | Name | Primary role | Stories |
|----|-------|------|--------------|---------|
| dashboard | /projects | Project Dashboard | project_manager | — |
| boq-import | /projects/:projectId/boq/import | BoQ Import | chief_estimator | US-001 |
| estimate-workspace | /projects/:projectId/estimates/:estimateId | Estimate Workspace | quantity_surveyor | US-002, US-003 |
| rate-library | /rates | Regional Rate Library | project_manager | US-003 |
| quote-comparison | /projects/:projectId/quotes/compare | Quote Comparison | chief_estimator | US-004 |
| admin-roles | /admin/users | User & Role Admin | admin | US-005 |

**UX principles:** Estimator-first; progressive disclosure for AI takeoff confidence; WCAG 2.1 AA.
```

---

### 3. Validation criteria (Frontend Lead)

| Layer | Rule | Civil example pass? |
|-------|------|---------------------|
| L1 Pydantic | `page_inventory` ≥ 5; `user_flows` ≥ 3; `component_hierarchy` ≥ 5 | 6 / 3 / 7 |
| L2 Routes | Unique `route` values | Yes |
| L2 Flows | `entry_screen_id` exists in `page_inventory` | Yes |
| L2 Stories | High/critical stories appear in pages or flows | Yes |
| L2 API plan | No invented paths outside BE spec (4B: cross-validate in gate) | Matches backend example |
| L2 Stack | `design_system_notes` mentions React (architect) | Yes |
| Gate score | Avg ≥ 4.0 | Target |

---

### 4. Common failure modes (Frontend Lead)

| Mode | Symptom | Civil scenario risk | Prevention |
|------|---------|---------------------|------------|
| v1 `screens` only | Missing `page_inventory` / flows | High | Forbidden v1 root keys in prompt |
| API design in FE | Endpoints in `ux_principles` | Medium | Constraint: no REST design |
| Orphan screens | `settings` with no story | Low | Require `related_story_ids` or explicit dash |
| BE path mismatch | `/api/import` vs `/v1/boq/import` | High | Gate compares to backend artifact |
| Shallow components | ["Button", "Form"] | Medium | Min 5 named feature components |
| Missing a11y | No WCAG mention | Medium | Quality targets in prompt |
| Mobile overfit | Phone-first for desktop estimators | Low for civil | UX principles: desktop-first |

---

### 5. Cost estimate (Frontend Lead)

| Input component | Est. tokens |
|-----------------|-------------|
| System prompt | ~1,300 |
| Upstream planner + BA + architect (no full DB blob) | ~1,900 |
| **Prompt subtotal** | **~3,200** |
| Completion (6 pages, 3 flows, 7 components, API plan) | ~750–950 |
| **Total** | **~3,950–4,150** |

| Model | Est. cost (USD) |
|-------|-----------------|
| gpt-4o-mini | **$0.0009–$0.0010** |

---

## QA Lead

### 1. Expected JSON output (`QALeadOutput` v2)

```json
{
  "test_strategy_summary": "Risk-based testing across unit (calculation rules), integration (import parsers, rate application, recalculate latency), and E2E (estimator journeys). Security focus on RBAC and tenant isolation per SOC2 NFR. Performance validates sub-5s recalculate on medium BoQ fixture.",
  "acceptance_test_matrix": [
    {
      "story_id": "US-001",
      "criterion": "Valid PDF/Excel extracts BoQ line items",
      "test_level": "integration",
      "priority": "high"
    },
    {
      "story_id": "US-001",
      "criterion": "Invalid file format returns clear error",
      "test_level": "e2e",
      "priority": "high"
    },
    {
      "story_id": "US-002",
      "criterion": "Takeoff produces editable quantities",
      "test_level": "integration",
      "priority": "high"
    },
    {
      "story_id": "US-002",
      "criterion": "Recalculate completes under 5s for medium BoQ",
      "test_level": "performance",
      "priority": "high"
    },
    {
      "story_id": "US-003",
      "criterion": "Rates filtered by project region",
      "test_level": "integration",
      "priority": "medium"
    },
    {
      "story_id": "US-004",
      "criterion": "Quote selection writes audit event",
      "test_level": "e2e",
      "priority": "high"
    },
    {
      "story_id": "US-005",
      "criterion": "Viewer role cannot PATCH estimates",
      "test_level": "security",
      "priority": "critical"
    }
  ],
  "functional_test_cases": [
    {
      "id": "TC-F001",
      "title": "Import valid Excel BoQ",
      "category": "functional",
      "steps": [
        "Given authenticated chief estimator",
        "When uploading valid Excel BoQ fixture",
        "Then parsed line items match golden file"
      ],
      "expected_result": "Import status completed; line count matches expected",
      "related_story_ids": ["US-001"]
    },
    {
      "id": "TC-F002",
      "title": "Reject corrupted PDF",
      "category": "functional",
      "steps": [
        "Given authenticated user on BoQ import",
        "When uploading corrupted PDF",
        "Then API returns 422 with format error code"
      ],
      "expected_result": "User sees non-technical retry message",
      "related_story_ids": ["US-001"]
    },
    {
      "id": "TC-F003",
      "title": "Edit line item after takeoff",
      "category": "functional",
      "steps": [
        "Given estimate with takeoff completed",
        "When PATCH line item quantity",
        "Then grid shows updated quantity"
      ],
      "expected_result": "Quantity persisted and displayed",
      "related_story_ids": ["US-002"]
    },
    {
      "id": "TC-F004",
      "title": "Regional rates on estimate",
      "category": "functional",
      "steps": [
        "Given project with region US-TX",
        "When fetching rates in workspace",
        "Then only TX material and labor rates returned"
      ],
      "expected_result": "No rates from other regions in response",
      "related_story_ids": ["US-003"]
    },
    {
      "id": "TC-F005",
      "title": "Quote comparison highlights min/max",
      "category": "functional",
      "steps": [
        "Given three subcontractor quotes",
        "When comparison API runs",
        "Then UI highlights lowest and highest totals"
      ],
      "expected_result": "Correct min/max vendors identified",
      "related_story_ids": ["US-004"]
    }
  ],
  "integration_test_cases": [
    {
      "id": "TC-I001",
      "title": "Tenant A cannot read Tenant B estimate",
      "category": "integration",
      "steps": [
        "Given users in different tenants",
        "When Tenant A requests Tenant B estimate id",
        "Then API returns 404"
      ],
      "expected_result": "No data leakage across tenants",
      "related_story_ids": ["US-005"]
    },
    {
      "id": "TC-I002",
      "title": "Recalculate uses latest rate version",
      "category": "integration",
      "steps": [
        "Given estimate with applied rates",
        "When rate table updated",
        "When recalculate invoked",
        "Then totals reflect new rates"
      ],
      "expected_result": "Total cost changes per rate update",
      "related_story_ids": ["US-002", "US-003"]
    },
    {
      "id": "TC-I003",
      "title": "Import job retries on transient parser failure",
      "category": "integration",
      "steps": [
        "Given import job with simulated transient error",
        "When worker retries",
        "Then job completes successfully"
      ],
      "expected_result": "Import status completed after retry",
      "related_story_ids": ["US-001"]
    }
  ],
  "security_test_cases": [
    {
      "id": "TC-S001",
      "title": "JWT required on protected routes",
      "category": "security",
      "steps": [
        "When calling POST /v1/boq/import without token",
        "Then response is 401"
      ],
      "expected_result": "Unauthorized",
      "related_story_ids": ["US-005"]
    },
    {
      "id": "TC-S002",
      "title": "Estimator cannot access admin role API",
      "category": "security",
      "steps": [
        "Given estimator role token",
        "When PATCH /v1/users/{id}/role",
        "Then response is 403"
      ],
      "expected_result": "Forbidden",
      "related_story_ids": ["US-005"]
    },
    {
      "id": "TC-S003",
      "title": "Audit log immutable",
      "category": "security",
      "steps": [
        "Given quote selection event logged",
        "When attempting UPDATE on audit_events",
        "Then DB policy rejects write"
      ],
      "expected_result": "Immutability enforced",
      "related_story_ids": ["US-004"]
    }
  ],
  "performance_test_strategy": {
    "summary": "Validate sub-5s recalculate and 99.5% availability targets on staging with medium BoQ (500 line items).",
    "targets": [
      "p95 recalculate < 5s for 500 line items",
      "BoQ import p95 < 30s for 10MB Excel",
      "API error rate < 0.5% under 50 concurrent estimators"
    ],
    "tools": ["k6 load scripts", "PostgreSQL explain analyze on recalculate query"]
  },
  "qa_roadmap": [
    {
      "name": "QA Phase 1 — Contract & import",
      "goals": ["API contract tests from OpenAPI", "BoQ golden files"],
      "duration_weeks": 3
    },
    {
      "name": "QA Phase 2 — Core journeys",
      "goals": ["E2E US-001–004", "Tenant isolation suite"],
      "duration_weeks": 4
    },
    {
      "name": "QA Phase 3 — NFR & security",
      "goals": ["k6 recalculate", "SOC2 control test mapping", "RBAC matrix"],
      "duration_weeks": 3
    }
  ],
  "risks": [
    {
      "id": "R1",
      "description": "PDF parser variance causes BoQ extraction errors",
      "severity": "high",
      "likelihood": "medium"
    },
    {
      "id": "R2",
      "description": "Recalculate exceeds 5s as line items grow",
      "severity": "high",
      "likelihood": "medium"
    },
    {
      "id": "R3",
      "description": "Cross-tenant data leak via mis-scoped query",
      "severity": "critical",
      "likelihood": "low"
    }
  ]
}
```

**Schema usefulness check**

| Question | Answer |
|----------|--------|
| Test plan executable? | Yes — categorized cases with steps |
| Traces to BA acceptance criteria? | Matrix rows map to US-xxx |
| Covers SOC2 NFR? | Security cases + performance strategy |
| Separates test types? | functional / integration / security split |

---

### 2. Example artifact — Acceptance Test Matrix (`acceptance_test_matrix`)

```markdown
# Acceptance Test Matrix — Civil Estimation SaaS

| Story | Criterion | Level | Priority |
|-------|-----------|-------|----------|
| US-001 | Valid PDF/Excel extracts BoQ line items | integration | high |
| US-001 | Invalid file format returns clear error | e2e | high |
| US-002 | Takeoff produces editable quantities | integration | high |
| US-002 | Recalculate completes under 5s (medium BoQ) | performance | high |
| US-003 | Rates filtered by project region | integration | medium |
| US-004 | Quote selection writes audit event | e2e | high |
| US-005 | Viewer role cannot PATCH estimates | security | critical |
```

---

### 3. Validation criteria (QA Lead)

| Layer | Rule | Civil example pass? |
|-------|------|---------------------|
| L1 Pydantic | Split case lists; `performance_test_strategy` object | Yes |
| L2 Matrix | Row `story_id` ∈ BA stories | All US-001–005 |
| L2 Counts | ≥5 functional, ≥3 integration, ≥2 security (SOC2 present) | 5 / 3 / 3 |
| L2 Security trigger | NFR contains SOC2 → security cases required | Yes |
| L2 Performance | References sub-5s / uptime when in upstream | Yes |
| L2 IDs | Unique TC-* and R* ids | Yes |
| Gate score | Avg ≥ 4.0 | Target |

---

### 4. Common failure modes (QA Lead)

| Mode | Symptom | Civil scenario risk | Prevention |
|------|---------|---------------------|------------|
| v1 blob | Single `test_cases` array only | High | v2 required keys in STRICT JSON |
| Happy path only | No invalid BoQ case | High | Require negative TC-F002 style |
| Generic risks | "Bugs may occur" | Medium | Domain risks (parser, recalc) |
| Matrix gap | US-003 missing | Medium | Min rows = story count |
| No perf | Ignores sub-5s NFR | High | `performance_test_strategy` required |
| Security skip | No SOC2 tests | High | L2 regulatory trigger |
| FE/API spec | Tests for screens not in stories | Medium | `related_story_ids` on cases |
| Token overflow | 50 redundant TCs | Medium | Cap cases by complexity tier |

---

### 5. Cost estimate (QA Lead)

| Input component | Est. tokens |
|-----------------|-------------|
| System prompt | ~1,350 |
| Upstream BA (stories + NFR) + architect | ~2,000 |
| **Prompt subtotal** | **~3,350** |
| Completion (matrix + 14 cases + perf + roadmap) | ~1,100–1,400 |
| **Total** | **~4,450–4,750** |

| Model | Est. cost (USD) |
|-------|-----------------|
| gpt-4o-mini | **$0.0011–$0.0013** |

Recommend `max_output_tokens: 6144` for QA in run config (largest completion).

---

## Combined run estimate (Civil Estimation)

| Phase | Tokens | Cost (gpt-4o-mini) |
|-------|--------|---------------------|
| Discovery (actual) | 8,041 | $0.0021 |
| Backend (planned) | ~4,800 | ~$0.0011 |
| Frontend (planned) | ~4,050 | ~$0.0010 |
| QA (planned) | ~4,600 | ~$0.0012 |
| **Implementation total** | **~13,450** | **~$0.0033** |
| **Full package** | **~21,500** | **~$0.0054** |

Wall-clock (sequential discovery + parallel specialists): ~45s discovery + ~25s parallel max ≈ **~70s** per run (observed discovery 46s; specialists estimated from token/latency ratios).

---

## Pre-implementation verdict

| Criterion | Assessment |
|-----------|------------|
| Schemas cover Sprint 4A deliverables? | **Yes** — six outputs per agent map cleanly |
| Civil traceability | **Yes** — examples grounded in US-001–005 and architect services |
| Cross-agent consistency | **Yes** — FE `api_consumption_plan` aligns with BE paths |
| v1 migration risk | **High** — prompts must forbid v1-only shapes |
| Schema adjustments before 4B? | Optional: add `benchmark` endpoints if product insists on FR #4 depth; add `multi_currency` entity only if BA updated |

**Recommendation:** Proceed with Sprint 4B implementation using v2 schemas. Run Civil Estimation as first **live** specialist gate scenario after builders land.

---

## References

- [SPRINT4A_DESIGN.md](./SPRINT4A_DESIGN.md)
- [MANUAL_REVIEW_CIVIL_ESTIMATION.md](./MANUAL_REVIEW_CIVIL_ESTIMATION.md)
- [DISCOVERY_GATE_FINAL_REPORT.md](./DISCOVERY_GATE_FINAL_REPORT.md)
- `docs/reports/civil_estimation_discovery.json`
