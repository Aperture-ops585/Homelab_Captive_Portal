"""Map authorized service names to isolated provisioning handlers."""

import logging

from . import headscale, integrations, matrix, openvpn, service_node, wifi, wireguard, xray
from .base import ProvisioningError


logger = logging.getLogger(__name__)


def approve_all(session, mac, context):
    wifi.set_profile(context, mac, context.config["guest_profile_id"], "guest")
    wifi.set_profile(context, mac, context.config["homelab_profile_id"], "homelab")
    remote = headscale.remote_host_details(context, 2)
    openvpn_config, openvpn_url, openvpn_qr = openvpn.create_profile(
        context, session["transaction_id"]
    )
    session.update(
        status="approved",
        all_approved=True,
        wireguard_approved=True,
        openvpn_config=openvpn_config,
        openvpn_download_url=openvpn_url,
        openvpn_qr=openvpn_qr,
        token=context.ntfy_token,
        topic_url=context.ntfy_topic_url,
        response_url="",
        github_token=context.config.get("github_token", ""),
        xray_approved=True,
        matrix_approved=True,
        device_ip=context.config["service_node_address"],
        glances_port=context.config["service_node_glances_port"],
        webproc_port=context.config["service_node_webproc_port"],
        **wifi.credentials(context),
        **remote,
    )


HANDLERS = {
    "guest": wifi.approve_guest,
    "homelab": wifi.approve_homelab,
    "wireguard": wireguard.approve,
    "wireguard_service_node": service_node.approve_wireguard,
    "monitor_service_node": service_node.approve_monitor,
    "admin_service_node": service_node.approve_admin,
    "headscale": headscale.approve_headscale,
    "colab": headscale.approve_remote_host,
    "kaggle": headscale.approve_remote_host,
    "remote_host": headscale.approve_remote_host,
    "openvpn": openvpn.approve,
    "ntfy": integrations.approve_ntfy,
    "github": integrations.approve_github,
    "xray": xray.approve,
    "matrix": matrix.approve,
    "admin": integrations.approve_admin,
    "all": approve_all,
}


def apply_approval(session, mac, context):
    handler = HANDLERS.get(session["type"])
    if handler is None:
        raise ProvisioningError(f"Unsupported service: {session['type']}")
    try:
        handler(session, mac, context)
    except ProvisioningError:
        raise
    except Exception as error:
        raise ProvisioningError(
            f"{session['type']} provisioning failed"
        ) from error
    logger.info("Applied approval for service %s", session["type"])
