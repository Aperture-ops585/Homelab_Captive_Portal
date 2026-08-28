let requestedType = '';
let activeTab = 'guest';
let allServicesApproved = false;
let sessionData = null;
const internetRedirectUrl = document.body.dataset.internetRedirectUrl;

// ── Device Switcher Logic ──
const DEVICES = {
    'gateway': { label: 'gateway', meta: 'Local Machine',      online: true  },
    'service-node': { label: 'service-node', meta: 'Termux / Android', online: false },
};

let activeDevice = (new URLSearchParams(window.location.search)).get('device') || 'gateway';

function initDeviceUI() {
    // Mark the correct option as active on load
    Object.keys(DEVICES).forEach(id => {
        const btn = document.getElementById(`devOpt-${id}`);
        if (btn) btn.classList.toggle('active', id === activeDevice);
    });
    document.getElementById('activeDeviceLabel').textContent = activeDevice;
    const dot = document.getElementById('activeDeviceDot');
    dot.style.backgroundColor = DEVICES[activeDevice]?.online ? 'var(--success)' : '#757575';

    // Show correct menu container
    if (activeDevice === 'service-node') {
        document.getElementById('menu-gateway').style.display = 'none';
        document.getElementById('menu-service-node').style.display = 'flex';
    } else {
        document.getElementById('menu-gateway').style.display = 'flex';
        document.getElementById('menu-service-node').style.display = 'none';
    }
}

function toggleDeviceDropdown() {
    const dd = document.getElementById('deviceDropdown');
    const btn = document.getElementById('btnSettings');
    const open = dd.classList.toggle('open');
    btn.setAttribute('aria-expanded', open);
}

function switchDevice(deviceId) {
    if (deviceId === activeDevice) {
        document.getElementById('deviceDropdown').classList.remove('open');
        document.getElementById('btnSettings').setAttribute('aria-expanded', false);
        return;
    }
    // Persist the selected portal view in the URL.
    const url = new URL(window.location.href);
    url.searchParams.set('device', deviceId);
    window.location.href = url.toString();
}

// Close dropdown when clicking outside
document.addEventListener('click', function(e) {
    const switcher = document.getElementById('deviceSwitcher');
    if (switcher && !switcher.contains(e.target)) {
        document.getElementById('deviceDropdown').classList.remove('open');
        document.getElementById('btnSettings').setAttribute('aria-expanded', false);
    }
});

// Names mapping for user displays
const serviceNames = {
    guest: "Guest Wi-Fi",
    homelab: "Homelab Private Wi-Fi",
    wireguard: "WireGuard VPN",
    headscale: "Headscale VPN",
    remote_host: "Remote Host",
    openvpn: "OpenVPN",
    ntfy: "Ntfy Notification Server",
    github: "GitHub API Gateway",
    xray: "Xray Proxy",
    matrix: "Matrix Chat Homeserver",
    admin: "Service Admin Console",
    wireguard_service_node: "WireGuard VPN",
    monitor_service_node: "Glances Monitor",
    admin_service_node: "Service Admin Console"
};

// Descriptions for lock screen prompts
const serviceDescs = {
    guest: "Request dynamic internet access bypass on the network gateway.",
    homelab: "Access credentials and SSID configurations for the private core network.",
    wireguard: "Generate secure client configuration keys and access tunnels for the gateway.",
    headscale: "Retrieve reusable pre-authorized node registration keys for the Headscale network mesh.",
    remote_host: "Obtain tailscaled connection codes and container passwords to mount IDE hosts.",
    openvpn: "Generate and download OpenVPN client configuration files.",
    ntfy: "Access topics and authorization tokens for push notifications.",
    github: "Obtain a secure developer access token to GitHub repositories.",
    xray: "Generate credentials for bypass nodes in restricted network configurations.",
    matrix: "Register a secure chat account on the self-hosted Matrix Synapse node.",
    admin: "Access direct control panel dashboards of homelab backend docker services.",
    wireguard_service_node: "Access WireGuard client tunnel configuration for service-node.",
    monitor_service_node: "Access Glances system resource statistics for service-node.",
    admin_service_node: "Check status of local custom services and access dnsmasq configuration panel on service-node."
};

