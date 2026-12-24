import httpx
import pytest
from fastapi.testclient import TestClient

from load_balancer.api import create_app


def make_client(fail=()):
    def handle(request):
        name = "Node " + chr(65 + request.url.port - 8101)
        if request.url.path == "/hello" and name in fail:
            raise httpx.ReadTimeout("demo")
        return httpx.Response(200, json={"server": name, "delay": request.url.params.get("delay_ms")})
    return TestClient(create_app(httpx.MockTransport(handle)))


def test_forward_and_pause():
    with make_client() as client:
        assert client.get("/proxy/hello?delay_ms=300").json()["delay"] == "300"
        client.put("/api/servers/1", json={"enabled": False})
        assert client.get("/proxy/hello").headers["X-Upstream"] == "Node C"


def test_timeout_retry():
    with make_client(["Node A"]) as client:
        assert client.get("/proxy/hello").json()["server"] == "Node B"
        stats = client.get("/api/stats").json()
        assert stats["servers"][0]["failures"] == 1
        assert sum(s["active"] for s in stats["servers"]) == 0


def test_bounded_retries():
    with make_client(["Node A", "Node B", "Node C"]) as client:
        assert client.get("/proxy/hello").status_code == 504
        assert client.get("/api/stats").json()["events"][0]["route"] == "Node A → Node B"


def test_all_disabled():
    with make_client() as client:
        for i in range(3):
            client.put(f"/api/servers/{i}", json={"enabled": False})
        assert client.get("/proxy/hello").status_code == 503


@pytest.mark.parametrize("policy", ["round-robin", "weighted", "least-connections", "ip-hash"])
def test_config(policy):
    with make_client() as client:
        assert client.put("/api/routing", json={"policy": policy}).status_code == 200
        assert client.get("/api/stats").json()["policy"] == policy
        assert client.get("/proxy/private").status_code == 404
