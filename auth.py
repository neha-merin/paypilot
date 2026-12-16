"""Authentication routes and request authorization helpers."""

import importlib
from datetime import timedelta
from typing import Any

from flask import Blueprint, abort, jsonify, request
from flask_jwt_extended import (
    create_access_token,
    get_jwt_identity,
    jwt_required,
)
from werkzeug.security import check_password_hash, generate_password_hash

auth_bp = Blueprint("auth_bp", __name__)


def _database() -> Any:
    """Load the shared database module when a database operation is needed."""
    return importlib.import_module("database")


def _error(message: str, status_code: int):
    return jsonify({"success": False, "error": "Invalid input", "message": message}), status_code


@auth_bp.post("/api/register")
def register():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return _error("A JSON object is required", 400)

    name = data.get("name")
    email = data.get("email")
    password = data.get("password")
    if not isinstance(name, str) or not name.strip():
        return _error("Name is required", 400)
    if not isinstance(email, str) or not email.strip():
        return _error("Email is required", 400)
    if not isinstance(password, str):
        return _error("Password is required", 400)
    if len(password) < 8:
        return _error("Password must be at least 8 characters long", 400)

    normalized_email = email.strip().lower()
    password_hash = generate_password_hash(password)
    try:
        user_id = _database().create_user(
            name.strip(),
            normalized_email,
            password_hash,
            role="agent",
        )
    except ValueError:
        return _error("An account with this email already exists", 409)

    return (
        jsonify(
            {
                "success": True,
                "message": "User registered successfully",
                "user_id": user_id,
            }
        ),
        201,
    )


@auth_bp.post("/api/login")
def login():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return _error("A JSON object is required", 400)

    email = data.get("email")
    password = data.get("password")
    if not isinstance(email, str) or not email.strip():
        return _error("Email is required", 400)
    if not isinstance(password, str) or not password:
        return _error("Password is required", 400)

    user = _database().get_user_by_email(email.strip().lower())
    if user is None or not check_password_hash(user["password_hash"], password):
        return _error("Invalid email or password", 401)

    access_token = create_access_token(
        identity=str(user["user_id"]),
        expires_delta=timedelta(minutes=60),
    )
    return jsonify(
        {
            "access_token": access_token,
            "token_type": "Bearer",
            "user_id": user["user_id"],
            "role": user["role"],
        }
    )


def get_current_user() -> dict:
    """Return the database user identified by the verified JWT."""
    identity = get_jwt_identity()
    if not isinstance(identity, str) or not identity.isdecimal():
        abort(401, description="Invalid user identity")

    user = _database().get_user_by_id(int(identity))
    if user is None:
        abort(401, description="User no longer exists")
    return user


def require_admin() -> dict:
    """Return the authenticated user, rejecting users without the admin role."""
    user = get_current_user()
    if user.get("role") != "admin":
        abort(403, description="Administrator access required")
    return user


@auth_bp.get("/api/profile")
@jwt_required()
def profile():
    user = get_current_user()
    return jsonify(
        {
            "user_id": user["user_id"],
            "name": user["name"],
            "email": user["email"],
            "role": user["role"],
        }
    )
