#!/bin/bash
# Read-only health check for an installed JODU52140 VoWiFi/SIP stack.
#
# Usage: sudo ./scripts/pi/verify_stack.sh
# Optional: BRIDGE_DIR=/opt/gsm-sip-bridge sudo -E ./scripts/pi/verify_stack.sh
#
# This script only reads state (systemd, files, Docker, Asterisk CLI, HTTP
# status code). It never restarts or reconfigures anything and never prints
# line credentials, phone numbers, contact IP addresses, or message contents.
set -u

BASE_DIR="${BRIDGE_DIR:-/opt/gsm-sip-bridge}"
PATCHED_SHA256="9a84f1dc19e20c8e7a5785fa3dee596b54b78976a9de474ea04711dc297e7b45"
failures=0
warnings=0

ok()   { echo "[ OK ] $*"; }
warn() { echo "[WARN] $*"; warnings=$((warnings + 1)); }
bad()  { echo "[FAIL] $*"; failures=$((failures + 1)); }

echo "== AT proxy =="
if systemctl is-active --quiet gsm-at-proxy 2>/dev/null; then
    ok "gsm-at-proxy.service is active"
else
    bad "gsm-at-proxy.service is not active (systemctl status gsm-at-proxy)"
fi

if [ -e "$BASE_DIR/ttyODU" ]; then
    target="$(readlink -f "$BASE_DIR/ttyODU" 2>/dev/null || true)"
    if [ -n "$target" ] && [ -c "$target" ]; then
        ok "ttyODU -> $target is a character device"
    else
        bad "ttyODU exists but does not resolve to a character device ($target); at_proxy.py may not be running"
    fi
else
    bad "missing $BASE_DIR/ttyODU; check gsm-at-proxy.service and its log"
fi

if [ -f "$BASE_DIR/logs/at_proxy.log" ]; then
    if grep -q "proxy ready" "$BASE_DIR/logs/at_proxy.log" 2>/dev/null; then
        ok "at_proxy.log contains a proxy-ready entry"
    else
        warn "no 'proxy ready' entry found in at_proxy.log"
    fi
else
    warn "no at_proxy.log yet at $BASE_DIR/logs/at_proxy.log"
fi

if [ -f "$BASE_DIR/.env" ]; then
    perm="$(stat -c '%a' "$BASE_DIR/.env" 2>/dev/null || echo '?')"
    if [ "$perm" = "600" ]; then
        ok ".env permissions are 600"
    else
        warn ".env permissions are $perm; recommend chmod 600 $BASE_DIR/.env"
    fi
else
    bad "missing $BASE_DIR/.env"
fi

if [ -x "$BASE_DIR/askpass.sh" ]; then
    perm="$(stat -c '%a' "$BASE_DIR/askpass.sh" 2>/dev/null || echo '?')"
    if [ "$perm" = "700" ]; then
        ok "askpass.sh is executable with mode 700"
    else
        warn "askpass.sh mode is $perm; recommend chmod 700 $BASE_DIR/askpass.sh"
    fi
else
    bad "missing or non-executable $BASE_DIR/askpass.sh (chmod 700)"
fi

echo "== Kernel modules =="
for mod in xfrm_user xfrm_interface; do
    if grep -q "^${mod} " /proc/modules 2>/dev/null; then
        ok "module loaded: $mod"
    else
        bad "module not loaded: $mod (modprobe $mod)"
    fi
done

echo "== Patched gsm-sip-bridge binary =="
if [ -f "$BASE_DIR/patched/gsm-sip-bridge" ]; then
    actual="$(sha256sum "$BASE_DIR/patched/gsm-sip-bridge" | awk '{print $1}')"
    if [ "$actual" = "$PATCHED_SHA256" ]; then
        ok "patched binary matches pinned SHA-256"
    else
        bad "patched binary SHA-256 mismatch ($actual); Jio setup UPDATE fix may not work"
    fi
else
    bad "missing $BASE_DIR/patched/gsm-sip-bridge; run scripts/pi/fetch_patched_binary.sh"
