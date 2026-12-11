import sys
import types

import pytest
from flask import Flask, jsonify
from flask_jwt_extended import JWTManager, jwt_required
from werkzeug.security import check_password_hash

import auth


@pytest.fixture
def client(monkeypatch):
    database = types.ModuleType("database")
    database.users_by_email = {}
    database.users_by_id = {}
    database.next_id = 1

    def create_user(name, email, password_hash, role="agent"):
        if email in database.users_by_email:
            raise ValueError("duplicate email")
        user_id = database.next_id
        database.next_id += 1
        user = {
            "user_id": user_id,
            "name": name,
            "email": email,
            "password_hash": password_hash,
            "role": role,
            "created_at": "2026-01-01T00:00:00Z",
        }
        database.users_by_email[email] = user
        database.users_by_id[user_id] = user
        return user_id

    def get_user_by_email(email):
        return database.users_by_email.get(email)

    def get_user_by_id(user_id):
        return database.users_by_id.get(user_id)

    def set_user_role(email, role):
        user = database.users_by_email.get(email)
        if user is None:
            return False
        user["role"] = role
        return True

    database.create_user = create_user
    database.get_user_by_email = get_user_by_email
    database.get_user_by_id = get_user_by_id
    database.set_user_role = set_user_role
    monkeypatch.setitem(sys.modules, "database", database)

    app = Flask(__name__)
    app.config.update(
        TESTING=True,
        JWT_SECRET_KEY="test-secret-key-with-at-least-32-bytes",
    )
    JWTManager(app)
    app.register_blueprint(auth.auth_bp)

    @app.get("/test/admin")
    @jwt_required()
    def test_admin():
        return jsonify(role=auth.require_admin()["role"])

    return app.test_client(), database


def register(client, email="agent@example.com", password="secure-pass"):
    return client.post(
        "/api/register",
        json={"name": "Sample User", "email": email, "password": password},
    )


def login(client, email="agent@example.com", password="secure-pass"):
    return client.post("/api/login", json={"email": email, "password": password})


def test_registration_normalizes_email_hashes_password_and_forces_agent_role(client):
    http, database = client

    response = http.post(
        "/api/register",
        json={
            "name": " Sample User ",
            "email": "  AGENT@Example.COM ",
            "password": "secure-pass",
            "role": "admin",
        },
    )

    assert response.status_code == 201
    assert response.json == {
        "success": True,
        "message": "User registered successfully",
        "user_id": 1,
    }
    user = database.users_by_email["agent@example.com"]
    assert user["name"] == "Sample User"
    assert user["role"] == "agent"
    assert check_password_hash(user["password_hash"], "secure-pass")
    assert "password_hash" not in response.json


def test_duplicate_email_returns_conflict_after_normalization(client):
    http, _ = client
    assert register(http).status_code == 201

    response = register(http, email="  AGENT@EXAMPLE.COM ")

    assert response.status_code == 409


@pytest.mark.parametrize("password", ["", "short7", "1234567"])
def test_registration_rejects_passwords_shorter_than_eight_characters(client, password):
    http, database = client

    response = register(http, password=password)

    assert response.status_code == 400
    assert not database.users_by_email


def test_login_normalizes_email_and_returns_bearer_token(client):
    http, _ = client
    register(http, email="agent@example.com")

    response = login(http, email=" AGENT@EXAMPLE.COM ")

    assert response.status_code == 200
    assert response.json["token_type"] == "Bearer"
    assert response.json["user_id"] == 1
    assert response.json["role"] == "agent"
    assert response.json["access_token"]


def test_profile_requires_valid_jwt_and_returns_public_user_fields(client):
    http, _ = client
    register(http)
    token = login(http).json["access_token"]

    response = http.get(
        "/api/profile",
        headers={"Authorization": f"Bearer {token}"},
    )
    unauthorized = http.get("/api/profile")

    assert response.status_code == 200
    assert response.json == {
        "user_id": 1,
        "name": "Sample User",
        "email": "agent@example.com",
        "role": "agent",
    }
    assert unauthorized.status_code == 401


def test_admin_authorization_rejects_agent_and_allows_promoted_user(client):
    http, database = client
    register(http)
    agent_token = login(http).json["access_token"]
    assert http.get(
        "/test/admin",
        headers={"Authorization": f"Bearer {agent_token}"},
    ).status_code == 403

    assert database.set_user_role("agent@example.com", "admin")
    admin_token = login(http).json["access_token"]
    response = http.get(
        "/test/admin",
        headers={"Authorization": f"Bearer {admin_token}"},
    )

    assert response.status_code == 200
    assert response.json == {"role": "admin"}


def test_login_rejects_wrong_password(client):
    http, _ = client
    register(http)

    response = login(http, password="incorrect")

    assert response.status_code == 401
