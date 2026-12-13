import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app


engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
TestSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def db_session():
    db = TestSession()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def client():
    Base.metadata.create_all(engine)
    app.dependency_overrides[get_db] = db_session
    yield TestClient(app)
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)


def signup(client: TestClient, email: str) -> dict[str, str]:
    response = client.post(
        "/api/auth/signup",
        json={"email": email, "password": "good-password-123"},
    )
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_authentication_and_user_owned_pantry_and_recipes(client: TestClient):
    assert client.get("/api/pantry").status_code == 401
    alice = signup(client, "alice@example.com")
    bob = signup(client, "bob@example.com")

    login = client.post(
        "/api/auth/login",
        json={"email": "ALICE@example.com", "password": "good-password-123"},
    )
    assert login.status_code == 200
    assert client.get("/api/auth/me", headers=alice).json()["email"] == "alice@example.com"

    pantry_item = client.post(
        "/api/pantry",
        headers=alice,
        json={"name": "rice", "quantity": 1},
    )
    assert pantry_item.status_code == 201
    duplicate_item = client.post(
        "/api/pantry",
        headers=alice,
        json={"name": "Rice", "quantity": 1},
    )
    assert duplicate_item.json()["id"] == pantry_item.json()["id"]
    assert duplicate_item.json()["quantity"] == 2
    assert len(client.get("/api/pantry", headers=alice).json()) == 1
    assert client.get("/api/pantry", headers=bob).json() == []
    pantry_id = pantry_item.json()["id"]
    assert client.delete(f"/api/pantry/{pantry_id}", headers=bob).status_code == 404

    recipe = client.post(
        "/api/recipes",
        headers=alice,
        json={
            "name": "Rice bowl",
            "ingredients": [{"name": "rice"}],
        },
    )
    assert recipe.status_code == 201
    assert recipe.json()["matches"] == 0
    assert client.get("/api/recipes", headers=bob).json() == []

    # Recipe suggestions use the logged-in user's pantry.
    matching = client.get("/api/recipes", headers=alice).json()[0]
    assert matching["matches"] == 1
    assert matching["missing"] == []

    recipe_id = recipe.json()["id"]
    assert client.delete(f"/api/recipes/{recipe_id}", headers=bob).status_code == 404
    assert client.delete(f"/api/recipes/{recipe_id}", headers=alice).status_code == 204
    assert client.delete(f"/api/pantry/{pantry_id}", headers=alice).status_code == 204


def test_duplicate_signup_and_bad_password_are_rejected(client: TestClient):
    signup(client, "person@example.com")
    duplicate = client.post(
        "/api/auth/signup",
        json={"email": "PERSON@example.com", "password": "good-password-123"},
    )
    assert duplicate.status_code == 409
    invalid_login = client.post(
        "/api/auth/login",
        json={"email": "person@example.com", "password": "incorrect-password"},
    )
    assert invalid_login.status_code == 401
