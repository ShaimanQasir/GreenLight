"""Tests for the unified ApiResponse envelope, error handlers, and service probes."""

from __future__ import annotations

from fastapi.testclient import TestClient
from pydantic import BaseModel

from backend.shared.app_factory import create_service_app
from backend.shared.responses import NotFoundError, RateLimitError, created, ok


class SampleInput(BaseModel):
    count: int


def test_unified_response_envelope_and_probes() -> None:
    ready_flag = {"db": True}

    async def readiness() -> dict[str, bool]:
        return ready_flag

    app = create_service_app(title="shared-test", readiness_check=readiness)

    @app.get("/items")
    async def list_items():
        return ok(data=[{"id": 1}], message="Fetched items")

    @app.post("/items")
    async def create_item(payload: SampleInput):
        return created(data={"count": payload.count}, message="Created item")

    @app.get("/missing")
    async def missing_item():
        raise NotFoundError("Item missing")

    @app.get("/limited")
    async def limited_item():
        raise RateLimitError("Too many requests", retry_after=12)

    @app.get("/boom")
    async def boom():
        raise RuntimeError("boom")

    client = TestClient(app, raise_server_exceptions=False)

    res_ok = client.get("/items")
    assert res_ok.status_code == 200
    assert res_ok.json() == {
        "status": 200,
        "success": True,
        "message": "Fetched items",
        "data": [{"id": 1}],
    }

    res_created = client.post("/items", json={"count": 3})
    assert res_created.status_code == 201
    assert res_created.json()["success"] is True
    assert res_created.json()["data"] == {"count": 3}

    res_422 = client.post("/items", json={"count": "bad"})
    assert res_422.status_code == 422
    body_422 = res_422.json()
    assert body_422["status"] == 422
    assert body_422["success"] is False
    assert isinstance(body_422["data"], list) and len(body_422["data"]) == 1

    res_404 = client.get("/missing")
    assert res_404.status_code == 404
    assert res_404.json() == {
        "status": 404,
        "success": False,
        "message": "Item missing",
        "data": [],
    }

    res_429 = client.get("/limited")
    assert res_429.status_code == 429
    assert res_429.headers["Retry-After"] == "12"
    assert res_429.json()["success"] is False

    res_500 = client.get("/boom")
    assert res_500.status_code == 500
    assert res_500.json() == {
        "status": 500,
        "success": False,
        "message": "Internal server error",
        "data": [],
    }

    assert client.get("/health").status_code == 200
    assert client.get("/ready").status_code == 200
    ready_flag["db"] = False
    assert client.get("/ready").status_code == 503
    assert "python_info" in client.get("/metrics").text
