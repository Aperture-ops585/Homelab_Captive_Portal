"""Headscale access and remote-host bootstrap payloads."""

import logging
import os
import secrets
import subprocess

from .base import ProvisioningError
from .remote_host import build_remote_host_scripts


logger = logging.getLogger(__name__)


def create_key(context, user_id):
    try:
        result = subprocess.run(
            [
                "sudo", "headscale", "preauthkeys", "create", "-u", str(user_id),
                "--reusable", "--expiration", "24h",
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        return result.stdout.strip().split("\n")[-1].strip()
    except Exception as error:
        if context.config.get("allow_development_fallbacks", False):
            logger.warning("Headscale unavailable; using a development fallback")
            return f"tskey-auth-{os.urandom(16).hex()}"
        raise ProvisioningError("Headscale key generation failed") from error


def details(context, user_id):
    server_url = context.config["headscale_url"]
    authkey = create_key(context, user_id)
    command = (
        f"tailscale up --login-server {server_url} --authkey {authkey} --accept-routes"
    )
    return server_url, authkey, command


def remote_host_details(context, user_id):
    server_url, authkey, command = details(context, user_id)
    ssh_password = secrets.token_urlsafe(12)
    scripts = build_remote_host_scripts(
        server_url, authkey, ssh_password, context.public_url
    )
    return {
        "authkey": authkey,
        "login_server": server_url,
        "command": command,
        "notebook_code": scripts["colab"],
        "colab_code": scripts["colab"],
        "kaggle_code": scripts["kaggle"],
        "bash_code": scripts["bash"],
        "ssh_password": ssh_password,
    }


def approve_headscale(session, _mac, context):
    server_url, authkey, command = details(context, 2)
    session.update(
        status="approved", authkey=authkey, login_server=server_url, command=command
    )


def approve_remote_host(session, _mac, context):
    values = remote_host_details(context, 4)
    if session["type"] == "kaggle":
        values["notebook_code"] = values["kaggle_code"]
    session.update(status="approved", **values)
