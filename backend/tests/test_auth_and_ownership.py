
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.database.connection import Base, get_db
from app.database import models  # noqa: F401


@pytest.fixture
def client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(bind=engine)

    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
    )

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    original_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    app.dependency_overrides.update(original_overrides)

    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def register_user(client, email, password="SecurePass123"):
    return client.post(
        "/api/auth/register",
        json={"email": email, "password": password},
    )


def login_user(client, email, password="SecurePass123"):
    response = client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
    )
    assert response.status_code == 200
    return response.json()["access_token"]


def auth_headers(token):
    return {"Authorization": f"Bearer {token}"}


def test_user_registration(client):
    response = register_user(
        client,
        "first@example.com",
    )

    assert response.status_code == 201
    assert response.json()["email"] == "first@example.com"
    assert response.json()["token_type"] == "bearer"
    assert response.json()["access_token"]


def test_duplicate_registration_is_rejected(client):
    register_user(client, "duplicate@example.com")

    response = register_user(client, "duplicate@example.com")

    assert response.status_code == 409


def test_login_with_valid_credentials(client):
    register_user(client, "login@example.com")

    response = client.post(
        "/api/auth/login",
        json={
            "email": "login@example.com",
            "password": "SecurePass123",
        },
    )

    assert response.status_code == 200
    assert response.json()["access_token"]


def test_login_with_invalid_password_is_rejected(client):
    register_user(client, "login-fail@example.com")

    response = client.post(
        "/api/auth/login",
        json={
            "email": "login-fail@example.com",
            "password": "WrongPassword123",
        },
    )

    assert response.status_code == 401


def test_current_user_endpoint(client):
    register_user(client, "me@example.com")
    token = login_user(client, "me@example.com")

    response = client.get(
        "/api/auth/me",
        headers=auth_headers(token),
    )

    assert response.status_code == 200
    assert response.json()["email"] == "me@example.com"


def test_protected_endpoints_reject_unauthenticated_requests(client):
    thread_response = client.get("/api/threads")
    research_response = client.post(
        "/api/research/ask",
        json={"question": "Explain data protection."},
    )

    assert thread_response.status_code == 401
    assert research_response.status_code == 401


def test_invalid_token_is_rejected(client):
    response = client.get(
        "/api/threads",
        headers=auth_headers("invalid-token"),
    )

    assert response.status_code == 401


def test_users_cannot_access_each_others_threads(client):
    register_user(client, "owner@example.com")
    register_user(client, "other@example.com")

    owner_token = login_user(client, "owner@example.com")
    other_token = login_user(client, "other@example.com")

    create_response = client.post(
        "/api/threads",
        json={"title": "Private Research"},
        headers=auth_headers(owner_token),
    )

    assert create_response.status_code == 200
    thread_id = create_response.json()["id"]

    detail_response = client.get(
        f"/api/threads/{thread_id}",
        headers=auth_headers(other_token),
    )

    note_response = client.get(
        f"/api/threads/{thread_id}/note",
        headers=auth_headers(other_token),
    )

    message_response = client.post(
        f"/api/threads/{thread_id}/messages",
        json={
            "role": "user",
            "content": "Unauthorized message",
        },
        headers=auth_headers(other_token),
    )

    pin_response = client.post(
        f"/api/threads/{thread_id}/pins",
        json={
            "pin_type": "note",
            "title": "Unauthorized pin",
            "content": "Private content",
        },
        headers=auth_headers(other_token),
    )

    assert detail_response.status_code == 404
    assert note_response.status_code == 404
    assert message_response.status_code == 404
    assert pin_response.status_code == 404


def test_thread_history_only_contains_owned_threads(client):
    register_user(client, "history-a@example.com")
    register_user(client, "history-b@example.com")

    token_a = login_user(client, "history-a@example.com")
    token_b = login_user(client, "history-b@example.com")

    client.post(
        "/api/threads",
        json={"title": "Account A Thread"},
        headers=auth_headers(token_a),
    )

    client.post(
        "/api/threads",
        json={"title": "Account B Thread"},
        headers=auth_headers(token_b),
    )

    response_a = client.get(
        "/api/threads",
        headers=auth_headers(token_a),
    )

    response_b = client.get(
        "/api/threads",
        headers=auth_headers(token_b),
    )

    assert response_a.status_code == 200
    assert response_b.status_code == 200

    titles_a = [
        thread["title"]
        for thread in response_a.json()["threads"]
    ]

    titles_b = [
        thread["title"]
        for thread in response_b.json()["threads"]
    ]

    assert titles_a == ["Account A Thread"]
    assert titles_b == ["Account B Thread"]


def test_research_cannot_use_another_users_thread(client):
    register_user(client, "research-owner@example.com")
    register_user(client, "research-other@example.com")

    owner_token = login_user(
        client,
        "research-owner@example.com",
    )

    other_token = login_user(
        client,
        "research-other@example.com",
    )

    thread_response = client.post(
        "/api/threads",
        json={"title": "Owner Research"},
        headers=auth_headers(owner_token),
    )

    thread_id = thread_response.json()["id"]

    response = client.post(
        "/api/research/ask",
        json={
            "question": "Explain the DPDP Act.",
            "limit": 5,
            "thread_id": thread_id,
        },
        headers=auth_headers(other_token),
    )

    assert response.status_code == 404
