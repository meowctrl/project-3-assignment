from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.main import create_app
from app.security import ALGORITHM


WRITE_HEADERS = {"X-Requested-With": "XMLHttpRequest"}
PASSWORD = "good-password-123"


@pytest.fixture
def client():
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-key-not-for-production-32-characters",
            "DATABASE_URL": "sqlite://",
        }
    )
    with app.test_client() as test_client:
        yield test_client
    app.extensions["database_engine"].dispose()


def signup(client, email: str):
    response = client.post(
        "/api/auth/signup",
        json={"email": email, "password": PASSWORD},
    )
    assert response.status_code == 201
    return response


def test_authentication_cookie_and_logout(client):
    assert client.get("/api/pantry").status_code == 401
    response = signup(client, "alice@example.com")
    assert response.json["user"]["email"] == "alice@example.com"
    cookie = response.headers["Set-Cookie"]
    assert "HttpOnly" in cookie
    assert "SameSite=Lax" in cookie
    assert client.get("/api/auth/me").json["email"] == "alice@example.com"

    login = client.post(
        "/api/auth/login",
        json={"email": "ALICE@example.com", "password": PASSWORD},
    )
    assert login.status_code == 200
    assert login.json["user"]["email"] == "alice@example.com"
    assert client.post("/api/auth/logout", headers=WRITE_HEADERS).status_code == 204
    assert client.get("/api/auth/me").status_code == 401


def test_expired_access_cookie_is_rejected(client):
    signup(client, "alice@example.com")
    expired_token = jwt.encode(
        {"sub": "1", "exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
        "test-key-not-for-production-32-characters",
        algorithm=ALGORITHM,
    )
    client.set_cookie("access_token", expired_token, path="/api")
    assert client.get("/api/auth/me").status_code == 401


def test_csrf_validation_and_owner_scoped_pantry_crud(client):
    signup(client, "alice@example.com")
    bob = client.application.test_client()
    signup(bob, "bob@example.com")

    assert client.post("/api/pantry", json={"name": "rice"}).status_code == 403
    created = client.post(
        "/api/pantry",
        headers=WRITE_HEADERS,
        json={"name": "rice", "quantity": 1},
    )
    assert created.status_code == 201
    item_id = created.json["id"]

    duplicate = client.post(
        "/api/pantry",
        headers=WRITE_HEADERS,
        json={"name": "Rice", "quantity": 1},
    )
    assert duplicate.json["id"] == item_id
    assert duplicate.json["quantity"] == 2
    assert len(client.get("/api/pantry").json) == 1
    assert bob.get("/api/pantry").json == []

    assert bob.put(
        f"/api/pantry/{item_id}",
        headers=WRITE_HEADERS,
        json={"name": "stolen", "quantity": 4},
    ).status_code == 404
    updated = client.put(
        f"/api/pantry/{item_id}",
        headers=WRITE_HEADERS,
        json={"name": "brown rice", "quantity": 3, "unit": "cups"},
    )
    assert updated.status_code == 200
    assert updated.json["name"] == "brown rice"
    assert updated.json["quantity"] == 3
    assert client.put(
        f"/api/pantry/{item_id}",
        headers=WRITE_HEADERS,
        json={"name": "", "quantity": 0},
    ).status_code == 422
    assert bob.delete(f"/api/pantry/{item_id}", headers=WRITE_HEADERS).status_code == 404
    assert client.delete(f"/api/pantry/{item_id}", headers=WRITE_HEADERS).status_code == 204
    assert client.get("/api/pantry").json == []


def test_recipe_crud_is_private_and_matches_user_pantry(client):
    signup(client, "alice@example.com")
    bob = client.application.test_client()
    signup(bob, "bob@example.com")

    client.post(
        "/api/pantry",
        headers=WRITE_HEADERS,
        json={"name": "rice", "quantity": 2, "unit": "cups"},
    )
    recipe = client.post(
        "/api/recipes",
        headers=WRITE_HEADERS,
        json={
            "name": "Rice bowl",
            "instructions": "Cook the rice.",
            "ingredients": [{"name": "rice", "quantity": 1, "unit": "cups"}],
        },
    )
    assert recipe.status_code == 201
    recipe_id = recipe.json["id"]
    assert client.get("/api/recipes").json[0]["matches"] == 1
    assert bob.get("/api/recipes").json == []

    assert bob.put(
        f"/api/recipes/{recipe_id}",
        headers=WRITE_HEADERS,
        json={"name": "Changed", "ingredients": [{"name": "beans"}]},
    ).status_code == 404
    updated = client.put(
        f"/api/recipes/{recipe_id}",
        headers=WRITE_HEADERS,
        json={"name": "Updated bowl", "ingredients": [{"name": "beans"}]},
    )
    assert updated.status_code == 200
    assert updated.json["name"] == "Updated bowl"
    assert updated.json["missing"] == ["beans"]
    assert bob.delete(f"/api/recipes/{recipe_id}", headers=WRITE_HEADERS).status_code == 404
    assert client.delete(f"/api/recipes/{recipe_id}", headers=WRITE_HEADERS).status_code == 204


def test_duplicate_signup_and_invalid_login_are_rejected(client):
    signup(client, "person@example.com")
    duplicate = client.post(
        "/api/auth/signup",
        json={"email": "PERSON@example.com", "password": PASSWORD},
    )
    assert duplicate.status_code == 409
    invalid_login = client.post(
        "/api/auth/login",
        json={"email": "person@example.com", "password": "incorrect-password"},
    )
    assert invalid_login.status_code == 401


def test_unsafe_cookie_configuration_is_rejected():
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app({"SECRET_KEY": None})
    with pytest.raises(RuntimeError, match="COOKIE_SECURE"):
        create_app(
            {
                "SECRET_KEY": "test-key-not-for-production-32-characters",
                "COOKIE_SECURE": False,
                "COOKIE_SAMESITE": "None",
            }
        )
