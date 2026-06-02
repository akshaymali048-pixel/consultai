# CONSULTAI Demo Scenarios

**Purpose:** Golden dataset for evaluating Planner, Business Analyst, and System Architect agents.  
**Integration tests:** Scenarios 1–5 are exercised in `backend/tests/test_discovery_pipeline.py`.  
**Evaluation:** See [AGENT_EVALUATION_FRAMEWORK.md](./AGENT_EVALUATION_FRAMEWORK.md).

Each scenario defines a **product idea** and **expected output themes** (not verbatim LLM text). Use these for manual review, regression comparison, and future golden-set automation.

---

## Scenario 1 — CampusBite Food Delivery

**Product idea:** Campus-focused food delivery connecting students with local restaurants and dining halls. Group ordering, real-time tracking, meal plans, scheduled orders, ratings. Peak lunch rush, mobile-first, split payments.

### Expected Planner Output

| Section | Expectations |
|---------|----------------|
| Project Classification | B2C marketplace / on-demand delivery; mobile-first; student audience |
| Complexity Analysis | High (real-time tracking, payments, peak load); drivers: logistics, payments, concurrency |
| Domain Analysis | Food delivery, campus logistics, payment compliance |
| Consultation Plan | Deliverables: consultation plan, BRD, architecture; phases for MVP vs scale |
| Shared Context | Assumptions: GPS, push notifications; constraints: PCI-ish payments, peak QPS |

### Expected BA Output

| Section | Expectations |
|---------|----------------|
| Executive Summary | Student ordering, restaurant partners, delivery tracking |
| Functional Requirements | Browse menus, cart, checkout, order tracking, group split, ratings |
| Non-Functional Requirements | Mobile performance, availability at lunch peak, payment security |
| User Stories | Student orders; restaurant accepts; driver updates status |
| Acceptance Criteria | Testable flows per story (track visible within N seconds, etc.) |

### Expected Architect Output

| Section | Expectations |
|---------|----------------|
| Architecture Overview | API + mobile clients + order/dispatch services |
| Technology Stack | React Native or Flutter, Node/Python API, PostgreSQL, Redis |
| Database Design | Users, restaurants, orders, deliveries, payments |
| Scalability | Queue for dispatch, read replicas, CDN for static |
| Security | Auth, TLS, payment tokenization, PII minimization |

---

## Scenario 2 — CareFlow Hospital Management

**Product idea:** Mid-size clinic HMS: registration, scheduling, EHR, lab orders, billing, RBAC for clinical roles. HIPAA-aligned security and audit trails.

### Expected Planner Output

| Section | Expectations |
|---------|----------------|
| Project Classification | Healthcare / regulated; enterprise; clinical + admin users |
| Complexity Analysis | High; drivers: compliance, data sensitivity, workflow complexity |
| Domain Analysis | HIPAA, PHI, audit, clinical workflows |
| Consultation Plan | Compliance-first discovery; BRD with role matrix |
| Shared Context | Assumptions: US healthcare; constraints: encryption, audit logs, RBAC |

### Expected BA Output

| Section | Expectations |
|---------|----------------|
| Executive Summary | Clinic operations digitization with compliance |
| Functional Requirements | Patient CRUD, appointments, EHR views, lab orders, billing |
| Non-Functional Requirements | HIPAA alignment, audit trail, uptime, access control |
| User Stories | Doctor charting; nurse vitals; admin scheduling |
| Acceptance Criteria | Role-based access, audit on PHI access |

### Expected Architect Output

| Section | Expectations |
|---------|----------------|
| Architecture Overview | Modular monolith or services with strict PHI boundary |
| Technology Stack | Web SPA, API, PostgreSQL, encrypted storage |
| Database Design | Patients, encounters, appointments, labs, billing entities |
| Scalability | Vertical + read scaling; batch for reports |
| Security | Encryption at rest/transit, RBAC, audit logging, session timeout |

---

## Scenario 3 — LearnSphere LMS

**Product idea:** University LMS: courses, video, quizzes, assignments, plagiarism, forums, gradebook, instructor analytics. SSO, 10k concurrent during exams.

### Expected Planner Output

| Section | Expectations |
|---------|----------------|
| Project Classification | EdTech SaaS; institutional buyers; students + instructors |
| Complexity Analysis | High; drivers: media, concurrency, assessment integrity |
| Domain Analysis | Academic integrity, accessibility, FERPA-like data |
| Consultation Plan | MVP course delivery then assessment scale |
| Shared Context | SSO (SAML/OIDC); constraints: exam load, video storage |

### Expected BA Output

| Section | Expectations |
|---------|----------------|
| Executive Summary | End-to-end teaching and learning platform |
| Functional Requirements | Course builder, content delivery, quizzes, gradebook, forums |
| Non-Functional Requirements | Exam concurrency, video latency, SSO |
| User Stories | Instructor publishes module; student submits assignment |
| Acceptance Criteria | Plagiarism check triggered; grades visible to enrolled only |

### Expected Architect Output

