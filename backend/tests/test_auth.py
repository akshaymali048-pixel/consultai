"""
CONSULTAI Auth API Tests
========================
Purpose: Verify registration, login, and protected /me endpoint.
Why it exists: Auth is the security foundation for all tenant resources.
Dependencies: pytest, TestClient fixtures.
Future extension: Refresh rotation; logout revocation tests.
"""


def test_register_and_me(client):
    res = client.post(
        "/v1/auth/register",
        json={"email": "user@test.com", "password": "password123", "full_name": "User"},
    )
    assert res.status_code == 201
    data = res.json()
    assert "access_token" in data
    assert "workspace" in data

    headers = {"Authorization": f"Bearer {data['access_token']}"}
    me = client.get("/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "user@test.com"


def test_login(client):
    client.post(
        "/v1/auth/register",
        json={"email": "login@test.com", "password": "password123", "full_name": "Login"},
    )
    res = client.post(
        "/v1/auth/login",
        json={"email": "login@test.com", "password": "password123"},
    )
    assert res.status_code == 200
    assert res.json()["access_token"]
