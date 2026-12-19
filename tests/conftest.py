import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture()
def client():
    c = TestClient(app)
    c.post("/reset")
    yield c
    c.post("/reset")


@pytest.fixture()
def call(client):
    def _call(tool, caller_id, role, **args):
        return client.post(f"/tools/{tool}", json={"caller_id": caller_id, "role": role, "args": args}).json()
    return _call


def code(resp):
    assert resp["ok"] is False, resp
    return resp["error"]["code"]
