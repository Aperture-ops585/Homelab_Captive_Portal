"""Access-request and authorization-status routes."""

import logging
import threading

import requests
from flask import Blueprint, jsonify, request

from ..authorization.transaction_client import TransactionProtocolError
from ..services import service_node
from ..services.base import ProvisioningError
from ..services.registry import apply_approval
from ..web import requesting_device, runtime


blueprint = Blueprint("access", __name__)
logger = logging.getLogger(__name__)

SERVICE_DESCRIPTIONS = {
    "all": "All Portal Services",
    "guest": "Guest Wi-Fi Access",
    "homelab": "Homelab Private Wi-Fi Access",
    "wireguard": "WireGuard VPN Access",
    "wireguard_service_node": "Service Node WireGuard Configuration",
    "monitor_service_node": "Service Node System Monitor",
    "admin_service_node": "Service Node Administration",
    "headscale": "Headscale VPN Access",
    "colab": "Google Colab Headscale Connection",
    "kaggle": "Kaggle Headscale Connection",
    "remote_host": "Remote Host Connection",
    "openvpn": "OpenVPN Access",
    "ntfy": "ntfy Client Access",
    "github": "GitHub API Access",
    "xray": "Xray VPN Client Registration",
    "matrix": "Matrix Chat Registration Access",
    "admin": "Service Administration Console",
}


@blueprint.post("/api/access-requests")
@blueprint.post("/api/request-wifi")
def request_access():
    portal = runtime()
    client_ip, mac, name = requesting_device()
    service_type = (request.get_json(silent=True) or {}).get("type", "guest")

    if service_type not in SERVICE_DESCRIPTIONS:
        return jsonify(status="error", message="Unknown access type"), 400
    if portal.auth_client is None:
        return jsonify(
            status="error", message="Central authentication is not configured"
        ), 503

    previous = portal.sessions.get(mac)
    if previous and previous.get("status") == "pending":
        try:
            portal.auth_client.cancel(previous["transaction_id"])
        except requests.RequestException:
            pass

    try:
        transaction = portal.auth_client.create({
            "user": name if name and name != "Unknown Device" else mac,
            "service": "HomelabCaptivePortal",
            "action": SERVICE_DESCRIPTIONS[service_type],
            "hostname": request.host.split(":", 1)[0],
            "source_address": client_ip,
        })
    except (requests.RequestException, TransactionProtocolError) as error:
        logger.warning("Central transaction creation failed: %s", type(error).__name__)
        return jsonify(
            status="error", message="Authentication server unavailable"
        ), 502

    if transaction.get("notification_sent") is False:
        try:
            portal.auth_client.cancel(transaction["id"])
        except requests.RequestException:
            pass
        return jsonify(
            status="error", message="Approval notification could not be delivered"
        ), 502

    portal.sessions[mac] = {
        "status": "pending",
        "transaction_id": transaction["id"],
        "type": service_type,
    }
    portal.session_locks[mac] = threading.Lock()
    logger.info("Central access transaction created for service %s", service_type)
    return jsonify(
        status="pending",
        poll_after_ms=transaction.get("poll_after_ms", 1000),
    )


@blueprint.get("/api/status")
def check_status():
    portal = runtime()
    _, mac, _ = requesting_device()
    session = portal.sessions.get(mac)
    if not session:
        return jsonify(status="unknown")

    decision = None
    if session["status"] == "pending":
        with portal.session_locks.setdefault(mac, threading.Lock()):
            if session["status"] != "pending":
                return jsonify(session)
            decision = portal.central_decision(session)
            if decision == "approved":
                session["status"] = "authorizing"
            elif decision in {
                "denied", "expired", "cancelled", "consumed", "error"
            }:
                session["status"] = decision
                logger.info("Central authorization ended as %s", decision)

        if decision == "approved":
            try:
                apply_approval(session, mac, portal.service_context())
            except ProvisioningError as error:
                logger.error("Authorized service provisioning failed: %s", error)
                session.update(
                    status="error",
                    message="Authorized, but service provisioning failed",
                )

    needs_status = session.get("type") == "admin_service_node"
    if session.get("status") == "approved" and (
        needs_status or session.get("all_approved")
    ):
        session["services"] = service_node.statuses(portal.settings)
    return jsonify(session)
