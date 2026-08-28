"""Process-local portal state and infrastructure adapters."""

import base64
import io
import json
import logging
import os
import threading

import qrcode
import requests
from fritzconnection import FritzConnection

from .authorization.transaction_client import (
    TransactionClient,
    TransactionProtocolError,
)
from .services.base import ServiceContext


logger = logging.getLogger(__name__)


class DeviceResolutionError(RuntimeError):
    """The requester could not be mapped to a unique network device."""


class PortalRuntime:
    def __init__(self, settings, load_auth_client=True):
        self.settings = settings
        self.auth_client = (
            load_transaction_client(settings) if load_auth_client else None
        )
        self.fritz = None
        self.sessions = {}
        self.session_locks = {}
        self.provisioning_locks = {
            "wireguard": threading.Lock(),
            "wireguard_service_node": threading.Lock(),
            "xray": threading.Lock(),
            "matrix": threading.Lock(),
        }

    def get_fritz_connection(self):
        if self.fritz is not None:
            return self.fritz
        try:
            self.fritz = FritzConnection(
                address=self.settings["fritz_ip"],
                user=self.settings["fritz_user"],
                password=self.settings["fritz_password"],
            )
        except Exception as error:
            logger.warning("FritzConnection initialization failed: %s", error)
        return self.fritz

    def resolve_client_mac(self, client_ip):
        connection = self.get_fritz_connection()
        if not connection:
            return None, "Unknown Device"
        try:
            response = connection.call_action("Hosts:1", "GetHostNumberOfEntries")
            for index in range(response["NewHostNumberOfEntries"]):
                host = connection.call_action(
                    "Hosts:1", "GetGenericHostEntry", NewIndex=index
                )
                if host["NewIPAddress"] == client_ip:
                    return host["NewMACAddress"], host["NewHostName"]
        except Exception as error:
            logger.warning("Host lookup failed: %s", error)
        return None, "Unknown Device"

    def requesting_device(self, client_ip):
        mac, name = self.resolve_client_mac(client_ip)
        if not mac:
            if not self.settings.get("allow_unresolved_devices", False):
                raise DeviceResolutionError
            mac = f"DEVELOPER-{client_ip.replace('.', '-')}"
        return client_ip, mac, name

    def central_decision(self, session):
        """Consume a central approval before returning authority."""
        if self.auth_client is None:
            session["message"] = "Central authentication is not configured"
            return "error"
        transaction_id = session["transaction_id"]
        try:
            state = self.auth_client.status(transaction_id)
            if state == "pending":
                return None
            if state == "approved":
                if self.auth_client.consume(transaction_id):
                    return "approved"
                session["message"] = "Approval could not be consumed"
                return "error"
            return state
        except (requests.RequestException, TransactionProtocolError) as error:
            logger.warning("Central authorization poll failed: %s", type(error).__name__)
            session["message"] = "Waiting for the authentication server"
            return None

    def service_context(self):
        return ServiceContext(
            config=self.settings,
            fritz=self.fritz,
            generate_qr=generate_qr,
            public_url=self.settings["public_url"].rstrip("/"),
            ntfy_token=self.settings.get("ntfy_token", ""),
            ntfy_topic_url=self.settings.get("ntfy_topic_url", ""),
            get_fritz=self.get_fritz_connection,
        )


def load_transaction_client(settings):
    client_config = {}
    config_path = os.environ.get("AUTH_CLIENT_CONFIG") or settings.get(
        "auth_client_config_path", ""
    )
    if config_path:
        try:
            with open(os.path.expanduser(config_path), "r", encoding="utf-8") as file:
                client_config = json.load(file)
        except (OSError, ValueError) as error:
            logger.warning("Authentication client config could not be loaded: %s", error)

    server_url = os.environ.get("AUTH_SERVER_URL") or client_config.get(
        "server_url", settings.get("auth_server_url", "")
    )
    client_id = os.environ.get("AUTH_CLIENT_ID") or client_config.get(
        "client_id", settings.get("auth_client_id", "")
    )
    client_secret = os.environ.get("AUTH_CLIENT_SECRET") or client_config.get(
        "client_secret"
    )
    timeout = client_config.get(
        "request_timeout",
        client_config.get("timeout_seconds", settings.get("auth_request_timeout", 5)),
    )
    if not all((server_url, client_id, client_secret)):
        logger.error("Central authentication is not configured; requests fail closed")
        return None
    return TransactionClient(server_url, client_id, client_secret, timeout)


def generate_qr(payload):
    qr = qrcode.QRCode(version=1, box_size=10, border=2)
    qr.add_data(payload)
    qr.make(fit=True)
    image = qr.make_image(fill_color="black", back_color="white")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode()
