import unittest
from unittest.mock import Mock, patch

from homelab_captive_portal.services.base import ProvisioningError, ServiceContext
from homelab_captive_portal.services.registry import apply_approval


class ApprovalHandlerTests(unittest.TestCase):
    def context(self, fritz=None):
        return ServiceContext(
            config={"guest_profile_id": 3},
            fritz=fritz,
            generate_qr=lambda value: value,
            public_url="https://portal.example.com",
            ntfy_token="",
            ntfy_topic_url="",
        )

    def test_wireguard_service_node_approval_never_exposes_server_configuration(self):
        session = {"type": "wireguard_service_node"}

        apply_approval(session, "AA:BB", self.context())

        self.assertEqual("approved", session["status"])
        self.assertTrue(session["wireguard_service_node_approved"])
        self.assertNotIn("config", session)
        self.assertNotIn("qr", session)

    def test_provisioning_failure_does_not_mark_guest_approved(self):
        session = {"type": "guest"}

        with self.assertRaises(ProvisioningError):
            apply_approval(session, "AA:BB", self.context())

        self.assertNotEqual("approved", session.get("status"))

    def test_all_handler_returns_each_shared_service_result(self):
        fritz = Mock()
        config = {
            "guest_profile_id": 3,
            "homelab_profile_id": 4,
            "homelab_ssid": "test-network",
            "homelab_pass": "test-password",
            "service_node_address": "192.0.2.10",
            "service_node_glances_port": 61208,
            "service_node_webproc_port": 8080,
            "github_token": "test-token",
        }
        context = ServiceContext(
            config=config,
            fritz=fritz,
            generate_qr=lambda value: f"qr:{value}",
            public_url="https://portal.example.com",
            ntfy_token="ntfy-token",
            ntfy_topic_url="https://ntfy.example.com/topic",
        )
        session = {"type": "all", "transaction_id": "transaction-id"}

        with (
            patch(
                "homelab_captive_portal.services.registry.headscale.remote_host_details",
                return_value={"authkey": "headscale-key"},
            ),
            patch(
                "homelab_captive_portal.services.registry.openvpn.create_profile",
                return_value=("profile", "download-url", "openvpn-qr"),
            ),
        ):
            apply_approval(session, "AA:BB", context)

        self.assertEqual("approved", session["status"])
        self.assertTrue(session["all_approved"])
        self.assertTrue(session["wireguard_approved"])
        self.assertTrue(session["xray_approved"])
        self.assertTrue(session["matrix_approved"])
        self.assertEqual("profile", session["openvpn_config"])
        self.assertEqual("headscale-key", session["authkey"])
        self.assertEqual("test-network", session["ssid"])
        self.assertEqual(2, fritz.call_action.call_count)


if __name__ == "__main__":
    unittest.main()
