"""OpenVPN profile provisioning."""

import os
import subprocess

from .base import ProvisioningError


def create_profile(context, transaction_id):
    client_name = f"ovpn-{transaction_id}"
    config_dir = context.config["openvpn_client_dir"]
    config_path = os.path.join(config_dir, f"{client_name}.ovpn")
    generator = context.config["openvpn_generate_script"]

    if not os.path.exists(config_path):
        try:
            subprocess.run(["sudo", "bash", generator, client_name], check=True)
        except Exception as error:
            raise ProvisioningError("OpenVPN profile generation failed") from error
    if not os.path.exists(config_path):
        raise ProvisioningError("OpenVPN profile was not created")

    with open(config_path, "r", encoding="utf-8") as config_file:
        content = config_file.read()
    download_url = f"{context.public_url}/api/download/openvpn/{transaction_id}"
    return content, download_url, context.generate_qr(download_url)


def approve(session, _mac, context):
    content, download_url, qr_code = create_profile(
        context, session["transaction_id"]
    )
    session.update(
        status="approved", config=content, download_url=download_url, qr=qr_code
    )
