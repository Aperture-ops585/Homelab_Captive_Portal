"""Generate remote-host bootstrap payloads."""


def _build_notebook(platform, success_subject, headscale_url, authkey, ssh_password, public_url):
    title = platform.upper()
    return (
        f"# ==================== TAILSCALE & SSH {title} SETUP ====================\n"
        f"# 1. Install Tailscale\n"
        f"!curl -fsSL https://tailscale.com/install.sh | sh\n\n"
        f"# 2. Start tailscaled in userspace mode\n"
        f"import subprocess\n"
        f"import time\n"
        f"subprocess.Popen([\n"
        f"    'tailscaled',\n"
        f"    '--tun=userspace-networking',\n"
        f"    '--socks5-server=localhost:1055',\n"
        f"    '--outbound-http-proxy-listen=localhost:1055'\n"
        f"])\n"
        f"time.sleep(3)\n\n"
        f"# 3. Connect to Headscale\n"
        f"!tailscale up --login-server {headscale_url} --authkey {authkey} --accept-routes\n\n"
        f"# 4. Install and start OpenSSH\n"
        f"!apt-get update && apt-get install -y openssh-server\n"
        f"!mkdir -p /var/run/sshd\n"
        f"!echo 'root:{ssh_password}' | chpasswd\n"
        f"!sed -i 's/#PermitRootLogin prohibit-password/PermitRootLogin yes/' /etc/ssh/sshd_config\n"
        f"!sed -i 's/#PasswordAuthentication yes/PasswordAuthentication yes/' /etc/ssh/sshd_config\n"
        f"!ssh-keygen -A\n"
        f"subprocess.Popen(['/usr/sbin/sshd', '-D'])\n\n"
        f"# 5. Install the remote IDE server\n"
        f"!mkdir -p ~/.antigravity-ide-server/bin\n"
        f"!curl -fsSL -o /tmp/server.tar.gz {public_url}/api/download/ide-server\n"
        f"!tar -xzf /tmp/server.tar.gz -C ~/.antigravity-ide-server/bin/\n"
        f"!rm -f /tmp/server.tar.gz\n\n"
        f"print('Connected {success_subject} to Headscale')\n"
        f"print('SSH Username: root')\n"
        f"print('SSH Password: {ssh_password}')\n"
        f"!tailscale ip -4\n"
    )


def build_remote_host_scripts(headscale_url, authkey, ssh_password, public_url):
    colab_code = _build_notebook(
        "Google Colab", "Colab instance",
        headscale_url, authkey, ssh_password, public_url,
    )
    kaggle_code = _build_notebook(
        "Kaggle", "Kaggle kernel",
        headscale_url, authkey, ssh_password, public_url,
    )

    bash_code = (
        f"#!/bin/bash\n"
        f"# ==================== REMOTE IDE HOST BASH SETUP ====================\n"
        f"# This script installs Tailscale, connects to Headscale, sets up SSH,\n"
        f"# and pre-installs the Antigravity IDE remote server on any Linux host.\n\n"
        f"set -e\n\n"
        f"echo '=== 1. Installing Tailscale ==='\n"
        f"if ! command -v tailscale &> /dev/null; then\n"
        f"    curl -fsSL https://tailscale.com/install.sh | sh\n"
        f"else\n"
        f"    echo 'Tailscale is already installed.'\n"
        f"fi\n\n"
        f"echo '=== 2. Starting and Connecting Tailscale to Headscale ==='\n"
        f"if command -v systemctl &> /dev/null && systemctl is-system-running &> /dev/null; then\n"
        f"    sudo systemctl enable --now tailscaled\n"
        f"    sleep 2\n"
        f"    sudo tailscale up --login-server {headscale_url} --authkey {authkey} --accept-routes\n"
        f"else\n"
        f"    echo 'Systemd not detected. Starting tailscaled in userspace background mode...'\n"
        f"    sudo tailscaled --tun=userspace-networking --socks5-server=localhost:1055 --outbound-http-proxy-listen=localhost:1055 > /dev/null 2>&1 &\n"
        f"    sleep 3\n"
        f"    sudo tailscale up --login-server {headscale_url} --authkey {authkey} --accept-routes\n"
        f"fi\n\n"
        f"echo '=== 3. Configuring OpenSSH Server ==='\n"
        f"if command -v apt-get &> /dev/null; then\n"
        f"    sudo apt-get update && sudo apt-get install -y openssh-server\n"
        f"elif command -v yum &> /dev/null; then\n"
        f"    sudo yum install -y openssh-server\n"
        f"elif command -v dnf &> /dev/null; then\n"
        f"    sudo dnf install -y openssh-server\n"
        f"elif command -v pacman &> /dev/null; then\n"
        f"    sudo pacman -S --noconfirm openssh\n"
        f"fi\n\n"
        f"sudo mkdir -p /var/run/sshd\n"
        f"CURRENT_USER=$(whoami)\n"
        f"echo \"Setting SSH password for $CURRENT_USER...\"\n"
        f"echo \"$CURRENT_USER:{ssh_password}\" | sudo chpasswd\n\n"
        f"sudo sed -i 's/#PermitRootLogin prohibit-password/PermitRootLogin yes/' /etc/ssh/sshd_config\n"
        f"sudo sed -i 's/#PasswordAuthentication yes/PasswordAuthentication yes/' /etc/ssh/sshd_config\n"
        f"if grep -q 'PasswordAuthentication no' /etc/ssh/sshd_config; then\n"
        f"    sudo sed -i 's/PasswordAuthentication no/PasswordAuthentication yes/' /etc/ssh/sshd_config\n"
        f"fi\n\n"
        f"sudo ssh-keygen -A\n\n"
        f"if command -v systemctl &> /dev/null && systemctl is-system-running &> /dev/null; then\n"
        f"    sudo systemctl restart ssh || sudo systemctl restart sshd\n"
        f"else\n"
        f"    sudo /usr/sbin/sshd -D > /dev/null 2>&1 &\n"
        f"fi\n\n"
        f"echo '=== 4. Pre-installing Antigravity IDE Remote Server ==='\n"
        f"mkdir -p ~/.antigravity-ide-server/bin\n"
        f"curl -fsSL -o /tmp/server.tar.gz {public_url}/api/download/ide-server\n"
        f"tar -xzf /tmp/server.tar.gz -C ~/.antigravity-ide-server/bin/\n"
        f"rm -f /tmp/server.tar.gz\n\n"
        f"echo '=== Setup Complete! ==='\n"
        f"echo 'SSH Username: '$CURRENT_USER\n"
        f"echo 'SSH Password: {ssh_password}'\n"
        f"echo 'Tailscale IP Address:'\n"
        f"tailscale ip -4\n"
        f"echo '======================================================'\n"
    )

    return {
        "colab": colab_code,
        "kaggle": kaggle_code,
        "bash": bash_code,
    }