| Section | Expectations |
|---------|----------------|
| Architecture Overview | Content service + assessment service + identity |
| Technology Stack | Web frontend, API, object storage for media, PostgreSQL |
| Database Design | Courses, enrollments, submissions, grades |
| Scalability | CDN for video; horizontal API; queue for grading jobs |
| Security | SSO, tenant/course isolation, secure file upload |

---

## Scenario 4 — PipelineHQ CRM

**Product idea:** B2B CRM for SMB: leads, pipeline, email sequences, calendar, forecasting, dashboards, HubSpot import. Multi-tenant isolation, GDPR.

### Expected Planner Output

| Section | Expectations |
|---------|----------------|
| Project Classification | B2B SaaS; sales teams; multi-tenant |
| Complexity Analysis | Medium–high; drivers: integrations, tenancy, GDPR |
| Domain Analysis | Sales pipeline, email compliance, data residency |
| Consultation Plan | Core CRM then integrations |
| Shared Context | Multi-tenant; constraints: GDPR export/delete, workspace isolation |

### Expected BA Output

| Section | Expectations |
|---------|----------------|
| Executive Summary | SMB sales pipeline in one workspace |
| Functional Requirements | Leads, deals, stages, email sequences, import, dashboards |
| Non-Functional Requirements | Tenant isolation, GDPR, API rate limits |
| User Stories | Rep moves deal; manager forecasts; admin imports HubSpot |
| Acceptance Criteria | Data scoped to workspace; export on request |

### Expected Architect Output

| Section | Expectations |
|---------|----------------|
| Architecture Overview | Multi-tenant API with workspace_id on all rows |
| Technology Stack | React SPA, API, PostgreSQL, job queue for email |
| Database Design | Workspaces, users, leads, deals, activities |
| Scalability | Shard by tenant or large indexes on workspace_id |
| Security | Row-level tenancy, OAuth for calendar, encryption |

---

## Scenario 5 — SpendPilot Expense Tracking

**Product idea:** Startup expense SaaS: receipt OCR, card feeds, approvals, project budgets, mileage, QuickBooks export. Policy rules and monthly close.

### Expected Planner Output

| Section | Expectations |
|---------|----------------|
| Project Classification | FinOps SaaS; finance admins + employees |
| Complexity Analysis | Medium; drivers: OCR, integrations, approval workflows |
| Domain Analysis | Expense policy, accounting export, fraud prevention |
| Consultation Plan | Capture → approve → export pipeline |
| Shared Context | QuickBooks integration; constraints: receipt PII, approval chains |

### Expected BA Output

| Section | Expectations |
|---------|----------------|
| Executive Summary | Automated expense capture with policy enforcement |
| Functional Requirements | Submit expense, OCR, approvals, budgets, export |
| Non-Functional Requirements | Accuracy of OCR, audit trail, role-based approval |
| User Stories | Employee submits receipt; manager approves; finance closes month |
| Acceptance Criteria | Over-budget blocked; export includes approved only |

### Expected Architect Output

| Section | Expectations |
|---------|----------------|
| Architecture Overview | Ingestion service + policy engine + export connector |
| Technology Stack | Web/mobile, API, PostgreSQL, object storage for receipts |
| Database Design | Expenses, policies, approvals, projects, integrations |
| Scalability | Async OCR pipeline; batch export |
| Security | Least-privilege roles, encrypted receipts, API keys for accounting |

---

## Scenario 6 — ShopNest E-Commerce Marketplace

**Product idea:** Multi-vendor marketplace for handmade goods with seller storefronts, cart, checkout, reviews, and seller payouts.

### Expected Planner Output

Classification: B2C marketplace; complexity high (payments, payouts, inventory); shared context: multi-vendor trust and disputes.

### Expected BA Output

Buyer checkout, seller catalog management, payout requests, review moderation; NFRs: payment security, seller SLA.

### Expected Architect Output

Marketplace services (catalog, order, payout), shared cart DB, payment provider integration, fraud checks.

---

## Scenario 7 — HomeKey Real Estate Portal

**Product idea:** Property listing site with search filters, virtual tours, agent CRM lite, and mortgage calculator.

### Expected Planner Output

Classification: PropTech B2C; medium complexity; media-heavy listings.

### Expected BA Output

Search, listing detail, agent lead capture, saved searches; NFRs: SEO, image CDN.

### Expected Architect Output

Listing search index (Elasticsearch), media storage, lead notification service.

---

## Scenario 8 — FitPulse Fitness Tracker

**Product idea:** Mobile app for workouts, nutrition logging, wearable sync, and social challenges.

### Expected Planner Output

Classification: B2C health/fitness mobile; medium complexity; wearable APIs.

### Expected BA Output

Workout log, nutrition, challenges, social feed; NFRs: offline mode, privacy.

### Expected Architect Output

Mobile + API, time-series for metrics, push notifications, OAuth for wearables.

---

## Scenario 9 — TicketWave Event Platform

**Product idea:** Event discovery, seat selection, QR check-in, and organizer dashboards.

### Expected Planner Output

Classification: events/ticketing; high peak load at on-sale; fraud risk.

### Expected BA Output

Browse events, purchase tickets, organizer analytics, check-in; NFRs: inventory consistency.

### Expected Architect Output

