"""Primary WireGuard client provisioning."""

import os
import subprocess

from .base import ProvisioningError


def approve(session, _mac, _context):
    session.update(status="approved", wireguard_approved=True)


def register(session, settings, generate_qr):
    if "config" in session:
        return {"config": session["config"], "qr": session["qr"]}

    client_name = f"wg-{session['transaction_id']}"
    try:
        subprocess.run(
            ["sudo", "pivpn", "add", "-n", client_name, "-ip", "auto"],
            check=True,
        )
        config_dir = settings.get(
            "pivpn_configs_dir", "/var/lib/homelab-captive-portal/wireguard"
        )
        config_path = os.path.join(config_dir, f"{client_name}.conf")
        with open(config_path, "r", encoding="utf-8") as config_file:
            config = config_file.read()
    except Exception as error:
        raise ProvisioningError("WireGuard provisioning failed") from error

    result = {"config": config, "qr": generate_qr(config)}
    session.update(result)
    return result
