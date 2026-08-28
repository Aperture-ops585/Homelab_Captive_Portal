"""Portal page route."""

from flask import Blueprint, render_template

from ..web import runtime


blueprint = Blueprint("portal", __name__)


@blueprint.get("/")
def index():
    settings = runtime().settings
    return render_template(
        "landing.html",
        matrix_public_url=settings.get("matrix_public_url", ""),
        headscale_admin_url=settings.get("headscale_admin_url", ""),
        vault_admin_url=settings.get("vault_admin_url", ""),
        portainer_url=settings.get("portainer_url", ""),
        nginx_admin_url=settings.get("nginx_admin_url", ""),
        dns_admin_url=settings.get("dns_admin_url", ""),
        glances_admin_url=settings.get("glances_admin_url", ""),
        internet_redirect_url=settings.get("internet_redirect_url", "https://example.com"),
    )
