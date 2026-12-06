import uuid

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_register_login_me_and_saved_flow() -> None:
    email = f"test-{uuid.uuid4().hex[:10]}@szczecin.events"
    password = "testpass1234"

    register = client.post(
        "/api/auth/register",
        json={"email": email, "password": password, "display_name": "Tester", "locale": "pl"},
    )
    assert register.status_code in (200, 201), register.text
    token = register.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == email

    login = client.post("/api/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200
    assert login.json()["access_token"]

    events = client.get("/api/events", params={"page_size": 1})
    assert events.status_code == 200
    items = events.json()["items"]
    if not items:
        return
    event_id = items[0]["id"]

    saved = client.post(f"/api/me/events/{event_id}/interactions", headers=headers, json={"type": "save"})
    assert saved.status_code in (200, 204)

    ids = client.get("/api/me/saved/ids", headers=headers)
    assert ids.status_code == 200
    assert event_id in ids.json()["event_ids"]

    feed = client.get("/api/me/feed", headers=headers)
    assert feed.status_code == 200
    assert isinstance(feed.json(), list)

    similar = client.get(f"/api/events/{event_id}/similar")
    assert similar.status_code == 200
    assert isinstance(similar.json(), list)

    unsave = client.delete(f"/api/me/events/{event_id}/save", headers=headers)
    assert unsave.status_code in (200, 204)


def test_stats_endpoint() -> None:
    response = client.get("/api/stats")
    assert response.status_code == 200
    body = response.json()
    assert "events_total" in body
    assert "sources" in body
    assert isinstance(body["sources"], list)


def test_assistant_status() -> None:
    response = client.get("/api/assistant/status")
    assert response.status_code == 200
    assert "enabled" in response.json()


def test_event_detail_has_structured_description() -> None:
    listing = client.get("/api/events", params={"page_size": 20})
    assert listing.status_code == 200
    for item in listing.json()["items"]:
        detail = client.get(f"/api/events/{item['id']}")
        assert detail.status_code == 200
        body = detail.json()
        assert "description_blocks" in body
        if body.get("description") and len(body["description"]) > 120:
            assert isinstance(body["description_blocks"], list)
            return
