"""
CONSULTAI Project API Tests
===========================
Purpose: Verify project CRUD within workspace tenancy.
Why it exists: Projects are the primary user-owned resource.
Dependencies: auth_headers fixture.
Future extension: Forbidden cross-workspace access tests.
"""


def test_create_and_get_project(client, auth_headers):
    headers, workspace_id = auth_headers
    res = client.post(
        f"/v1/workspaces/{workspace_id}/projects",
        headers=headers,
        json={
            "title": "CampusEats",
            "product_idea": "Build an AI-powered food delivery application for college students with real-time tracking.",
        },
    )
    assert res.status_code == 201
    project_id = res.json()["id"]

    get_res = client.get(f"/v1/projects/{project_id}", headers=headers)
    assert get_res.status_code == 200
    assert get_res.json()["title"] == "CampusEats"
