"""Synapse shared-secret user registration."""

import hashlib
import hmac
import re

import requests

from .base import ProvisioningError, ServiceInputError


def approve(session, _mac, _context):
    session.update(status="approved", matrix_approved=True)


def register(session, settings, username, password):
    if session.get("matrix_user_id"):
        return {
            "username": session["matrix_username"],
            "user_id": session["matrix_user_id"],
        }
    if not username or not password:
        raise ServiceInputError("Username and password are required")
    if len(password) < 8:
        raise ServiceInputError("Password must contain at least 8 characters")

    username = re.sub(r"[^a-zA-Z0-9_.=/\-]", "", username).lower()
    if not username:
        raise ServiceInputError("Invalid username characters")

    secret = settings.get("matrix_shared_secret", "")
    matrix_url = settings.get("matrix_url", "")
    if not secret or not matrix_url:
        raise ProvisioningError("Matrix registration is not configured")

    url = f"{matrix_url.rstrip('/')}/_synapse/admin/v1/register"
    try:
        nonce_response = requests.get(url, timeout=5)
        nonce_response.raise_for_status()
        nonce = nonce_response.json().get("nonce")
        if not nonce:
            raise ProvisioningError("Matrix did not return a registration nonce")

        digest = hmac.new(key=secret.encode(), digestmod=hashlib.sha1)
        for value in (nonce, username, password, "notadmin"):
            digest.update(value.encode())
            if value != "notadmin":
                digest.update(b"\x00")
        response = requests.post(
            url,
            json={
                "nonce": nonce,
                "username": username,
                "password": password,
                "mac": digest.hexdigest(),
                "admin": False,
            },
            timeout=5,
        )
        response.raise_for_status()
    except (requests.RequestException, ValueError) as error:
        raise ProvisioningError("Matrix registration failed") from error

    user_id = f"@{username}:{settings['matrix_server_name']}"
    session.update(matrix_user_id=user_id, matrix_username=username)
    return {"username": username, "user_id": user_id}
