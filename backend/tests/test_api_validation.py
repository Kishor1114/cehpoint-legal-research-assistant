import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.api.research import ResearchRequest
from app.api.auth import get_current_user
from app.database.models import User

client = TestClient(app)


@pytest.fixture
def authenticated_client():
    test_user = User(
        id=999999,
        email="validation-test@example.com",
        password_hash="test-hash",
    )

    app.dependency_overrides[get_current_user] = lambda: test_user

    yield client

    app.dependency_overrides.clear()


def test_research_request_accepts_valid_input():
    request = ResearchRequest(question="Explain data protection.")

    assert request.question == "Explain data protection."
    assert request.limit == 5
    assert request.thread_id is None


@pytest.mark.parametrize(
    "payload",
    [
        {"question": "Hi"},
        {"question": "A" * 2001},
        {"question": "Valid question", "limit": 0},
        {"question": "Valid question", "limit": 21},
        {"question": "Valid question", "thread_id": 0},
        {"question": ""},
    ],
)
def test_research_endpoint_rejects_invalid_input(
    authenticated_client,
    payload,
):
    response = authenticated_client.post(
        "/api/research/ask",
        json=payload,
    )

    assert response.status_code == 422


def test_research_endpoint_accepts_valid_request_shape(
    authenticated_client,
):
    response = authenticated_client.post(
        "/api/research/ask",
        json={
            "question": "Explain data protection.",
            "limit": 5,
        },
    )

    assert response.status_code != 422