import unittest
from unittest.mock import Mock, patch

from homelab_captive_portal.authorization.transaction_client import (
    TransactionClient,
    TransactionProtocolError,
)


class TransactionClientTests(unittest.TestCase):
    def setUp(self):
        self.client = TransactionClient(
            "https://web-auth.example.com/", "homelab_captive_portal", "secret"
        )

    @patch("homelab_captive_portal.authorization.transaction_client.requests.post")
    def test_create_uses_machine_credentials(self, post):
        response = Mock()
        response.json.return_value = {"id": "transaction-id", "state": "pending"}
        post.return_value = response
        context = {
            "user": "device",
            "service": "HomelabCaptivePortal",
            "action": "Guest Wi-Fi Access",
            "hostname": "portal.example.com",
        }

        self.assertEqual("transaction-id", self.client.create(context)["id"])
        post.assert_called_once_with(
            "https://web-auth.example.com/api/v1/transactions",
            json=context,
            headers={
                "X-Auth-Client": "homelab_captive_portal",
                "Authorization": "Bearer secret",
            },
            timeout=5,
        )
        response.raise_for_status.assert_called_once_with()

    @patch("homelab_captive_portal.authorization.transaction_client.requests.get")
    def test_unknown_status_fails_closed(self, get):
        response = Mock()
        response.json.return_value = {"state": "ntfy-approved"}
        get.return_value = response

        with self.assertRaises(TransactionProtocolError):
            self.client.status("transaction-id")

    @patch("homelab_captive_portal.authorization.transaction_client.requests.post")
    def test_consume_requires_exact_success_response(self, post):
        response = Mock(status_code=200)
        response.json.return_value = {"state": "consumed", "approved": False}
        post.return_value = response

        self.assertFalse(self.client.consume("transaction-id"))

        response.status_code = 409
        response.json.return_value = {"state": "consumed", "approved": True}
        self.assertFalse(self.client.consume("transaction-id"))


if __name__ == "__main__":
    unittest.main()