Inventory locking, payment service, QR validation API, queue for on-sale spikes.

---

## Scenario 10 — StockWise Warehouse WMS

**Product idea:** Warehouse inventory with barcode scanning, pick/pack/ship, and ERP sync.

### Expected Planner Output

Classification: B2B logistics; high integration complexity; scan hardware.

### Expected BA Output

Receive stock, pick lists, ship confirmations; NFRs: accuracy, offline scanners.

### Expected Architect Output

WMS API, barcode service, ERP adapter, optimistic locking on stock.

---

## Scenario 11 — CaseVault Legal Practice

**Product idea:** Law firm case management: matters, documents, billing time entries, client portal.

### Expected Planner Output

Classification: legal/regulated; confidentiality and retention policies.

### Expected BA Output

Matter lifecycle, document upload, time billing, client read-only portal.

### Expected Architect Output

Document vault with encryption, RBAC by matter, audit on document access.

---

## Scenario 12 — PawSchedule Grooming Booking

**Product idea:** Pet grooming salon booking with staff calendars, reminders, and pet profiles.

### Expected Planner Output

Classification: local services SMB; low–medium complexity; calendar-centric.

### Expected BA Output

Book appointment, pet profile, SMS reminders, staff availability.

### Expected Architect Output

Scheduling service, notification worker, simple CRUD API.

---

## Scenario 13 — GigBridge Freelancer Marketplace

**Product idea:** Connect freelancers with projects, escrow payments, milestones, and disputes.

### Expected Planner Output

Classification: two-sided marketplace; escrow and trust complexity.

### Expected BA Output

Post project, bid, milestone release, dispute flow; NFRs: payment hold rules.

### Expected Architect Output

Escrow service, milestone state machine, messaging, KYC hook.

---

## Scenario 14 — GreenTrace Carbon Tracker

**Product idea:** Corporate sustainability dashboard tracking emissions, suppliers, and reduction goals.

### Expected Planner Output

Classification: ESG B2B; data import and reporting standards.

### Expected BA Output

Import emissions data, dashboards, goal tracking, export reports.

### Expected Architect Output

ETL pipeline, analytics warehouse, chart API, role-based org hierarchy.

---

## Scenario 15 — FaithHub Community Management

**Product idea:** Church/community app for events, donations, groups, and volunteer sign-ups.

### Expected Planner Output

Classification: nonprofit/community; donations and privacy sensitivity.

### Expected BA Output

Events, donations, small groups, volunteer shifts; NFRs: donor privacy.

### Expected Architect Output

Donation payment integration, groups module, notification service.

---

## Scenario 16 — TableFlow Restaurant POS

**Product idea:** Tablet POS for restaurants: orders, kitchen display, split bills, daily close.

### Expected Planner Output

Classification: hospitality; offline tolerance and hardware printers.

### Expected BA Output

Take order, KDS routing, payment, end-of-day report.

### Expected Architect Output

Edge-sync POS, order queue to kitchen, local cache with cloud sync.

---

## Scenario 17 — HomeLink IoT Hub

**Product idea:** Smart home hub controlling lights, thermostats, and scenes with mobile app and automations.

### Expected Planner Output

Classification: IoT consumer; device protocols and latency.

### Expected BA Output

Device pairing, scenes, automations, alerts; NFRs: low-latency control.

### Expected Architect Output

MQTT broker, device registry, rules engine, mobile gateway.

---

## Scenario 18 — CastHost Podcast Platform

**Product idea:** Podcast hosting with upload, RSS, analytics, and monetization snippets.

### Expected Planner Output

Classification: creator SaaS; media storage and CDN costs.

### Expected BA Output

Upload episode, publish RSS, listener analytics, ad markers.

### Expected Architect Output

Media transcoding pipeline, CDN delivery, analytics aggregation.

---

## Scenario 19 — DriveNow Car Rental Aggregator

**Product idea:** Compare and book rental cars across providers with unified checkout.

### Expected Planner Output

Classification: travel aggregator; third-party API dependency.

### Expected BA Output

Search availability, compare rates, book, cancel; NFRs: price accuracy SLA.

### Expected Architect Output

Aggregator API facade, provider adapters, booking idempotency.

---

## Scenario 20 — MindWell Teletherapy Platform

**Product idea:** HIPAA-oriented teletherapy with video sessions, scheduling, notes, and billing.

### Expected Planner Output

Classification: healthcare telehealth; high compliance; video quality.

### Expected BA Output

Book session, video room, clinician notes, patient intake; NFRs: HIPAA, consent.

### Expected Architect Output

Video provider integration, encrypted notes store, session scheduling, audit logs.

---

## Using this dataset

| Use case | Action |
|----------|--------|
| CI regression | Run `pytest tests/test_discovery_pipeline.py` (scenarios 1–5) |
| Manual QA | Pick 2–3 scenarios; run with live LLM; score per evaluation framework |
| Golden sets | Store approved `output_payload` JSON per scenario for diff tests |
| Product demos | Use scenarios 1, 4, or 5 for stakeholder walkthroughs |

---

*Last updated: Sprint 3 — Discovery agents only.*
