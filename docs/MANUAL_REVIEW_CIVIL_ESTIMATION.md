# Manual Review — AI-Powered Civil Estimation SaaS

**Consultation run:** 2026-06-01  
**Pipeline:** OpenAI-enabled discovery (`v2-phase2-discovery`) — Planner → Business Analyst → System Architect  
**Model:** `gpt-4o-mini`  
**Run ID:** `6ed3d23b-5138-4b56-ba28-46835c4a77c7`  
**Project ID:** `0c0b3941-99fa-4b3f-92fa-26b5229b3d6b`  
**Runtime:** 45.8 s  

**Persistence**

| Store | Location |
|-------|----------|
| Artifacts + executions + LLM usage | `docs/reports/civil_estimation_run.db` (SQLite fallback; Postgres unavailable in local env) |
| Exported package snapshot | `docs/reports/civil_estimation_discovery.json` |

**Agents executed:** Planner → Business Analyst → System Architect (no specialist agents).

---

## 1. Consultation Plan

**Classification:** B2B SaaS · domain `construction_tech` · audience: chief estimators, quantity surveyors, project managers · delivery: SaaS.

**Complexity:** High — drivers: AI integration, data import/export, role-based access · effort band **16–20 weeks**.

**Objectives**

- Define MVP
- Identify key integrations
- Establish user roles and permissions

**Phases**

- Phase 1: Discovery
- Phase 2: Design
- Phase 3: Development

**Deliverables**

- MVP specifications
- Integration plan
- User role definitions

**Constraints**

- Must comply with SOC2 security standards
- Limited budget for initial development

**Domain analysis**

- Industry: construction
- Regulatory notes: compliance with local construction regulations
- Integrations: ERP systems, accounting software

**Open questions (planner)**

- Specific regulatory requirements for different regions
- Detailed user feedback on current estimation processes

*Artifact:* `consultation_plan` (see also Shared Context below).

---

## 2. Executive Summary

The consultation targets a **B2B SaaS platform** that helps civil and construction firms produce **AI-assisted cost estimates**. The product idea emphasizes BoQ import (PDF/Excel), quantity takeoff assistance, regional rate libraries, bid benchmarking, subcontractor quote comparison, margin/contingency modeling, multi-currency support, collaboration workflows, RBAC, audit trails, ERP/accounting integration, and exports (CSV/PDF).

The Planner framed the effort as a **high-complexity** discovery-to-build cycle (~16–20 weeks) with SOC2 and multi-tenant isolation as first-class constraints. The BA and Architect outputs align on core estimation workflows (import → takeoff → rates → quotes → RBAC) while leaving some idea-level capabilities (multi-currency, margin modeling, ERP connectors) implicit or under-specified in functional requirements.

---

## 3. BRD Summary

The AI-Powered Civil Estimation SaaS is designed to help civil engineering and construction firms generate project cost estimates using AI. It targets chief estimators, quantity surveyors, and project managers with BoQ import, automated quantity takeoff, regional material/labor rate libraries, historical bid benchmarking, subcontractor quote comparison, and margin-oriented cost analysis. The BRD stresses role-based access, audit trails, ERP/accounting integration, and SOC2-aligned security with tenant isolation for multi-branch firms.

**Functional requirements (5)**

1. Import bill-of-quantities from PDF and Excel formats.
2. Provide automated quantity takeoff assistance for project estimates.
3. Maintain regional material and labor rate libraries for accurate cost estimation.
4. Enable historical bid benchmarking for comparative analysis.
5. Facilitate subcontractor quote comparison to optimize bidding processes.

**Non-functional requirements (4)**

1. Ensure 99.5% uptime for the SaaS platform.
2. Achieve sub-5 seconds for estimate recalculation on medium bill-of-quantities.
3. Comply with SOC2 security standards to protect sensitive data.
4. Implement tenant isolation to support multi-branch construction firms.

**Stakeholder requirements (3)**

- Chief estimators need accurate and timely project cost estimates.
- Quantity surveyors require access to historical data for benchmarking.
- Project managers need collaboration tools to streamline the estimation process.

