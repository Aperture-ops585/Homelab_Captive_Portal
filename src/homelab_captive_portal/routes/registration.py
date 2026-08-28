"""Authorized service-registration routes."""

import logging

from flask import Blueprint, jsonify, request

from ..services import matrix, service_node, wireguard, xray
from ..services.base import ProvisioningError, ServiceInputError
from ..runtime import generate_qr
from ..web import approved_session_for, runtime


blueprint = Blueprint("registration", __name__)
logger = logging.getLogger(__name__)


def _unauthorized():
    return jsonify(status="error", message="Unauthorized or not approved"), 403


@blueprint.post("/api/wireguard/register")
def register_wireguard():
    session = approved_session_for("wireguard")
    if not session:
        return _unauthorized()
    portal = runtime()
    try:
        with portal.provisioning_locks["wireguard"]:
            result = wireguard.register(session, portal.settings, generate_qr)
    except ProvisioningError as error:
        logger.error("WireGuard registration failed: %s", error)
        return jsonify(status="error", message="WireGuard provisioning failed"), 500
    return jsonify(status="success", **result)


@blueprint.post("/api/wireguard-service-node/register")
def register_service_node_wireguard():
    session = approved_session_for("wireguard_service_node")
    if not session:
        return _unauthorized()
    portal = runtime()
    try:
        with portal.provisioning_locks["wireguard_service_node"]:
            result = service_node.register_wireguard(
                session, portal.settings, generate_qr
            )
    except ProvisioningError as error:
        logger.error("Service-node WireGuard registration failed: %s", error)
        return jsonify(status="error", message="WireGuard provisioning failed"), 500
    return jsonify(status="success", **result)


@blueprint.post("/api/xray/register")
def register_xray():
    session = approved_session_for("xray")
    if not session:
        return _unauthorized()
    portal = runtime()
    try:
        with portal.provisioning_locks["xray"]:
            result = xray.register(session, portal.settings, generate_qr)
    except ProvisioningError as error:
        logger.error("Xray registration failed: %s", error)
        return jsonify(status="error", message="Proxy provisioning failed"), 500
    return jsonify(status="success", **result)


@blueprint.post("/api/matrix/register")
def register_matrix():
    session = approved_session_for("matrix")
    if not session:
        return _unauthorized()
    portal = runtime()
    body = request.get_json(silent=True) or {}
    try:
        with portal.provisioning_locks["matrix"]:
            result = matrix.register(
                session, portal.settings, body.get("username"), body.get("password")
            )
    except ServiceInputError as error:
        return jsonify(status="error", message=str(error)), error.status_code
    except ProvisioningError as error:
        logger.error("Matrix registration failed: %s", error)
        return jsonify(status="error", message="Matrix registration failed"), 500
    return jsonify(status="success", **result)
