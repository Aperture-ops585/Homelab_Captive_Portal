"""Fritz!Box profiles and Wi-Fi credentials."""

from .base import ProvisioningError


def set_profile(context, mac, profile_id, label):
    fritz = context.fritz
    if fritz is None and context.get_fritz is not None:
        fritz = context.get_fritz()
    if not fritz:
        raise ProvisioningError(f"Fritz!Box is unavailable for {label}")
    try:
        fritz.call_action(
            "X_AVM-DE_Hosts:1",
            "SetAccessProfile",
            NewMACAddress=mac,
            NewAccessProfileID=profile_id,
        )
    except Exception as error:
        raise ProvisioningError(f"Could not apply the {label} profile") from error


def credentials(context):
    ssid = context.config["homelab_ssid"]
    password = context.config["homelab_pass"]
    payload = f"WIFI:S:{ssid};T:WPA;P:{password};;"
    return {"ssid": ssid, "pass": password, "qr": context.generate_qr(payload)}


def approve_guest(session, mac, context):
    set_profile(context, mac, context.config["guest_profile_id"], "guest")
    session["status"] = "approved"


def approve_homelab(session, mac, context):
    set_profile(context, mac, context.config["homelab_profile_id"], "homelab")
    session.update(status="approved", **credentials(context))
