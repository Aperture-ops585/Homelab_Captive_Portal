"""Shared Flask request helpers."""

from flask import current_app, request


def runtime():
    return current_app.extensions["portal_runtime"]


def requesting_device():
    return runtime().requesting_device(request.remote_addr)


def approved_session_for(service):
    _, mac, _ = requesting_device()
    session = runtime().sessions.get(mac)
    if not session or session.get("status") != "approved":
        return None
    if session.get("type") != service and not session.get("all_approved"):
        return None
    return session
