import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock, patch

from homelab_captive_portal import app as portal_app


class CentralAuthorizationFlowTests(unittest.TestCase):
    def setUp(self):
        settings = {
            "trusted_proxy_hops": 1,
            "allow_unresolved_devices": False,
            "public_url": "https://portal.example.com",
            "openvpn_client_dir": "/tmp/homelab-portal-tests",
            "ide_server_package_path": "/tmp/missing-ide-server.tar.gz",
        }
        self.app = portal_app.create_app(settings, load_auth_client=False)
        self.runtime = self.app.extensions["portal_runtime"]
        self.runtime.auth_client = Mock()
        self.runtime.auth_client.create.return_value = {
            "id": "central-transaction-id",
            "state": "pending",
            "notification_sent": True,
            "poll_after_ms": 1000,
        }
        self.client = self.app.test_client()
        self.resolve_patch = patch.object(
            self.runtime,
            "resolve_client_mac",
            return_value=("AA:BB:CC:DD:EE:FF", "phone"),
        )
        self.resolve_mock = self.resolve_patch.start()

    def tearDown(self):
        self.resolve_patch.stop()

    def create_wireguard_request(self):
        return self.client.post("/api/access-requests", json={"type": "wireguard"})

    def test_portal_uses_packaged_static_assets(self):
        page = self.client.get("/")

        self.assertEqual(200, page.status_code)
        self.assertIn(b"/static/css/portal.css", page.data)
        self.assertIn(b"/static/js/portal.js", page.data)
        static_response = self.client.get("/static/css/portal.css")
        try:
            self.assertEqual(200, static_response.status_code)
        finally:
            static_response.close()

    def test_action_runs_only_after_successful_consume(self):
        self.assertEqual(200, self.create_wireguard_request().status_code)
        self.runtime.auth_client.status.return_value = "approved"
        self.runtime.auth_client.consume.return_value = True

        response = self.client.get("/api/status")

        self.assertEqual(200, response.status_code)
        self.assertEqual("approved", response.get_json()["status"])
        self.assertTrue(response.get_json()["wireguard_approved"])
        self.runtime.auth_client.consume.assert_called_once_with("central-transaction-id")

    def test_denial_never_consumes_or_runs_action(self):
        self.create_wireguard_request()
        self.runtime.auth_client.status.return_value = "denied"

        payload = self.client.get("/api/status").get_json()

        self.assertEqual("denied", payload["status"])
        self.assertNotIn("wireguard_approved", payload)
        self.runtime.auth_client.consume.assert_not_called()

    def test_failed_consume_never_runs_action(self):
        self.create_wireguard_request()
        self.runtime.auth_client.status.return_value = "approved"
        self.runtime.auth_client.consume.return_value = False

        payload = self.client.get("/api/status").get_json()

        self.assertEqual("error", payload["status"])
        self.assertNotIn("wireguard_approved", payload)

    def test_failed_ntfy_delivery_cancels_transaction(self):
        self.runtime.auth_client.create.return_value["notification_sent"] = False

        response = self.create_wireguard_request()

        self.assertEqual(502, response.status_code)
        self.runtime.auth_client.cancel.assert_called_once_with("central-transaction-id")
        self.assertEqual({}, self.runtime.sessions)

    def test_new_request_cancels_the_pending_transaction(self):
        self.create_wireguard_request()
        self.runtime.auth_client.create.return_value["id"] = "replacement-id"

        response = self.create_wireguard_request()

        self.assertEqual(200, response.status_code)
        self.runtime.auth_client.cancel.assert_called_once_with("central-transaction-id")
        session = self.runtime.sessions["AA:BB:CC:DD:EE:FF"]
        self.assertEqual("replacement-id", session["transaction_id"])

    def test_concurrent_polls_consume_only_once(self):
        self.create_wireguard_request()
        self.runtime.auth_client.status.return_value = "approved"
        self.runtime.auth_client.consume.return_value = True

        def poll():
            with self.app.test_client() as client:
                return client.get("/api/status").status_code

        with ThreadPoolExecutor(max_workers=2) as executor:
            statuses = list(executor.map(lambda _index: poll(), range(2)))

        self.assertEqual([200, 200], statuses)
        self.runtime.auth_client.consume.assert_called_once_with("central-transaction-id")

    def test_proxy_addresses_keep_client_sessions_isolated(self):
        self.resolve_mock.side_effect = lambda address: (f"MAC-{address}", address)
        self.runtime.sessions.update({
            "MAC-192.0.2.10": {"status": "approved", "type": "guest"},
            "MAC-192.0.2.11": {"status": "approved", "type": "homelab"},
        })

        first = self.client.get("/api/status", headers={"X-Forwarded-For": "192.0.2.10"})
        second = self.client.get("/api/status", headers={"X-Forwarded-For": "192.0.2.11"})

        self.assertEqual("guest", first.get_json()["type"])
        self.assertEqual("homelab", second.get_json()["type"])

    def test_unresolved_device_fails_closed(self):
        self.resolve_mock.return_value = (None, "Unknown Device")

        response = self.client.post("/api/access-requests", json={"type": "guest"})

        self.assertEqual(503, response.status_code)

    def test_registration_routes_share_the_same_approval_guard(self):
        self.runtime.sessions.clear()
        for route in (
            "/api/wireguard/register",
            "/api/wireguard-service-node/register",
            "/api/xray/register",
            "/api/matrix/register",
        ):
            with self.subTest(route=route):
                response = self.client.post(route, json={})
                self.assertEqual(403, response.status_code)

    def test_openvpn_download_requires_matching_approved_session(self):
        with tempfile.TemporaryDirectory() as directory:
            request_id = "transaction_with-underscore"
            profile = os.path.join(directory, f"ovpn-{request_id}.ovpn")
            with open(profile, "w", encoding="utf-8") as output:
                output.write("client profile")
            self.runtime.sessions["AA:BB:CC:DD:EE:FF"] = {
                "status": "approved",
                "type": "openvpn",
                "transaction_id": request_id,
            }
            with patch.object(
                self.runtime, "settings", {"openvpn_client_dir": directory}
            ):
                denied = self.client.get("/api/download/openvpn/wrong-id")
                allowed = self.client.get(f"/api/download/openvpn/{request_id}")
                try:
                    self.assertEqual(403, denied.status_code)
                    self.assertEqual(200, allowed.status_code)
                    self.assertEqual(b"client profile", allowed.data)
                finally:
                    allowed.close()


if __name__ == "__main__":
    unittest.main()
