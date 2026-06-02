# Schema Debug Report (Sprint 3.7)

**Generated:** 2026-06-01T16:20:13.043406+00:00  
**Model:** `gpt-4o-mini`  
**Prompt version:** 1.2.0  
**Overall validation rate:** 100.0%  

## Per-agent validation rate

| Agent | Pass rate (3 scenarios) | Target |
|-------|-------------------------|--------|
| planner | 100.0% | ≥ 95% |
| business_analyst | 100.0% | ≥ 95% |
| system_architect | 100.0% | ≥ 95% |

## CampusBite Food Delivery (`food_delivery`)

### Planner

- **Execute OK:** True  
- **Parse OK:** True  
- **Validation OK:** True  
- **Top-level keys:** `['project_classification', 'complexity_assessment', 'domain_analysis', 'consultation_plan', 'shared_context', 'missing_information', 'planning_metadata']`  
- **Tokens:** 1734  

**Raw LLM response (preview):**
```json
{
  "project_classification": {
    "project_type": "b2c_saas",
    "domain": "food_delivery",
    "target_audience": "students",
    "delivery_model": "saas"
  },
  "complexity_assessment": {
    "tier": "high",
    "drivers": ["peak traffic", "payment split"],
    "estimated_effort_band": "12-16 weeks"
  },
  "domain_analysis": {
    "industry": "hospitality_tech",
    "regulatory_notes": [],
    "integration_landscape": ["payments", "meal plans"]
  },
  "consultation_plan": {
    "objectives": ["Define MVP", "Identify key features", "Establish partnerships with restaurants"],
    "phases": ["Phase 1: Discovery", "Phase 2: Design", "Phase 3: Development"],
    "deliverables": ["Business Requirements Document", "Prototype", "Technical Specifications"],
    "constraints": ["Must support peak lunch rush traffic", "Mobile-first UX"]
  },
  "shared_context": {
    "vocabulary": {},
    "assumptions": ["Students prefer mobile solutions", "Group ordering will increase user engagement"],
    "technical_constraints": ["Real-time delivery tracking", "Integration with campus dining systems"],
    "nfr_hints": ["99.9% uptime", "Fast response times"],
    "glossary": {}
  },
  "missing_information": ["Details on local restaurant partnerships", "Specific regulatory requirements for food delivery"],
  "planning_metadata": {}
}
```

### Business Analyst

- **Execute OK:** True  
- **Parse OK:** True  
- **Validation OK:** True  
- **Top-level keys:** `['brd_summary', 'functional_requirements', 'non_functional_requirements', 'stakeholder_requirements', 'user_stories', 'acceptance_criteria_global']`  
- **Tokens:** 1834  

**Raw LLM response (preview):**
```json
{
  "brd_summary": "CampusBite Food Delivery is a platform designed to connect students with local restaurants and campus dining halls, focusing on group ordering, real-time delivery tracking, and meal plan integration.",
  "functional_requirements": [
    "The platform must allow users to place group orders.",
    "Users must be able to track their deliveries in real-time.",
    "The system must integrate with campus meal plans."
  ],
  "non_functional_requirements": [
    "The platform must support peak lunch rush traffic with 99.9% uptime.",
    "The user experience must be mobile-first with fast response times."
  ],
  "stakeholder_requirements": [
    "Students need a seamless ordering experience.",
    "Local restaurants need a reliable platform to reach students."
  ],
  "user_stories": [
    {
      "id": "US-001",
      "title": "Group Ordering",
      "description": "As a student, I want to order food with my friends so that we can share the cost and enjoy meals together.",
      "acceptance_criteria": [
        "Users can create a group order with multiple items.",
        "Users can invite friends to join the group order."
      ],
      "priority": "high"
    },
    {
      "id": "US-002",
      "title": "Real-Time Delivery Tracking",
      "description": "As a student, I want to track my food delivery in real-time so that I know when to expect my order.",
      "acceptance_criteria": [
        "Users receive updates on the status of their delivery.",
        "Users can view the delivery driver's location on a map."
      ],
      "priority": "medium"
    },
    {
      "id": "US-003",
      "title": "Meal Plan Integration",
      "description": "As a student, I want to use my meal plan to pay for orders so that I can manage my budget effectively.",
      "acceptance_criteria": [
        "Users can link their meal plans to their accounts.",
        "Users can pay for orders using their meal plan balance."
      ],
      "priority": "medium"
    }
  ],
  "acceptance_criteria_global": [
    "The platform must be accessible on mobile devices.",
    "The system must handle high traffic during peak hours without performance degradation."
  ]
}
```

### System Architect

- **Execute OK:** True  
- **Parse OK:** True  
- **Validation OK:** True  
- **Top-level keys:** `['architecture_overview', 'tech_stack', 'scalability_plan', 'security_considerations', 'database_schema_description', 'services', 'infrastructure_recommendations']`  
- **Tokens:** 2090  