function setStatus(text, stateClass) {
    const statusDiv = document.getElementById("status");
    const statusMsg = document.getElementById("statusMsg");
    statusDiv.style.display = "flex";
    statusMsg.textContent = text;
    statusDiv.className = "status-container"; // Reset class list
    if (stateClass) {
        statusDiv.classList.add(stateClass);
    }
}

function switchActiveTab(tabName) {
    activeTab = tabName;

    // Highlight sidebar tab
    document.querySelectorAll('.menu-item').forEach(btn => {
        btn.classList.remove('active');
    });
    document.getElementById(`tabBtn-${tabName}`).classList.add('active');

    // Hide all reveal panels and the lock screen
    hideAllPanels();

    // Render view state depending on authorization
    if (allServicesApproved || (sessionData && sessionData.status === 'approved' && (sessionData.type === tabName || (tabName === 'remote_host' && (sessionData.type === 'colab' || sessionData.type === 'kaggle'))))) {
        renderApprovedTab(tabName, sessionData);
    } else {
        // Show lock screen
        document.getElementById("lockTitle").textContent = `${serviceNames[tabName]} Locked`;
        document.getElementById("lockDesc").textContent = serviceDescs[tabName];
        document.getElementById("lockScreen").style.display = "block";
    }
}

function switchActiveTabSilently(tabName) {
    activeTab = tabName;
    document.querySelectorAll('.menu-item').forEach(btn => {
        btn.classList.remove('active');
    });
    document.getElementById(`tabBtn-${tabName}`).classList.add('active');
}

function hideAllPanels() {
    document.querySelectorAll('[data-service-panel]').forEach(panel => {
        panel.style.display = 'none';
    });
}

function requestCurrentTabAccess() {
    requestAccess(activeTab);
}

async function requestAccess(type) {
    requestedType = type;
    const label = type === 'all' ? 'All Services' : serviceNames[type];
    setStatus(
        `Verification requested for ${label}. Check your approving device.`,
        "status-waiting"
    );

    try {
        const response = await fetch('/api/access-requests', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({type})
        });
        const data = await response.json();
        if (!response.ok || data.status === 'error') {
            throw new Error(data.message || 'Authentication request failed.');
        }
        pollStatus(data.poll_after_ms);
    } catch (error) {
        setStatus(error.message || "Failed to create authorization request.", "status-error");
        setTimeout(() => {
            document.getElementById("status").style.display = "none";
        }, 3000);
    }
}

function handleApprovedStatus(data) {
    const statusDiv = document.getElementById("status");
    sessionData = data;
    setStatus("Access granted. Loading service details...", "status-success");

    setTimeout(() => {
        statusDiv.style.display = "none";
        if (data.all_approved) {
            allServicesApproved = true;
            updateAllBadges(true);
            renderApprovedTab(activeTab, data);
            return;
        }
        updateSingleBadge(data.type, true);
        if (['colab', 'kaggle', 'remote_host'].includes(data.type)) {
            updateSingleBadge('remote_host', true);
        }
        renderApprovedTab(data.type, data);
    }, 1000);
}

function handleTerminalStatus(data) {
    const reason = data.status === 'denied'
        ? 'Access denied.'
        : (data.message || `Authorization ${data.status}.`);
    setStatus(reason, "status-error");
    setTimeout(() => {
        document.getElementById("status").style.display = "none";
    }, 3000);
}

