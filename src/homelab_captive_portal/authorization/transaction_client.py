"""Fail-closed client for the central authentication transaction API."""

import requests


TRANSACTION_STATES = {
    "pending",
    "approved",
    "denied",
    "expired",
    "cancelled",
    "consumed",
}


class TransactionProtocolError(RuntimeError):
    """The authentication server returned an invalid protocol response."""


class TransactionClient:
    def __init__(self, server_url, client_id, client_secret, request_timeout=5):
        if not server_url or not client_id or not client_secret:
            raise ValueError("server_url, client_id and client_secret are required")
        self.server_url = server_url.rstrip("/")
        self.headers = {
            "X-Auth-Client": client_id,
            "Authorization": f"Bearer {client_secret}",
        }
        self.request_timeout = request_timeout

    def _url(self, path=""):
        return f"{self.server_url}/api/v1/transactions{path}"

    @staticmethod
    def _json_object(response):
        try:
            payload = response.json()
        except ValueError as error:
            raise TransactionProtocolError(
                "authentication server returned invalid JSON"
            ) from error
        if not isinstance(payload, dict):
            raise TransactionProtocolError(
                "authentication server returned a non-object response"
            )
        return payload

    def create(self, context):
        response = requests.post(
            self._url(),
            json=context,
            headers=self.headers,
            timeout=self.request_timeout,
        )
        response.raise_for_status()
        payload = self._json_object(response)
        if (
            not isinstance(payload.get("id"), str)
            or not payload["id"]
            or payload.get("state") != "pending"
        ):
            raise TransactionProtocolError("invalid transaction creation response")
        return payload

    def status(self, transaction_id):
        response = requests.get(
            self._url(f"/{transaction_id}"),
            headers=self.headers,
            timeout=self.request_timeout,
        )
        response.raise_for_status()
        state = self._json_object(response).get("state")
        if state not in TRANSACTION_STATES:
            raise TransactionProtocolError("unknown transaction state")
        return state

    def consume(self, transaction_id):
        response = requests.post(
            self._url(f"/{transaction_id}/consume"),
            headers=self.headers,
            timeout=self.request_timeout,
        )
        if response.status_code != 200:
            return False
        payload = self._json_object(response)
        return payload.get("approved") is True and payload.get("state") == "consumed"

    def cancel(self, transaction_id):
        response = requests.post(
            self._url(f"/{transaction_id}/cancel"),
            headers=self.headers,
            timeout=self.request_timeout,
        )
        return response.status_code == 200