**Raw LLM response (preview):**
```json
{
  "architecture_overview": "CampusBite Food Delivery is a mobile-first platform designed to connect students with local restaurants and campus dining halls, focusing on group ordering, real-time delivery tracking, and meal plan integration. The system is built to handle peak traffic during lunch hours while ensuring a seamless user experience.",
  "tech_stack": {
    "frontend": "React Native",
    "backend": "Node.js",
    "database": "MongoDB"
  },
  "scalability_plan": "Utilize load balancers and microservices architecture to horizontally scale during peak traffic, ensuring 99.9% uptime.",
  "security_considerations": [
    "Data encryption in transit and at rest",
    "Secure payment processing with PCI compliance"
  ],
  "database_schema_description": "The database includes collections for users, orders, restaurants, and meal plans, allowing for efficient querying and data management.",
  "services": [
    {
      "name": "order_service",
      "responsibility": "Manage group orders and payment processing",
      "interfaces": ["REST API"]
    },
    {
      "name": "tracking_service",
      "responsibility": "Provide real-time delivery tracking",
      "interfaces": ["WebSocket"]
    },
    {
      "name": "meal_plan_service",
      "responsibility": "Integrate with campus meal plans for payment",
      "interfaces": ["REST API"]
    }
  ],
  "infrastructure_recommendations": [
    "Kubernetes for container orchestration",
    "AWS for cloud hosting and scalability",
    "Redis for caching to improve response times"
  ]
}
```


## CareFlow Hospital Management (`hospital_mgmt`)

### Planner

- **Execute OK:** True  
- **Parse OK:** True  
- **Validation OK:** True  
- **Top-level keys:** `['project_classification', 'complexity_assessment', 'domain_analysis', 'consultation_plan', 'shared_context', 'missing_information', 'planning_metadata']`  
- **Tokens:** 1719  

**Raw LLM response (preview):**
```json
{
  "project_classification": {
    "project_type": "b2b_saas",
    "domain": "healthcare",
    "target_audience": "mid-size clinics",
    "delivery_model": "saas"
  },
  "complexity_assessment": {
    "tier": "high",
    "drivers": ["HIPAA compliance", "role-based access"],
    "estimated_effort_band": "16-20 weeks"
  },
  "domain_analysis": {
    "industry": "healthcare_tech",
    "regulatory_notes": ["HIPAA compliance is mandatory"],
    "integration_landscape": ["EHR systems", "billing systems"]
  },
  "consultation_plan": {
    "objectives": ["Define system requirements", "Establish security protocols"],
    "phases": ["Phase 1: Discovery", "Phase 2: Design"],
    "deliverables": ["Requirements Specification Document", "System Architecture Diagram"],
    "constraints": ["Must comply with HIPAA regulations"]
  },
  "shared_context": {
    "vocabulary": {},
    "assumptions": ["User-friendly interface for staff", "Scalable architecture"],
    "technical_constraints": ["Must support role-based access control", "Data encryption required"],
    "nfr_hints": ["99.9% uptime", "Fast response times"],
    "glossary": {}
  },
  "missing_information": ["Specific integration requirements with existing systems", "Detailed user roles and permissions"],
  "planning_metadata": {}
}
```

### Business Analyst

- **Execute OK:** True  
- **Parse OK:** True  
- **Validation OK:** True  
- **Top-level keys:** `['brd_summary', 'functional_requirements', 'non_functional_requirements', 'stakeholder_requirements', 'user_stories', 'acceptance_criteria_global']`  
- **Tokens:** 1895  

**Raw LLM response (preview):**
```json
{
  "brd_summary": "CareFlow Hospital Management is a comprehensive hospital management system designed for mid-size clinics, focusing on patient registration, appointment scheduling, electronic health records, lab orders, billing, and role-based access for medical staff, ensuring HIPAA compliance.",
  "functional_requirements": [
    "The system must allow for patient registration and management.",
    "The system must enable appointment scheduling for patients and doctors.",
    "The system must provide electronic health records management.",
    "The system must facilitate lab orders and results tracking.",
    "The system must include billing functionalities for patient services.",
    "The system must support role-based access for doctors, nurses, and admin staff."
  ],
  "non_functional_requirements": [
    "The system must comply with HIPAA regulations for data security.",
    "The system must ensure 99.9% uptime and fast response times."
  ],
  "stakeholder_requirements": [
    "Doctors need access to patient records and appointment schedules.",
    "Nurses require the ability to update patient information and lab orders.",
    "Admin staff must manage patient registrations and billing processes."
  ],
  "user_stories": [
    {
      "id": "US-001",
      "title": "Patient Registration",
      "description": "As an admin staff, I want to register new patients in the system so that they can book appointments and receive care.",
      "acceptance_criteria": [
        "Given I am on the registration page, when I enter patient details and submit, then the patient should be registered successfully."
      ],
      "priority": "high"
    },
    {
      "id": "US-002",
      "title": "Appointment Scheduling",
      "description": "As a doctor, I want to schedule appointments with patients so that I can manage my time effectively.",
      "acceptance_criteria": [
        "Given I am logged in as a doctor, when I select a patient and choose a time slot, then the appointment should be scheduled."
      ],
      "priority": "high"
    },
    {
      "id": "US-003",
      "title": "Electronic Health Records Management",
      "description": "As a nurse, I want to access and update electronic health records so that patient information is always current.",
      "acceptance_criteria": [
        "Given I am viewing a patient's record, when I update their health information and save, then the changes should be reflected in the system."
      ],
      "priority": "
... [truncated]
```