**Global acceptance criteria**

- All user actions are logged for audit purposes.
- Data retention policies are in place to comply with local regulations.

---

## 4. User Stories

| ID | Title | Role | Priority |
|----|-------|------|----------|
| US-001 | Import Bill-of-Quantities | Chief estimator | high |
| US-002 | Automated Quantity Takeoff | Quantity surveyor | high |
| US-003 | Access Regional Rate Libraries | Project manager | medium |
| US-004 | Subcontractor Quote Comparison | Chief estimator | high |
| US-005 | Role-Based Access Control | Admin | critical |

### US-001 — Import Bill-of-Quantities

As a chief estimator, I want to import bill-of-quantities from PDF and Excel files so that I can quickly start the estimation process.

**Acceptance criteria**

- Given a valid PDF or Excel file, When I upload the file, Then the system should extract the bill-of-quantities accurately.
- Given an imported bill-of-quantities, When I review the data, Then all quantities should be displayed correctly in the estimation interface.
- Given an error in the file format, When I attempt to upload, Then the system should provide a clear error message indicating the issue.

### US-002 — Automated Quantity Takeoff

As a quantity surveyor, I want automated quantity takeoff assistance so that I can reduce manual errors and save time.

**Acceptance criteria**

- Given a project drawing, When I initiate the quantity takeoff, Then the system should automatically calculate quantities based on the drawing.
- Given the calculated quantities, When I review them, Then I should be able to edit any discrepancies before finalizing.
- Given the finalized quantities, When I generate the report, Then it should include all calculated items with their respective quantities.

### US-003 — Access Regional Rate Libraries

As a project manager, I want to access regional material and labor rate libraries so that I can ensure accurate cost estimates.

**Acceptance criteria**

- Given my project location, When I access the rate library, Then I should see the relevant material and labor rates for that region.
- Given the rate library, When I select a material, Then the system should display the current market rate.
- Given an update in regional rates, When I refresh the library, Then the system should reflect the latest rates available.

### US-004 — Subcontractor Quote Comparison

As a chief estimator, I want to compare subcontractor quotes so that I can select the best option for my project.

**Acceptance criteria**

- Given multiple subcontractor quotes, When I input the quotes into the system, Then I should see a comparative analysis of all quotes.
- Given the comparative analysis, When I review the details, Then I should be able to identify the lowest and highest quotes easily.
- Given a selected subcontractor, When I confirm the choice, Then the system should log the decision for audit purposes.

### US-005 — Role-Based Access Control

As an admin, I want to set role-based access for users so that I can control who can view and edit project estimates.

**Acceptance criteria**

- Given a user profile, When I assign a role, Then the system should restrict access based on that role's permissions.
- Given a user with limited access, When they attempt to view restricted data, Then the system should deny access and show an error message.
- Given an admin change in roles, When I update a user's role, Then the system should immediately reflect the new permissions.

---

## 5. Architecture Summary

The platform is described as an **AI-enhanced estimation SaaS** with microservices-style decomposition, SOC2-oriented security, and RBAC.

**Technology stack**

| Layer | Choice |
|-------|--------|
| Frontend | React |
| Backend | Node.js |
| Database | PostgreSQL |

**Services (5)**

| Service | Responsibility |
|---------|----------------|
| `estimation_service` | Core estimation logic, quantity takeoff, cost calculations |
| `user_management_service` | Roles, permissions, authentication |
| `data_import_service` | BoQ import from PDF/Excel |
| `rate_library_service` | Regional material and labor rate libraries |
| `quote_comparison_service` | Subcontractor quote comparison and analysis |

All services expose **REST APIs**.

**Scalability:** Horizontal scaling via microservices as user demand and data processing grow.

**Security (architect):** TLS in transit; RBAC for permissions.

---

## 6. Database Design Summary

The architect provides a **conceptual schema** (not DDL):

**Entities / tables:** users, projects, bill-of-quantities, material rates, labor rates, subcontractor quotes, audit logs.