function pollStatus(pollAfterMs = 1000) {
    const delay = Math.min(Math.max(Number(pollAfterMs) || 1000, 500), 5000);
    const deadline = Date.now() + 120000;
    const terminalStates = ['denied', 'expired', 'cancelled', 'consumed', 'error'];

    async function poll() {
        if (Date.now() >= deadline) {
            handleTerminalStatus({status: 'expired', message: 'Authorization timed out.'});
            return;
        }
        try {
            const response = await fetch('/api/status');
            const data = await response.json();
            if (!response.ok) {
                throw new Error(data.message || 'Authentication status unavailable.');
            }
            if (data.status === 'approved') {
                handleApprovedStatus(data);
                return;
            }
            if (terminalStates.includes(data.status)) {
                handleTerminalStatus(data);
                return;
            }
        } catch (error) {
            setStatus("Authentication server unavailable; retrying...", "status-waiting");
        }
        setTimeout(poll, delay);
    }

    setTimeout(poll, delay);
}

function updateAllBadges(unlocked) {
    const list = ['guest', 'homelab', 'wireguard', 'headscale', 'remote_host', 'openvpn', 'ntfy', 'github', 'xray', 'matrix', 'admin', 'wireguard_service_node', 'monitor_service_node', 'admin_service_node'];
    list.forEach(type => {
        updateSingleBadge(type, unlocked);
    });
}

function updateSingleBadge(type, unlocked) {
    const badge = document.getElementById(`badge-${type}`);
    if (badge) {
        if (unlocked) {
            badge.textContent = "Unlocked";
            badge.className = "lock-badge unlocked";
        } else {
            badge.textContent = "Locked";
            badge.className = "lock-badge locked";
        }
    }
}

