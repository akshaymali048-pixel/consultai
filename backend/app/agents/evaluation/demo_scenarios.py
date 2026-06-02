"""
CONSULTAI Demo Scenarios — Sprint 3.5 quality gate dataset (20 projects).
Source of truth for discovery validation runs; mirrored in docs/DEMO_SCENARIOS.md.
"""

from typing import TypedDict


class DemoScenario(TypedDict):
    id: str
    title: str
    product_idea: str
    domain_keywords: list[str]


DEMO_SCENARIOS: list[DemoScenario] = [
    {
        "id": "food_delivery",
        "title": "CampusBite Food Delivery",
        "product_idea": (
            "A campus-focused food delivery platform connecting students with local restaurants "
            "and campus dining halls. Features include group ordering, real-time delivery tracking, "
            "meal plan integration, scheduled orders, and ratings. Must support peak lunch rush "
            "traffic, mobile-first UX, and payment split among roommates."
        ),
        "domain_keywords": ["food", "delivery", "restaurant", "campus", "order", "payment"],
    },
    {
        "id": "hospital_mgmt",
        "title": "CareFlow Hospital Management",
        "product_idea": (
            "A hospital management system for mid-size clinics covering patient registration, "
            "appointment scheduling, electronic health records, lab orders, billing, and "
            "role-based access for doctors, nurses, and admin staff. HIPAA-aligned security "
            "and audit trails are mandatory."
        ),
        "domain_keywords": ["hospital", "patient", "hipaa", "clinical", "ehr", "appointment"],
    },
    {
        "id": "lms_platform",
        "title": "LearnSphere LMS",
        "product_idea": (
            "A learning management platform for universities with course creation, video lectures, "
            "quizzes, assignment submission, plagiarism checks, discussion forums, gradebook, and "
            "analytics for instructors. Supports SSO and 10k concurrent students during exams."
        ),
        "domain_keywords": ["learning", "course", "student", "instructor", "exam", "sso"],
    },
    {
        "id": "crm_saas",
        "title": "PipelineHQ CRM",
        "product_idea": (
            "A B2B CRM SaaS for SMB sales teams with lead capture, pipeline stages, email sequences, "
            "calendar integration, deal forecasting, team dashboards, and HubSpot import. "
            "Multi-tenant workspace isolation and GDPR compliance required."
        ),
        "domain_keywords": ["crm", "lead", "pipeline", "sales", "gdpr", "tenant"],
    },
    {
        "id": "expense_saas",
        "title": "SpendPilot Expense Tracking",
        "product_idea": (
            "An expense tracking SaaS for startups with receipt OCR, corporate card feeds, "
            "approval workflows, per-project budgets, mileage logging, and export to QuickBooks. "
            "Finance admins need policy rules and monthly close reports."
        ),
        "domain_keywords": ["expense", "receipt", "approval", "budget", "finance", "quickbooks"],
    },
    {
        "id": "ecommerce_marketplace",
        "title": "ShopNest E-Commerce Marketplace",
        "product_idea": (
            "Multi-vendor marketplace for handmade goods with seller storefronts, cart, checkout, "
            "reviews, and seller payouts."
        ),
        "domain_keywords": ["marketplace", "vendor", "seller", "checkout", "payout", "review"],
    },
    {
        "id": "real_estate",
        "title": "HomeKey Real Estate Portal",
        "product_idea": (
            "Property listing site with search filters, virtual tours, agent CRM lite, "
            "and mortgage calculator."
        ),
        "domain_keywords": ["property", "listing", "real estate", "mortgage", "agent", "search"],
    },
    {
        "id": "fitness_tracker",
        "title": "FitPulse Fitness Tracker",
        "product_idea": (
            "Mobile app for workouts, nutrition logging, wearable sync, and social challenges."
        ),
        "domain_keywords": ["workout", "fitness", "nutrition", "wearable", "challenge", "health"],
    },
    {
        "id": "event_ticketing",
        "title": "TicketWave Event Platform",
        "product_idea": (
            "Event discovery, seat selection, QR check-in, and organizer dashboards."
        ),
        "domain_keywords": ["event", "ticket", "seat", "check-in", "organizer", "qr"],
    },
    {
        "id": "warehouse_wms",
        "title": "StockWise Warehouse WMS",
        "product_idea": (
            "Warehouse inventory with barcode scanning, pick/pack/ship, and ERP sync."
        ),
        "domain_keywords": ["warehouse", "inventory", "barcode", "pick", "ship", "erp"],
    },
    {
        "id": "legal_case_mgmt",
        "title": "CaseVault Legal Practice",
        "product_idea": (
            "Law firm case management: matters, documents, billing time entries, client portal."
        ),
        "domain_keywords": ["legal", "matter", "case", "document", "billing", "client"],
    },
    {
        "id": "pet_grooming",
        "title": "PawSchedule Grooming Booking",
        "product_idea": (
            "Pet grooming salon booking with staff calendars, reminders, and pet profiles."
        ),
        "domain_keywords": ["pet", "grooming", "appointment", "salon", "calendar", "reminder"],
    },
    {
        "id": "freelancer_marketplace",
        "title": "GigBridge Freelancer Marketplace",
        "product_idea": (
            "Connect freelancers with projects, escrow payments, milestones, and disputes."
        ),
        "domain_keywords": ["freelancer", "escrow", "milestone", "project", "bid", "dispute"],
    },
    {
        "id": "carbon_tracker",
        "title": "GreenTrace Carbon Tracker",
        "product_idea": (
            "Corporate sustainability dashboard tracking emissions, suppliers, and reduction goals."
        ),
        "domain_keywords": ["emissions", "carbon", "sustainability", "supplier", "esg", "dashboard"],
    },
    {
        "id": "community_church",
        "title": "FaithHub Community Management",
        "product_idea": (
            "Church/community app for events, donations, groups, and volunteer sign-ups."
        ),
        "domain_keywords": ["church", "community", "donation", "volunteer", "event", "group"],
    },
    {
        "id": "restaurant_pos",
        "title": "TableFlow Restaurant POS",
        "product_idea": (
            "Tablet POS for restaurants: orders, kitchen display, split bills, daily close."
        ),
        "domain_keywords": ["pos", "restaurant", "kitchen", "order", "bill", "tablet"],
    },
    {
        "id": "iot_smart_home",
        "title": "HomeLink IoT Hub",
        "product_idea": (
            "Smart home hub controlling lights, thermostats, and scenes with mobile app and automations."
        ),
        "domain_keywords": ["iot", "smart home", "thermostat", "automation", "device", "scene"],
    },
    {
        "id": "podcast_hosting",
        "title": "CastHost Podcast Platform",
        "product_idea": (
            "Podcast hosting with upload, RSS, analytics, and monetization snippets."
        ),
        "domain_keywords": ["podcast", "rss", "episode", "audio", "analytics", "hosting"],
    },
    {
        "id": "car_rental",
        "title": "DriveNow Car Rental Aggregator",
        "product_idea": (
            "Compare and book rental cars across providers with unified checkout."
        ),
        "domain_keywords": ["rental", "car", "booking", "aggregator", "provider", "compare"],
    },
    {
        "id": "teletherapy",
        "title": "MindWell Teletherapy Platform",
        "product_idea": (
            "HIPAA-oriented teletherapy with video sessions, scheduling, notes, and billing."
        ),
        "domain_keywords": ["therapy", "hipaa", "video", "session", "clinician", "patient"],
    },
]
