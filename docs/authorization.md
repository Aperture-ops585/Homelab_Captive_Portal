# Authorization

The central authentication database and WebAuthn verification are authoritative.
The portal never accepts an ntfy message as a decision.

```text
Portal    -> POST /api/v1/transactions              -> pending
Approver  -> WebAuthn approve or deny               -> server state
Portal    -> GET /api/v1/transactions/{id}          -> approved
Portal    -> POST /api/v1/transactions/{id}/consume -> approved=true
Portal    -> perform the requested action
```

Only the final consume response permits an action. Network errors, malformed
responses, expiry, denial, cancellation and consumed replays fail closed.

## Provision the client

Run on the authentication-server host:

```sh
cd /opt/auth-server
PYTHONPATH=src python scripts/manage_clients.py homelab_captive_portal \
  --name "Homelab Captive Portal" \
  --server-url https://web-auth.example.com \
  --config-path /tmp/homelab-portal-auth-client.json
```

Install the generated identity on the portal host:

```sh
sudo install -d -o root -g homelab-portal -m 750 /etc/homelab-captive-portal
sudo install -o root -g homelab-portal -m 640 \
  /tmp/homelab-portal-auth-client.json \
  /etc/homelab-captive-portal/auth-client.json
rm /tmp/homelab-portal-auth-client.json
```

Point `auth_client_config_path` in the portal configuration at the installed
file. Environment overrides are also supported:

```sh
export AUTH_CLIENT_CONFIG=/etc/homelab-captive-portal/auth-client.json
# Or set AUTH_SERVER_URL, AUTH_CLIENT_ID and AUTH_CLIENT_SECRET.
```