function renderApprovedTab(type, data) {
    hideAllPanels();

    // Map sub-types colab/kaggle to remote_host
    if (type === 'colab' || type === 'kaggle') {
        type = 'remote_host';
        switchActiveTabSilently('remote_host');
    }

    if (type === 'guest') {
        if (allServicesApproved) {
            document.getElementById("guestReveal").style.display = "block";
        } else {
            setStatus("Access Granted! Redirecting to internet gateway...", "status-success");
            setTimeout(() => window.location.href = internetRedirectUrl, 1500);
        }
    } else if (type === 'homelab') {
        document.getElementById("revealSSID").textContent = data.ssid;
        document.getElementById("revealPass").textContent = data.pass;
        document.getElementById("revealQR").src = "data:image/png;base64," + data.qr;
        document.getElementById("homelabReveal").style.display = "block";
    } else if (type === 'wireguard') {
        document.getElementById("wireguardReveal").style.display = "block";
        if (data.config || data.wireguard_config) {
            document.getElementById("wgRegisterPrompt").style.display = "none";
            document.getElementById("revealWgConfig").value = data.config || data.wireguard_config;
            document.getElementById("revealWgQR").src = "data:image/png;base64," + data.qr;
            document.getElementById("wgConfigDetails").style.display = "block";
        } else {
            document.getElementById("wgRegisterPrompt").style.display = "block";
            document.getElementById("wgConfigDetails").style.display = "none";
        }
    } else if (type === 'headscale') {
        document.getElementById("revealHsCommand").textContent = data.command;
        document.getElementById("revealHsURL").textContent = data.login_server;
        document.getElementById("revealHsKey").textContent = data.authkey;
        document.getElementById("headscaleReveal").style.display = "block";
    } else if (type === 'remote_host') {
        document.getElementById("revealColabCode").value = data.colab_code || data.notebook_code || '';
        document.getElementById("revealKaggleCode").value = data.kaggle_code || '';
        document.getElementById("revealBashCode").value = data.bash_code || '';
        document.getElementById("revealRemoteSshPass").textContent = data.ssh_password;
        document.getElementById("revealRemoteURL").textContent = data.login_server;
        document.getElementById("revealRemoteKey").textContent = data.authkey;
        document.getElementById("remoteHostReveal").style.display = "block";
        switchRemoteTab('colab'); // Default tab within panel
    } else if (type === 'openvpn') {
        document.getElementById("revealOvpnConfig").value = data.openvpn_config || data.config;
        document.getElementById("revealOvpnDownload").href = data.openvpn_download_url || data.download_url;
        document.getElementById("revealOvpnQR").src = "data:image/png;base64," + (data.openvpn_qr || data.qr);
        document.getElementById("openvpnReveal").style.display = "block";
    } else if (type === 'ntfy') {
        document.getElementById("revealNtfyToken").value = data.token;
        document.getElementById("revealNtfyTopic").textContent = data.topic_url;
        document.getElementById("revealNtfyResponse").textContent = data.response_url;
        document.getElementById("ntfyReveal").style.display = "block";
    } else if (type === 'github') {
        document.getElementById("revealGithubToken").value = data.github_token || data.token;
        document.getElementById("githubReveal").style.display = "block";
    } else if (type === 'xray') {
        document.getElementById("xrayReveal").style.display = "block";
        if (data.config || data.xray_config) {
            document.getElementById("xrayRegisterPrompt").style.display = "none";
            document.getElementById("revealXrayConfig").value = data.config || data.xray_config;
            document.getElementById("revealXrayQR").src = "data:image/png;base64," + data.qr;
            document.getElementById("xrayConfigDetails").style.display = "block";
        } else {
            document.getElementById("xrayRegisterPrompt").style.display = "block";
            document.getElementById("xrayConfigDetails").style.display = "none";
        }
    } else if (type === 'matrix') {
        document.getElementById("matrixReveal").style.display = "block";
        if (data.matrix_user_id) {
            document.getElementById("matrixRegisterPrompt").style.display = "none";
            document.getElementById("revealMatrixUserId").textContent = data.matrix_user_id;
            document.getElementById("matrixSuccessDetails").style.display = "block";
        } else {
            document.getElementById("matrixRegisterPrompt").style.display = "block";
            document.getElementById("matrixSuccessDetails").style.display = "none";
        }
    } else if (type === 'admin') {
        document.getElementById("adminReveal").style.display = "block";
    } else if (type === 'wireguard_service_node') {
        document.getElementById("wireguard_service_nodeReveal").style.display = "block";
        const configVal = data.wireguard_service_node_config || data.config;
        const qrVal = data.wireguard_service_node_qr || data.qr;
        if (configVal) {
            document.getElementById("serviceNodeWgRegisterPrompt").style.display = "none";
            document.getElementById("revealServiceNodeWgConfig").value = configVal;
            document.getElementById("revealServiceNodeWgQR").src = "data:image/png;base64," + qrVal;
            document.getElementById("serviceNodeWgConfigDetails").style.display = "block";
        } else {
            document.getElementById("serviceNodeWgRegisterPrompt").style.display = "block";
            document.getElementById("serviceNodeWgConfigDetails").style.display = "none";
        }
    } else if (type === 'monitor_service_node') {
        document.getElementById("revealServiceNodeMonitorIP").textContent = data.tailscale_ip;
        document.getElementById("revealServiceNodeMonitorPort").textContent = data.glances_port;
        document.getElementById("revealServiceNodeMonitorLink").href = `http://${data.tailscale_ip}:${data.glances_port}`;
        document.getElementById("monitor_service_nodeReveal").style.display = "block";
    } else if (type === 'admin_service_node') {
        const container = document.getElementById("serviceNodeAdminServicesList");
        container.innerHTML = "";

        const serviceList = [
            { key: "unbound", label: "Unbound DNS Resolver" },
            { key: "dnsmasq", label: "Dnsmasq DHCP/DNS Server" },
            { key: "webproc", label: "Webproc UI Daemon" },
            { key: "wireguard", label: "WireGuard Tunnel (wg0)" },
            { key: "tailscale", label: "Tailscale Mesh VPN" },
            { key: "glances", label: "Glances System Monitor" }
        ];

        serviceList.forEach(s => {
            const status = (data.services || {})[s.key] || "Offline";
            const isOnline = status === "Online";
            const badgeClass = isOnline ? "lock-badge unlocked" : "lock-badge locked";

            const row = document.createElement("div");
            row.className = "detail-row";
            row.style.justifyContent = "space-between";
            row.style.borderBottom = "1px solid #E0E0E0";
            row.style.paddingBottom = "8px";
            row.style.marginBottom = "8px";

            row.innerHTML = `
                <strong style="width: auto;">${s.label}</strong>
                <span class="${badgeClass}" style="font-family: 'Space Mono', monospace; font-size: 0.75rem; font-weight: bold; text-transform: uppercase;">${status}</span>
            `;
            container.appendChild(row);
        });

        document.getElementById("revealServiceNodeWebprocPort").textContent = data.webproc_port || "8080";
        document.getElementById("revealServiceNodeWebprocLink").href = `http://${data.device_ip}:${data.webproc_port}`;
        document.getElementById("revealServiceNodeGlancesAdminLink").href = `http://${data.device_ip}:${data.glances_port}`;
        document.getElementById("admin_service_nodeReveal").style.display = "block";
    }
}

