# Deployment

## Install

```sh
sudo useradd --system --user-group --home-dir /opt/homelab-captive-portal \
  --shell /usr/sbin/nologin homelab-portal
cd /opt/homelab-captive-portal
python -m venv .venv
.venv/bin/pip install .

cp -n deployment/examples/config.json.example config.json
cp -n deployment/examples/credentials.json.example credentials.json
${EDITOR:-vi} config.json
${EDITOR:-vi} credentials.json

sudo install -d -o root -g homelab-portal -m 750 /etc/homelab-captive-portal
sudo install -o root -g homelab-portal -m 640 \
  config.json /etc/homelab-captive-portal/config.json
sudo install -o root -g homelab-portal -m 640 \
  credentials.json /etc/homelab-captive-portal/credentials.json
```

## systemd

Review paths and the service account in
[`deployment/systemd/homelab-captive-portal.service`](../deployment/systemd/homelab-captive-portal.service),
especially `WorkingDirectory` and `ExecStart`, then install it:

```sh
sudo install -o root -g root -m 644 \
  deployment/systemd/homelab-captive-portal.service \
  /etc/systemd/system/homelab-captive-portal.service
sudo systemctl daemon-reload
sudo systemctl enable --now homelab-captive-portal
sudo systemctl status homelab-captive-portal --no-pager
```

Keep `--workers 1`: portal sessions and execution locks are process-local.

## nginx

Replace the example hostname and certificate paths in
[`deployment/nginx/homelab-captive-portal.conf`](../deployment/nginx/homelab-captive-portal.conf),
then install it:

```sh
sudo install -o root -g root -m 644 \
  deployment/nginx/homelab-captive-portal.conf \
  /etc/nginx/sites-available/homelab-captive-portal.conf
sudo ln -s /etc/nginx/sites-available/homelab-captive-portal.conf \
  /etc/nginx/sites-enabled/homelab-captive-portal.conf
sudo nginx -t
sudo systemctl reload nginx
```

Check both layers:

```sh
curl -fsS http://127.0.0.1:5002/ >/dev/null
curl -fsS https://homelab-portal.example.com/ >/dev/null
```

`/api/download/ide-server` is intentionally public because approved bootstrap
scripts download that package from a new remote host. Do not place credentials or
private configuration inside the archive.
