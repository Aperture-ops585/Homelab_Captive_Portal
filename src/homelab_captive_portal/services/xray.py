"""Xray/VLESS client registration."""

import json
import subprocess
import tempfile
import uuid
from pathlib import Path

from .base import ProvisioningError


def approve(session, _mac, _context):
    session.update(status="approved", xray_approved=True)


def register(session, settings, generate_qr):
    if "config" in session:
        return {"config": session["config"], "qr": session["qr"]}

    client_uuid = str(uuid.uuid4())
    config_path = settings["xray_config_path"]
    try:
        with open(config_path, "r", encoding="utf-8") as config_file:
            config = json.load(config_file)
        clients = config["inbounds"][0]["settings"]["clients"]
        clients.append({"id": client_uuid, "flow": "xtls-rprx-vision"})

        with tempfile.TemporaryDirectory(prefix="homelab-portal-xray-") as temp_dir:
            staged_path = Path(temp_dir) / "config.json"
            with open(staged_path, "w", encoding="utf-8") as staged_file:
                json.dump(config, staged_file, indent=2)
            subprocess.run(["sudo", "cp", staged_path, config_path], check=True)
        subprocess.run(["sudo", "systemctl", "restart", "xray.service"], check=True)
    except Exception as error:
        raise ProvisioningError("Xray client provisioning failed") from error

    uri = (
        f"vless://{client_uuid}@{settings['xray_public_host']}:"
        f"{settings['xray_public_port']}?security=reality"
        f"&sni={settings['xray_server_name']}&fp=chrome"
        f"&pbk={settings['xray_public_key']}&sid={settings['xray_short_id']}"
        f"&flow=xtls-rprx-vision&type=tcp#xray-client-{session['transaction_id']}"
    )
    result = {"config": uri, "qr": generate_qr(uri)}
    session.update(result)
    return result