This supports import, estimation, rate lookup, quote comparison, and audit requirements from the BRD. A logical next step for implementation would be normalization (tenants/branches, BoQ line items, rate versions, quote versions) and indexing for recalculation performance (sub-5s NFR).

---

## 7. Infrastructure Summary

**Recommendations**

1. Use Docker for containerization of services.
2. Implement CI/CD pipelines for automated deployment.
3. Utilize cloud services for hosting to ensure high availability and scalability.

These align with the 99.5% uptime and tenant-isolation NFRs but do not specify a cloud vendor, observability stack, or secrets management.

---

## 8. Cost and Token Usage

| Agent | Provider | Model | Prompt | Completion | Total | Cost (USD) | Time (ms) |
|-------|----------|-------|--------|------------|-------|------------|-----------|
| Planner | openai | gpt-4o-mini | 1,497 | 362 | 1,859 | $0.000442 | 12,357 |
| Business Analyst | openai | gpt-4o-mini | 1,977 | 1,151 | 3,128 | $0.000987 | 21,200 |
| System Architect | openai | gpt-4o-mini | 2,574 | 480 | 3,054 | $0.000674 | 11,962 |
| **Total** | | | **6,048** | **1,993** | **8,041** | **$0.002103** | **45,519** |

**Artifacts persisted (8 types):** `consultation_plan`, `shared_context`, `brd`, `user_stories`, `architecture_doc`, `database_schema`, `infrastructure_plan`, `consultation_package`.

---

## 9. Overall Quality Assessment

**Automated rubric scores (1–5, discovery gate heuristic)**

| Agent | Average | Categories |
|-------|---------|------------|
| Planner | **4.59** | Domain 5.0 · Complexity 4.75 · Context 4.3 · Requirement discovery 4.3 |
| Business Analyst | **4.42** | FR 4.5 · NFR 4.65 · Stories 4.5 · AC 4.05 |
| System Architect | **4.37** | Tech 4.75 · Arch quality 5.0 · DB 4.2 · Scalability 4.2 · Security **3.7** |

**Critical hallucinations:** None flagged.

**Schema validation:** All three agents returned JSON matching Pydantic contracts; artifacts generated successfully.

### Strengths

- **Domain fit:** Outputs consistently reference construction, BoQ, estimation, bids, and estimators.
- **BA depth:** Five user stories with three Given/When/Then acceptance criteria each; BRD summary is substantive (~120+ words).
- **Architecture cohesion:** Five services map cleanly to BA functional requirements.
- **NFR grounding:** 99.5% uptime, sub-5s recalculation, SOC2, and tenant isolation appear in planner, BA, and architect layers.

### Gaps vs product idea (manual review)

| Idea capability | Covered? | Notes |
|-----------------|----------|-------|
| Multi-currency | Partial | Mentioned in planner technical constraints; no FR/story |
| Margin / contingency modeling | Weak | BRD summary mentions margin; no FR or story |
| ERP/accounting integration | Partial | Planner integration landscape only |
| CSV/PDF export | Missing | Not in FR or stories |
| Estimator collaboration workflows | Weak | Stakeholder line only |
| AI/ML pipeline detail | Weak | Assumed; no data/ML architecture |
| Regional compliance detail | Open | Correctly listed under `missing_information` |

### Architect notes

- **Security score (3.7):** Only TLS + RBAC listed — consider encryption at rest, secrets management, audit log immutability, and SOC2 control mapping in a follow-up pass.
- **Stack choice:** Node.js/React/PostgreSQL is reasonable; may diverge from other CONSULTAI reference stacks — validate against org standards before build.
- **Database:** High-level entity list only; needs ERD and migration strategy for implementation.

### Verdict

**Suitable for discovery sign-off** and downstream specialist agents (backend/frontend/QA), with a **targeted refinement pass** on integrations (ERP), financial modeling (margin/contingency/multi-currency), exports, and security depth before implementation sprint planning.

---

*Full structured outputs: `docs/reports/civil_estimation_discovery.json`*
