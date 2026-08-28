"""Authorized and bootstrap downloads."""

import re
from pathlib import Path

from flask import Blueprint, abort, send_file

from ..web import approved_session_for, runtime


blueprint = Blueprint("downloads", __name__)


@blueprint.get("/api/download/openvpn/<request_id>")
def download_openvpn(request_id):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", request_id):
        abort(400, "Invalid request ID format")
    session = approved_session_for("openvpn")
    if not session or session.get("transaction_id") != request_id:
        abort(403)
    profile = Path(runtime().settings["openvpn_client_dir"]) / f"ovpn-{request_id}.ovpn"
    if not profile.exists():
        abort(404, "OpenVPN profile not found")
    return send_file(profile, as_attachment=True, download_name=f"openvpn-{request_id}.ovpn")


@blueprint.get("/api/download/ide-server")
def download_ide_server():
    settings = runtime().settings
    package = Path(settings["ide_server_package_path"]).expanduser()
    if not package.exists():
        abort(404, "IDE server package not found")
    return send_file(package, as_attachment=True)
