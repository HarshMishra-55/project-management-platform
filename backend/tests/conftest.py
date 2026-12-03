import os

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["ENVIRONMENT"] = "test"
os.environ["SECRET_KEY"] = "test-secret-key-that-is-long-enough-for-hs256"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.deps import get_db
from app.db.base import Base
from app.main import app
from app import models  # noqa: F401


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)


def make_user(client, email: str, name: str = "Test User") -> dict:
    """Registers + logs in a user. Returns {'headers', 'id', 'email'}."""
    r = client.post(
        "/api/v1/auth/register", json={"email": email, "password": "Password123", "full_name": name}
    )
    assert r.status_code == 201, r.text
    r = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123"})
    assert r.status_code == 200, r.text
    body = r.json()
    return {
        "headers": {"Authorization": f"Bearer {body['access_token']}"},
        "id": body["user"]["id"],
        "email": email,
    }


@pytest.fixture()
def owner(client):
    return make_user(client, "owner@example.com", "Olivia Owner")


@pytest.fixture()
def member(client):
    return make_user(client, "member@example.com", "Max Member")


@pytest.fixture()
def outsider(client):
    return make_user(client, "outsider@example.com", "Otto Outsider")


@pytest.fixture()
def project(client, owner, member):
    """A project owned by `owner` with `member` added."""
    r = client.post("/api/v1/projects", json={"name": "Apollo"}, headers=owner["headers"])
    assert r.status_code == 201, r.text
    pid = r.json()["id"]
    r = client.post(
        f"/api/v1/projects/{pid}/members", json={"email": member["email"]}, headers=owner["headers"]
    )
    assert r.status_code == 201, r.text
    return pid