### System Architect

- **Execute OK:** True  
- **Parse OK:** True  
- **Validation OK:** True  
- **Top-level keys:** `['architecture_overview', 'tech_stack', 'scalability_plan', 'security_considerations', 'database_schema_description', 'services', 'infrastructure_recommendations']`  
- **Tokens:** 2209  

**Raw LLM response (preview):**
```json
{
  "architecture_overview": "CareFlow Hospital Management is a SaaS solution designed for mid-size clinics, focusing on patient registration, appointment scheduling, electronic health records, lab orders, billing, and role-based access, ensuring compliance with HIPAA regulations.",
  "tech_stack": {
    "frontend": "React",
    "backend": "Node.js",
    "database": "PostgreSQL"
  },
  "scalability_plan": "The system will implement horizontal scaling to handle increased user load and data volume, utilizing cloud services for dynamic resource allocation.",
  "security_considerations": [
    "Data encryption in transit and at rest",
    "Role-based access control"
  ],
  "database_schema_description": "The database will include tables for users, patients, appointments, health records, lab orders, and billing information, ensuring normalization and compliance with HIPAA.",
  "services": [
    {
      "name": "user_management",
      "responsibility": "Manage user roles and authentication",
      "interfaces": ["REST API"]
    },
    {
      "name": "patient_management",
      "responsibility": "Handle patient registration and information updates",
      "interfaces": ["REST API"]
    },
    {
      "name": "appointment_scheduling",
      "responsibility": "Manage appointment bookings and notifications",
      "interfaces": ["REST API"]
    },
    {
      "name": "health_records",
      "responsibility": "Manage electronic health records and updates",
      "interfaces": ["REST API"]
    },
    {
      "name": "billing",
      "responsibility": "Handle billing processes and payment tracking",
      "interfaces": ["REST API"]
    }
  ],
  "infrastructure_recommendations": [
    "Use Docker for containerization",
    "Implement CI/CD pipelines for continuous integration and deployment",
    "Utilize cloud services for hosting and scalability"
  ]
}
```


## PipelineHQ CRM (`crm_saas`)

### Planner

- **Execute OK:** True  
- **Parse OK:** True  
- **Validation OK:** True  
- **Top-level keys:** `['project_classification', 'complexity_assessment', 'domain_analysis', 'consultation_plan', 'shared_context', 'missing_information', 'planning_metadata']`  
- **Tokens:** 1713  

**Raw LLM response (preview):**
```json
{
  "project_classification": {
    "project_type": "b2b_saas",
    "domain": "crm",
    "target_audience": "SMB sales teams",
    "delivery_model": "saas"
  },
  "complexity_assessment": {
    "tier": "medium",
    "drivers": ["multi-tenant architecture", "GDPR compliance"],
    "estimated_effort_band": "8-12 weeks"
  },
  "domain_analysis": {
    "industry": "software",
    "regulatory_notes": ["GDPR compliance required"],
    "integration_landscape": ["HubSpot"]
  },
  "consultation_plan": {
    "objectives": ["Define MVP features", "Establish compliance requirements"],
    "phases": ["Phase 1: Discovery", "Phase 2: Design"],
    "deliverables": ["Requirements Document", "Compliance Checklist"],
    "constraints": ["GDPR compliance", "Multi-tenant architecture"]
  },
  "shared_context": {
    "vocabulary": {},
    "assumptions": ["Users will require calendar integration", "Email sequences are essential for sales"],
    "technical_constraints": ["Must support multi-tenant architecture", "Integration with HubSpot"],
    "nfr_hints": ["Data security and privacy", "Scalability for SMBs"],
    "glossary": {}
  },
  "missing_information": ["Specific features for lead capture", "Details on deal forecasting requirements"],
  "planning_metadata": {}
}
```

### Business Analyst

