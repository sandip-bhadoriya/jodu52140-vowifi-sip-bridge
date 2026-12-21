#!/bin/bash
# Fetch and verify the pinned patched gsm-sip-bridge arm64 binary.
# Usage: ./scripts/pi/fetch_patched_binary.sh [DEST_DIR]
# Default DEST_DIR: /opt/gsm-sip-bridge/patched (run with sudo).
set -euo pipefail

DEST_DIR="${1:-/opt/gsm-sip-bridge/patched}"
RELEASE_BASE="https://github.com/Lucifer1590/JODU51642_SIP/releases/download/v8.29.0-jio-update-fix.1"
BUNDLE_NAME="jodu51642-voip-bridge-pi-arm64-v8.29.0-jio-update-fix.1-587f18d5.tar.gz"
BUNDLE_SHA256="a9c65df9bce56cfcde497e93d5016e47fea08681abeefb42bded163be4fac3ce"
BINARY_SHA256="9a84f1dc19e20c8e7a5785fa3dee596b54b78976a9de474ea04711dc297e7b45"

if [ -f "$DEST_DIR/gsm-sip-bridge" ]; then
    existing="$(sha256sum "$DEST_DIR/gsm-sip-bridge" | awk '{print $1}')"
    if [ "$existing" = "$BINARY_SHA256" ]; then
        echo "Patched binary already present and verified: $DEST_DIR/gsm-sip-bridge"
        exit 0
    fi
    echo "Existing binary has different sha256 ($existing); replacing after a backup."
fi

command -v curl >/dev/null || { echo "curl is required" >&2; exit 1; }
command -v tar >/dev/null || { echo "tar is required" >&2; exit 1; }
command -v sha256sum >/dev/null || { echo "sha256sum is required" >&2; exit 1; }

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/extract"

echo "Downloading Lucifer1590 pinned release bundle..."
curl -fsSL --retry 3 --max-time 180 -o "$tmp/$BUNDLE_NAME" "$RELEASE_BASE/$BUNDLE_NAME"

actual_bundle="$(sha256sum "$tmp/$BUNDLE_NAME" | awk '{print $1}')"
if [ "$actual_bundle" != "$BUNDLE_SHA256" ]; then
    echo "ERROR: release bundle sha256 mismatch: got $actual_bundle, expected $BUNDLE_SHA256" >&2
    exit 1
fi
echo "Release bundle checksum OK."

tar -xzf "$tmp/$BUNDLE_NAME" -C "$tmp/extract" ./patched/gsm-sip-bridge
actual_bin="$(sha256sum "$tmp/extract/patched/gsm-sip-bridge" | awk '{print $1}')"
if [ "$actual_bin" != "$BINARY_SHA256" ]; then
    echo "ERROR: patched binary sha256 mismatch: got $actual_bin, expected $BINARY_SHA256" >&2
    exit 1
fi

mkdir -p "$DEST_DIR"
if [ -f "$DEST_DIR/gsm-sip-bridge" ]; then
    backup="$DEST_DIR/gsm-sip-bridge.bak-$(date -u +%Y%m%dT%H%M%SZ)"
    cp -a "$DEST_DIR/gsm-sip-bridge" "$backup"
    echo "Previous binary backed up to $backup"
fi
install -m 755 "$tmp/extract/patched/gsm-sip-bridge" "$DEST_DIR/gsm-sip-bridge"
echo "Installed patched binary: $DEST_DIR/gsm-sip-bridge"
echo "SHA-256: $BINARY_SHA256"
