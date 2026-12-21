#!/bin/bash
# Read-only preflight checks for the Raspberry Pi side of the JODU52140 bridge.
# Run with sudo (or a user that can talk to Docker):
#   sudo ./scripts/pi/preflight.sh
set -u

ODU_HOST="${ODU_HOST:-192.168.225.1}"
failures=0
warnings=0

ok()   { echo "[ OK ] $*"; }
warn() { echo "[WARN] $*"; warnings=$((warnings + 1)); }
bad()  { echo "[FAIL] $*"; failures=$((failures + 1)); }

echo "== Host =="
uname -a
if [ -r /etc/os-release ]; then
    # shellcheck disable=SC1091
    . /etc/os-release
    echo "OS: ${PRETTY_NAME:-unknown}"
fi

if [ "$(uname -m)" = "aarch64" ]; then
    ok "64-bit ARM (aarch64) host"
else
    bad "This deployment targets aarch64 (Raspberry Pi OS 64-bit). Detected: $(uname -m)"
fi

echo "== Required commands =="
for cmd in docker python3 ssh curl tar sha256sum modprobe ip; do
    if command -v "$cmd" >/dev/null 2>&1; then
        ok "command available: $cmd"
    else
        bad "missing command: $cmd"
    fi
done

if [ "$(id -u)" -eq 0 ]; then
    ok "running as root"
else
    warn "not running as root; install/start scripts and Docker may require sudo"
fi

echo "== Docker =="
if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
    ok "Docker daemon reachable ($(docker --version 2>/dev/null))"
    arch="$(docker info --format '{{.Architecture}}' 2>/dev/null || true)"
    [ -n "$arch" ] && ok "Docker architecture: $arch"
else
    bad "Docker is not installed or the daemon is not reachable (run with sudo or check docker.service)"
fi

echo "== TUN device for strongSwan =="
if [ -c /dev/net/tun ]; then
    ok "/dev/net/tun is present"
else
    bad "/dev/net/tun is missing; enable TUN support before starting gsm-sip-bridge"
fi

echo "== Kernel modules for IMS netns/veth =="
for mod in xfrm_user xfrm_interface; do
    if modprobe -n "$mod" >/dev/null 2>&1; then
        ok "module available: $mod"
    else
        warn "module not currently loadable: $mod (install matching kernel modules or check kernel)"
    fi
done

echo "== ODU management network =="
for port in 23 22; do
    if timeout 3 bash -c "</dev/tcp/${ODU_HOST}/${port}" >/dev/null 2>&1; then
        ok "ODU ${ODU_HOST}:${port} reachable"
    elif [ "$port" = "23" ]; then
        warn "ODU ${ODU_HOST}:23 not reachable (check LAN/route; stock telnet is needed for ODU setup)"
    else
        warn "ODU ${ODU_HOST}:22 not reachable (run scripts/odu/install_dropbear_52140.py first)"
    fi
done

echo "== Ports used by this stack =="
if command -v ss >/dev/null 2>&1; then
    ss -lntup 2>/dev/null | grep -E ':(5060|5062|8080|8090)\b' || echo "No listeners currently using 5060/5062/8080/8090 (or ss showed none)."
fi

echo
echo "Preflight complete: ${failures} failure(s), ${warnings} warning(s)."
if [ "$failures" -ne 0 ]; then
    echo "Fix failures before continuing. Warnings for ODU/missing modules are expected before the ODU and install steps."
    exit 1
fi
exit 0
