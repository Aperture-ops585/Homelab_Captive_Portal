"""Flask application factory for the Homelab Captive Portal."""

from pathlib import Path

from flask import Flask, jsonify
from werkzeug.middleware.proxy_fix import ProxyFix

from .routes import access, downloads, portal, registration
from .runtime import DeviceResolutionError, PortalRuntime
from .settings import Settings


PACKAGE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = PACKAGE_DIR.parents[1]


def create_app(settings=None, load_auth_client=True):
    if settings is None:
        settings = Settings.load(PROJECT_ROOT)
    app = Flask(__name__)
    app.extensions["portal_runtime"] = PortalRuntime(settings, load_auth_client)

    proxy_hops = int(settings.get("trusted_proxy_hops", 0))
    if proxy_hops:
        app.wsgi_app = ProxyFix(
            app.wsgi_app,
            x_for=proxy_hops,
            x_proto=proxy_hops,
        )

    app.register_blueprint(portal.blueprint)
    app.register_blueprint(access.blueprint)
    app.register_blueprint(registration.blueprint)
    app.register_blueprint(downloads.blueprint)

    @app.errorhandler(DeviceResolutionError)
    def unresolved_device(_error):
        return jsonify(
            status="error",
            message="Unable to identify this device",
        ), 503

    return app


def main():
    app = create_app()
    settings = app.extensions["portal_runtime"].settings
    app.run(host="0.0.0.0", port=settings.get("port", 5002))


if __name__ == "__main__":
    main()