fi

echo "== Containers =="
if ! command -v docker >/dev/null 2>&1; then
    bad "docker command not found"
else
    bridge_status="$(docker inspect --format '{{.State.Status}}' gsm-sip-bridge 2>/dev/null || echo missing)"
    if [ "$bridge_status" = "running" ]; then
        ok "gsm-sip-bridge container is running"
    else
        bad "gsm-sip-bridge container status: $bridge_status"
    fi

    bridge_health="$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' gsm-sip-bridge 2>/dev/null || echo unknown)"
    case "$bridge_health" in
        healthy) ok "gsm-sip-bridge health check is healthy" ;;
        starting) warn "gsm-sip-bridge health check is still starting; retry in a few seconds" ;;
        *) bad "gsm-sip-bridge health status: $bridge_health (docker logs --tail 100 gsm-sip-bridge)" ;;
    esac

    ast_status="$(docker inspect --format '{{.State.Status}}' asterisk 2>/dev/null || echo missing)"
    if [ "$ast_status" = "running" ]; then
        ok "asterisk container is running"
    else
        bad "asterisk container status: $ast_status"
    fi
fi

echo "== Web UI =="
webui_code="000"
if command -v curl >/dev/null 2>&1; then
    webui_code="$(curl -sS -m 5 -o /dev/null -w '%{http_code}' http://127.0.0.1:8080/login 2>/dev/null || echo 000)"
fi
if [ "$webui_code" = "200" ]; then
    ok "Web UI login page responds HTTP 200 on http://127.0.0.1:8080"
else
    bad "Web UI login page did not return HTTP 200 (got $webui_code); check port 8080 and docker logs gsm-sip-bridge"
fi

echo "== Asterisk PJSIP =="
if command -v docker >/dev/null 2>&1 && [ "$(docker inspect --format '{{.State.Status}}' asterisk 2>/dev/null || echo missing)" = "running" ]; then
    endpoints="$(docker exec asterisk asterisk -rx 'pjsip show endpoints' 2>/dev/null || true)"
    for ep in 1001 gsmbridge; do
        if printf '%s\n' "$endpoints" | grep -Eq "^[[:space:]]*Endpoint:[[:space:]]+${ep}([[:space:]]|$)"; then
            ok "Asterisk PJSIP endpoint present: $ep"
        else
            bad "Asterisk PJSIP endpoint missing: $ep (check asterisk/pjsip.conf and docker logs asterisk)"
        fi
    done

    contacts="$(docker exec asterisk asterisk -rx 'pjsip show contacts' 2>/dev/null || true)"
    if printf '%s\n' "$contacts" | grep -q 'gsmbridge/sip:'; then
        ok "gsm-sip-bridge trunk is registered as a PJSIP contact"
    else
        bad "no gsmbridge PJSIP contact registered with Asterisk"
    fi

    if printf '%s\n' "$contacts" | grep -q '1001/sip:'; then
        ok "at least one softphone contact is registered as extension 1001"
    else
        warn "no softphone contact registered as extension 1001 yet"
    fi
else
    warn "skipping PJSIP checks because the asterisk container is not running"
fi

echo "== Optional SMS API =="
if command -v docker >/dev/null 2>&1 && docker inspect sms-api >/dev/null 2>&1; then
    sms_status="$(docker inspect --format '{{.State.Status}}' sms-api 2>/dev/null || echo unknown)"
    if [ "$sms_status" = "running" ]; then
        ok "optional sms-api container is running on port 8090"
    else
        warn "optional sms-api container exists but is $sms_status"
    fi
else
    echo "[INFO] optional sms-api container is not installed (this is fine if unused)"
fi

echo
echo "Verification complete: ${failures} failure(s), ${warnings} warning(s)."
if [ "$failures" -ne 0 ]; then
    echo "See docs/troubleshooting.md before restarting or changing anything."
    exit 1
fi
echo "Local checks passed. Sign in to the Web UI to confirm the pcsc0 line is Healthy/registered, then place a test call."
exit 0
