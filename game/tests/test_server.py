import pytest
from fastapi.testclient import TestClient

from game.server import create_app

ORIGIN = {"Origin": "http://localhost:8080"}


@pytest.fixture
def client(world):
    client = TestClient(create_app(world.game), base_url="http://localhost:8080")
    client.get("/api/state")
    world.game.tick()
    return client


def test_the_browser_of_the_visitor_can_start(client):
    assert client.post("/api/start", json={"kind": "visitor"}, headers=ORIGIN).json()["step"] == "getting-ready"


@pytest.mark.parametrize("headers", [
    {},
    {"Origin": "http://evil.example"},
    {"Origin": "null"},
    {"Origin": "http://evil.example:8080", "Host": "evil.example:8080"},
])
def test_other_websites_can_do_nothing(client, headers):
    assert client.post("/api/start", json={"kind": "visitor"}, headers=headers).status_code == 403


def test_another_host_name_can_read_nothing(client):
    assert client.get("/api/state", headers={"Host": "evil.example:8080"}).status_code == 403


def test_a_round_needs_the_cookie(world, client):
    client.cookies.clear()
    assert client.post("/api/start", json={"kind": "visitor"}, headers=ORIGIN).status_code == 422


def test_the_cookie_is_out_of_reach_for_scripts_and_other_sites(world):
    cookie = TestClient(create_app(world.game), base_url="http://localhost:8080").get("/api/state").headers["set-cookie"]
    assert "HttpOnly" in cookie and "SameSite=strict" in cookie


def test_what_is_not_possible_now_is_refused(client):
    for path, body in (("answer", {"cause": "a", "service": "b", "fix": "c"}), ("fix", {"attempt": 1, "fix": "a"}), ("leave", None)):
        assert client.post(f"/api/{path}", json=body, headers=ORIGIN).status_code == 409
    assert client.get("/api/evidence").status_code == 409


def test_nobody_can_start_a_round_as_something_else(client):
    assert client.post("/api/start", json={"kind": "stand-in"}, headers=ORIGIN).status_code == 422