function copyCode(elementId) {
    const textarea = document.getElementById(elementId);
    navigator.clipboard.writeText(textarea.value)
    .then(() => {
        alert('Connection configuration copied to clipboard!');
    })
    .catch(err => {
        textarea.select();
        document.execCommand('copy');
        alert('Connection configuration copied to clipboard!');
    });
}

// Inside remote host panel tabs
function switchRemoteTab(tabName) {
    document.querySelectorAll('.tab-panel').forEach(panel => {
        panel.style.display = 'none';
    });
    document.querySelectorAll('.btn-tab').forEach(btn => {
        btn.classList.remove('active');
    });

    if (tabName === 'colab') {
        document.getElementById('panelColab').style.display = 'block';
        document.getElementById('tabColab').classList.add('active');
    } else if (tabName === 'kaggle') {
        document.getElementById('panelKaggle').style.display = 'block';
        document.getElementById('tabKaggle').classList.add('active');
    } else if (tabName === 'bash') {
        document.getElementById('panelBash').style.display = 'block';
        document.getElementById('tabBash').classList.add('active');
    }
}

async function runRegistration({
    buttonId,
    statusId,
    url,
    pendingMessage,
    onSuccess
}) {
    const button = document.getElementById(buttonId);
    const statusLabel = document.getElementById(statusId);
    button.classList.add("loading");
    button.disabled = true;
    statusLabel.textContent = pendingMessage;
    statusLabel.style.color = "var(--text-primary)";

    try {
        const response = await fetch(url, {
            method: 'POST',
            headers: {'Content-Type': 'application/json'}
        });
        const data = await response.json();
        if (!response.ok || data.status !== 'success') {
            throw new Error(data.message || 'Registration failed.');
        }
        statusLabel.textContent = "Registration successful.";
        statusLabel.style.color = "var(--success)";
        onSuccess(data);
    } catch (error) {
        statusLabel.textContent = error.message;
        statusLabel.style.color = "var(--error)";
    } finally {
        button.classList.remove("loading");
        button.disabled = false;
    }
}

function showGeneratedConfig(promptId, detailsId, configId, qrId, data) {
    document.getElementById(promptId).style.display = "none";
    document.getElementById(configId).value = data.config;
    document.getElementById(qrId).src = "data:image/png;base64," + data.qr;
    document.getElementById(detailsId).style.display = "block";
}

function performWgRegistration() {
    runRegistration({
        buttonId: "btnWgRegister",
        statusId: "wgRegisterStatus",
        url: "/api/wireguard/register",
        pendingMessage: "Provisioning WireGuard client profile...",
        onSuccess(data) {
            showGeneratedConfig(
                "wgRegisterPrompt", "wgConfigDetails", "revealWgConfig", "revealWgQR", data
            );
            if (sessionData) Object.assign(sessionData, {config: data.config, qr: data.qr});
        }
    });
}

