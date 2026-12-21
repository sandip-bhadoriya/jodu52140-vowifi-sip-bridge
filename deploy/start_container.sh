#!/bin/bash
set -euo pipefail
BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PTY="$(readlink -f "$BASE_DIR/ttyODU" 2>/dev/null || true)"

if [ -z "$PTY" ] || [ ! -c "$PTY" ]; then
    echo "PTY $BASE_DIR/ttyODU missing; is at_proxy.py running?" >&2
    exit 1
fi
if [ ! -f "$BASE_DIR/.env" ]; then
    echo "Missing $BASE_DIR/.env; copy .env.example and fill it in." >&2
    exit 1
fi
if [ ! -f "$BASE_DIR/config.toml" ]; then
    echo "Missing $BASE_DIR/config.toml; copy config.toml.example and fill it in." >&2
    exit 1
fi

mkdir -p /var/run/netns "$BASE_DIR/data"

# Pinned upstream image digest tested with the patched binary in this repo.
# Override GSM_IMAGE if you deliberately need another upstream build.
IMAGE="${GSM_IMAGE:-ghcr.io/selvakn/gsm-sip-bridge@sha256:7f688598c1cbaccc431c15b47181d16cb4c6dc502453bd57b00cdff7136c5c8d}"

# Optional patched arm64 binary (Jio setup UPDATE fix; see docs/troubleshooting.md).
PATCHED_BIN="$BASE_DIR/patched/gsm-sip-bridge"
EXPECTED_PATCHED_SHA256="9a84f1dc19e20c8e7a5785fa3dee596b54b78976a9de474ea04711dc297e7b45"
PATCH_MOUNT=()
if [ -f "$PATCHED_BIN" ]; then
    if [ "${SKIP_PATCHED_HASH_CHECK:-0}" != "1" ] && command -v sha256sum >/dev/null 2>&1; then
        actual="$(sha256sum "$PATCHED_BIN" | awk '{print $1}')"
        if [ "$actual" != "$EXPECTED_PATCHED_SHA256" ]; then
            echo "ERROR: $PATCHED_BIN has sha256 $actual, expected $EXPECTED_PATCHED_SHA256." >&2
            echo "Re-run scripts/pi/fetch_patched_binary.sh or set SKIP_PATCHED_HASH_CHECK=1 intentionally." >&2
            exit 1
        fi
    fi
    PATCH_MOUNT=(-v "$PATCHED_BIN:/usr/local/bin/gsm-sip-bridge:ro")
else
    echo "WARNING: $PATCHED_BIN is missing; starting with the upstream binary." >&2
    echo "Outbound Jio 52140 calls may fail with 487/14018 at answer time." >&2
fi

# Stop and remove an existing container gracefully so the IMS tunnel
# de-registers before the replacement starts.
if docker ps -a --format '{{.Names}}' | grep -qx gsm-sip-bridge; then
    docker stop -t 30 gsm-sip-bridge >/dev/null 2>&1 || true
    docker rm gsm-sip-bridge >/dev/null 2>&1 || true
fi

# A forced stop or crash can leave the IMS namespace mount behind. Remove it
# only after the container has stopped, so the next start creates a fresh one.
if [ -e /var/run/netns/ims0 ]; then
    ip netns del ims0 >/dev/null 2>&1 || rm -f /var/run/netns/ims0 || true
fi

docker run -d --name gsm-sip-bridge \
    --privileged --network host --init --restart=unless-stopped \
    --env-file "$BASE_DIR/.env" \
    --device /dev/net/tun \
    -v "$BASE_DIR/config.toml:/etc/gsm-sip-bridge/config.toml:ro" \
    -v "$BASE_DIR/vpcd.conf:/etc/reader.conf.d/vpcd:ro" \
    -v "$BASE_DIR/data:/data:rw" \
    -v "$BASE_DIR/container_entry.sh:/container_entry.sh:ro" \
    -v /var/run/netns:/var/run/netns:rshared \
    -v /sys:/sys:ro \
    -v "$PTY:/dev/ttyODU:rw" \
    "${PATCH_MOUNT[@]}" \
    --entrypoint /container_entry.sh \
    "$IMAGE"
