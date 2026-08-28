import unittest

from homelab_captive_portal.services.remote_host import build_remote_host_scripts


class RemoteHostScriptTests(unittest.TestCase):
    def test_shared_values_are_rendered_in_each_payload(self):
        scripts = build_remote_host_scripts(
            "https://headscale.example.com",
            "auth-key",
            "ssh-password",
            "https://portal.example.com",
        )

        self.assertEqual({"colab", "kaggle", "bash"}, set(scripts))
        for payload in scripts.values():
            self.assertIn("https://headscale.example.com", payload)
            self.assertIn("auth-key", payload)
            self.assertIn("ssh-password", payload)
            self.assertIn("https://portal.example.com", payload)


if __name__ == "__main__":
    unittest.main()