function performServiceNodeWgRegistration() {
    runRegistration({
        buttonId: "btnServiceNodeWgRegister",
        statusId: "serviceNodeWgRegisterStatus",
        url: "/api/wireguard-service-node/register",
        pendingMessage: "Provisioning service-node WireGuard profile...",
        onSuccess(data) {
            showGeneratedConfig(
                "serviceNodeWgRegisterPrompt", "serviceNodeWgConfigDetails",
                "revealServiceNodeWgConfig", "revealServiceNodeWgQR", data
            );
            if (!sessionData) return;
            if (sessionData.all_approved) {
                Object.assign(sessionData, {
                    wireguard_service_node_config: data.config,
                    wireguard_service_node_qr: data.qr
                });
            } else {
                Object.assign(sessionData, {config: data.config, qr: data.qr});
            }
        }
    });
}

function performXrayRegistration() {
    runRegistration({
        buttonId: "btnXrayRegister",
        statusId: "xrayRegisterStatus",
        url: "/api/xray/register",
        pendingMessage: "Registering proxy client...",
        onSuccess(data) {
            showGeneratedConfig(
                "xrayRegisterPrompt", "xrayConfigDetails",
                "revealXrayConfig", "revealXrayQR", data
            );
            if (sessionData) Object.assign(sessionData, {config: data.config, qr: data.qr});
        }
    });
}

function performMatrixRegistration() {
    const usernameInput = document.getElementById("matrixRegUsername");
    const passwordInput = document.getElementById("matrixRegPassword");
    const btn = document.getElementById("btnMatrixRegister");
    const statusLabel = document.getElementById("matrixRegisterStatus");

    const username = usernameInput.value.trim();
    const password = passwordInput.value.trim();

    if (!username || !password) {
        statusLabel.textContent = "Please fill in all fields.";
        statusLabel.style.color = "var(--error)";
        return;
    }

    if (password.length < 8) {
        statusLabel.textContent = "Password must be at least 8 characters.";
        statusLabel.style.color = "var(--error)";
        return;
    }

    btn.classList.add("loading");
    btn.disabled = true;
    statusLabel.textContent = "Connecting to homeserver API and signing registration keys...";
    statusLabel.style.color = "var(--text-secondary)";

    fetch('/api/matrix/register', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({username: username, password: password})
    })
    .then(res => res.json())
    .then(data => {
        btn.classList.remove("loading");
        btn.disabled = false;

        if (data.status === 'success') {
            document.getElementById("matrixRegisterPrompt").style.display = "none";
            document.getElementById("revealMatrixUserId").textContent = data.user_id;
            document.getElementById("matrixSuccessDetails").style.display = "block";

            if (sessionData) {
                sessionData.matrix_user_id = data.user_id;
            }
        } else {
            statusLabel.textContent = data.message || "Registration failed.";
            statusLabel.style.color = "var(--error)";
        }
    })
    .catch(err => {
        btn.classList.remove("loading");
        btn.disabled = false;
        statusLabel.textContent = "Failed to communicate with authentication gateway.";
        statusLabel.style.color = "var(--error)";
    });
}

function checkActiveSession() {
    fetch('/api/status')
    .then(res => res.json())
    .then(data => {
        if (data.status === 'approved') {
            sessionData = data;
            if (data.all_approved) {
                allServicesApproved = true;
                updateAllBadges(true);
            } else {
                updateSingleBadge(data.type, true);
                if (data.type === 'colab' || data.type === 'kaggle' || data.type === 'remote_host') {
                    updateSingleBadge('remote_host', true);
                }
            }
            switchActiveTab(activeTab);
        } else {
            switchActiveTab(activeDevice === 'service-node' ? 'wireguard_service_node' : 'guest');
        }
    })
    .catch(() => {
        switchActiveTab(activeDevice === 'service-node' ? 'wireguard_service_node' : 'guest');
    });
}

// Initialize display and check active session
initDeviceUI();
checkActiveSession();
