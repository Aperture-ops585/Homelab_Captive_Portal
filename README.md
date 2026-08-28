# Homelab Captive Portal

Captive portal for Fritz!Box guest access and homelab services. A central
WebAuthn transaction server authorizes every action; ntfy only delivers links.

## Layout

```text
src/homelab_captive_portal/  application package
tests/                       unit and authorization-flow tests
docs/                        architecture and operations
deployment/                  config, nginx and systemd examples
assets/                      ignored runtime artifacts
```

## Development

```sh
python -m venv .venv
.venv/bin/pip install -e .
cp -n deployment/examples/config.json.example config.json
cp -n deployment/examples/credentials.json.example credentials.json
cp -n deployment/examples/auth-transaction-client.json.example auth-transaction-client.json
chmod 600 config.json credentials.json auth-transaction-client.json
```

`config.json` contains non-secret settings, `credentials.json` contains local
service secrets, and `auth-transaction-client.json` contains the central
transaction-client identity. All three are ignored by Git.

Edit the three local files, then run:

```sh
HOMELAB_PORTAL_CREDENTIALS="$PWD/credentials.json" \
AUTH_CLIENT_CONFIG="$PWD/auth-transaction-client.json" \
.venv/bin/homelab-captive-portal
```

Run tests:

```sh
PYTHONPATH=src .venv/bin/python -m unittest discover -s tests -v
```

## Operations

- [Architecture and adding services](docs/architecture.md)
- [Authorization flow and client provisioning](docs/authorization.md)
- [Service and reverse-proxy deployment](docs/deployment.md)