- **Execute OK:** True  
- **Parse OK:** True  
- **Validation OK:** True  
- **Top-level keys:** `['brd_summary', 'functional_requirements', 'non_functional_requirements', 'stakeholder_requirements', 'user_stories', 'acceptance_criteria_global']`  
- **Tokens:** 1891  

**Raw LLM response (preview):**
```json
{
  "brd_summary": "PipelineHQ CRM is a B2B SaaS solution designed for SMB sales teams, offering features such as lead capture, pipeline stages, email sequences, calendar integration, deal forecasting, team dashboards, and HubSpot import, while ensuring multi-tenant workspace isolation and GDPR compliance.",
  "functional_requirements": [
    "Lead capture functionality to gather and manage potential customer information.",
    "Pipeline stages to track the progress of deals through various stages.",
    "Email sequences to automate communication with leads and customers.",
    "Calendar integration for scheduling and managing appointments.",
    "Deal forecasting tools to predict sales outcomes based on current pipeline data.",
    "Team dashboards for performance tracking and reporting.",
    "Import functionality for migrating data from HubSpot."
  ],
  "non_functional_requirements": [
    "Ensure GDPR compliance to protect user data and privacy.",
    "Implement multi-tenant architecture to support multiple clients securely."
  ],
  "stakeholder_requirements": [
    "Sales teams need an efficient way to manage leads and track sales activities.",
    "Management requires insights into team performance and sales forecasts."
  ],
  "user_stories": [
    {
      "id": "US-001",
      "title": "Capture leads",
      "description": "As a sales representative, I want to capture leads through a web form so that I can manage potential customers effectively.",
      "acceptance_criteria": [
        "Given I am on the lead capture page, when I fill out the form and submit, then the lead should be saved in the CRM."
      ],
      "priority": "high"
    },
    {
      "id": "US-002",
      "title": "Track pipeline stages",
      "description": "As a sales manager, I want to visualize the pipeline stages so that I can monitor the progress of deals.",
      "acceptance_criteria": [
        "Given I am on the pipeline dashboard, when I view the stages, then I should see all active deals categorized by their current stage."
      ],
      "priority": "medium"
    },
    {
      "id": "US-003",
      "title": "Automate email sequences",
      "description": "As a sales representative, I want to set up email sequences so that I can automate follow-ups with leads.",
      "acceptance_criteria": [
        "Given I have created an email sequence, when I assign it to a lead, then the emails should be sent automatically based on the defined schedule."
      ],
      "priorit
... [truncated]
```

### System Architect

- **Execute OK:** True  
- **Parse OK:** True  
- **Validation OK:** True  
- **Top-level keys:** `['architecture_overview', 'tech_stack', 'scalability_plan', 'security_considerations', 'database_schema_description', 'services', 'infrastructure_recommendations']`  
- **Tokens:** 2274  

**Raw LLM response (preview):**
```json
{
  "architecture_overview": "PipelineHQ CRM is a B2B SaaS solution tailored for SMB sales teams, featuring lead capture, pipeline management, email automation, calendar integration, deal forecasting, team dashboards, and HubSpot data import, all while ensuring multi-tenant workspace isolation and compliance with GDPR.",
  "tech_stack": {
    "frontend": "React",
    "backend": "Node.js",
    "database": "PostgreSQL"
  },
  "scalability_plan": "Implement horizontal scaling to accommodate increasing user load and data volume, ensuring performance remains optimal for SMBs.",
  "security_considerations": [
    "Data encryption at rest and in transit",
    "Regular security audits and compliance checks"
  ],
  "database_schema_description": "The database will include tables for users, leads, deals, email sequences, and activity logs, ensuring multi-tenant data isolation.",
  "services": [
    {
      "name": "lead_service",
      "responsibility": "Manage lead capture and tracking",
      "interfaces": ["REST API"]
    },
    {
      "name": "pipeline_service",
      "responsibility": "Handle pipeline stages and deal tracking",
      "interfaces": ["REST API"]
    },
    {
      "name": "email_service",
      "responsibility": "Automate email sequences and communications",
      "interfaces": ["REST API"]
    },
    {
      "name": "calendar_service",
      "responsibility": "Integrate calendar functionalities for scheduling",
      "interfaces": ["REST API"]
    },
    {
      "name": "forecasting_service",
      "responsibility": "Provide deal forecasting and analytics",
      "interfaces": ["REST API"]
    },
    {
      "name": "dashboard_service",
      "responsibility": "Generate team performance dashboards",
      "interfaces": ["REST API"]
    },
    {
      "name": "hubspot_import_service",
      "responsibility": "Facilitate data import from HubSpot",
      "interfaces": ["REST API"]
    }
  ],
  "infrastructure_recommendations": [
    "Kubernetes for container orchestration",
    "AWS for cloud hosting and scalability",
    "Docker for containerization"
  ]
}
```

---
*Full JSON: docs/reports/schema_debug_results.json*
