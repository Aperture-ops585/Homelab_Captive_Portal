"""Monitoring, administration, and WireGuard for the auxiliary service node."""

import logging
import subprocess

from .base import ProvisioningError


logger = logging.getLogger(__name__)


def approve_wireguard(session, _mac, _context):
    session.update(status="approved", wireguard_service_node_approved=True)


def approve_monitor(session, _mac, context):
    host = context.config["service_node_ssh_host"]
    fallback_address = context.config["service_node_address"]
    try:
        result = subprocess.run(
            ["ssh", host, "/system/bin/ip addr show tailscale0 | grep 'inet '"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        fields = result.stdout.strip().split()
        address = fields[1].split("/", 1)[0] if fields else fallback_address
    except Exception as error:
        logger.warning("Service-node address lookup failed: %s", error)
        address = fallback_address
    session.update(
        status="approved",
        tailscale_ip=address,
        glances_port=context.config["service_node_glances_port"],
    )


def approve_admin(session, _mac, context):
    session.update(
        status="approved",
        webproc_port=context.config["service_node_webproc_port"],
        device_ip=context.config["service_node_address"],
    )


def statuses(settings):
    host = settings["service_node_ssh_host"]
    probes = {
        "unbound": ["ssh", host, "su -c 'pgrep -x unbound'"],
        "dnsmasq": ["ssh", host, "su -c 'pgrep -x dnsmasq'"],
        "webproc": ["ssh", host, "su -c 'pgrep -f webproc'"],
        "wireguard": ["ssh", host, "/system/bin/ip link show wg0"],
        "tailscale": ["ssh", host, "/system/bin/ip link show tailscale0"],
        "glances": ["ssh", host, "su -c 'pgrep -f glances'"],
    }
    result = {}
    for service, command in probes.items():
        try:
            probe = subprocess.run(command, capture_output=True, timeout=3)
            result[service] = "Online" if probe.returncode == 0 else "Offline"
        except Exception as error:
            logger.warning("Service-node check failed for %s: %s", service, error)
            result[service] = "Unknown"
    return result


def register_wireguard(session, settings, generate_qr):
    cached = session.get("wireguard_service_node_config") or session.get("config")
    cached_qr = session.get("wireguard_service_node_qr") or session.get("qr")
    if cached and cached_qr:
        return {"config": cached, "qr": cached_qr}

    host = settings["service_node_ssh_host"]
    prefix = settings["service_node_termux_prefix"].rstrip("/")
    wg_binary = f"{prefix}/bin/wg"
    wg_quick_binary = f"{prefix}/bin/wg-quick"
    config_path = settings["service_node_wireguard_config"]
    sync_path = settings["service_node_wireguard_sync_path"]

    try:
        private_result = subprocess.run(
            ["ssh", host, f"{wg_binary} genkey"],
            capture_output=True,
            text=True,
            check=True,
        )
        client_private = private_result.stdout.strip()
        public_result = subprocess.run(
            ["ssh", host, f"echo {client_private} | {wg_binary} pubkey"],
            capture_output=True,
            text=True,
            check=True,
        )
        client_public = public_result.stdout.strip()

        address_result = subprocess.run(
            ["ssh", host, f"grep -i '^AllowedIPs' {config_path}"],
            capture_output=True,
            text=True,
        )
        existing = _peer_suffixes(address_result.stdout)
        client_address = f"10.8.0.{max(existing, default=1) + 1}"

        server_result = subprocess.run(
            ["ssh", host, f"{wg_binary} show wg0 public-key"],
            capture_output=True,
            text=True,
            check=True,
        )
        server_public = server_result.stdout.strip()
        peer = (
            f"\n\n[Peer]\nPublicKey = {client_public}\n"
            f"AllowedIPs = {client_address}/32\n"
        )
        subprocess.run(
            ["ssh", host, f"cat >> {config_path}"],
            input=peer,
            text=True,
            check=True,
        )
        subprocess.run(
            [
                "ssh",
                host,
                f"{wg_quick_binary} strip {config_path} > {sync_path} "
                f"&& su -c '{wg_binary} syncconf wg0 {sync_path}' "
                f"&& rm -f {sync_path}",
            ],
            check=True,
        )
    except Exception as error:
        raise ProvisioningError("Service-node WireGuard provisioning failed") from error

    config = (
        "[Interface]\n"
        f"PrivateKey = {client_private}\n"
        f"Address = {client_address}/24\n"
        "DNS = 1.1.1.1, 8.8.8.8\n\n"
        "[Peer]\n"
        f"PublicKey = {server_public}\n"
        f"Endpoint = {settings['service_node_wireguard_endpoint']}\n"
        "AllowedIPs = 0.0.0.0/0\n"
        "PersistentKeepalive = 25\n"
    )
    result = {"config": config, "qr": generate_qr(config)}
    if session.get("type") == "all":
        session.update(
            wireguard_service_node_config=result["config"],
            wireguard_service_node_qr=result["qr"],
        )
    else:
        session.update(result)
    return result


def _peer_suffixes(config):
    suffixes = []
    for line in config.splitlines():
        if not line.strip().lower().startswith("allowedips"):
            continue
        address = line.split("=", 1)[1].strip().split("/", 1)[0]
        if address.startswith("10.8.0."):
            try:
                suffixes.append(int(address.rsplit(".", 1)[1]))
            except ValueError:
                pass
    return suffixes
