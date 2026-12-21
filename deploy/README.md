# Runtime deployment bundle

Everything in this directory is meant to live together in the runtime
directory `/opt/gsm-sip-bridge` on the Raspberry Pi. See
[`../docs/start-here.md`](../docs/start-here.md) for the beginner path,
[`../docs/pi-guide.md`](../docs/pi-guide.md) for the full walkthrough,
[`../docs/manual-install.md`](../docs/manual-install.md) for the quick
command checklist, and [`../docs/configuration.md`](../docs/configuration.md)
for every placeholder.

## Files

| Path | Purpose |
|---|---|
| `at_proxy.py` | Host-side PTY proxy. Runs one locked `/sbin/lux_atc` command per AT request on the JODU52140 over SSH and exposes the PTY as `ttyODU`. |
| `gsm-at-proxy.service` | systemd unit template for `at_proxy.py`. Optional `proxy.env` supplies `ODU_HOST` only (no secrets); never put passwords in it. |
| `.env.example` | Template for `.env` (PBX trunk, Web UI, softphone and optional SMS API settings). Copy to `.env`, mode `600`. |
| `askpass.sh.example` | Template for `askpass.sh`, the SSH_ASKPASS helper holding the ODU root password. Copy to `askpass.sh`, mode `700`. Since the password is stored in plain text, restrict file permissions. |
| `config.toml.example` | `gsm-sip-bridge` configuration template, including the verified Jio 52140 `originating_headers` set. Copy to `config.toml`. |
| `container_entry.sh` | Container entrypoint: keeps a `vowifi-usim-bridge` loop alive against the custom vpcd slot, then runs `gsm-sip-bridge supervise`. Does not print secrets to logs. |
| `start_container.sh` | Validates the runtime directory, checks the pinned patched binary hash, and starts the `gsm-sip-bridge` container. |
| `vpcd.conf` | PC/SC reader configuration for the virtual SIM bridge (`Jio ODU SIM`, slot `pcsc0`). |
| `xfrm.conf` | Kernel modules loaded at boot (`xfrm_user`, `xfrm_interface`). |
| `patched/README.md` | Explains how the pinned patched `gsm-sip-bridge` binary is fetched and verified. The binary itself is not stored in this repository. |
| `asterisk/Dockerfile` | Builds `local/asterisk-pbx:22` from the pinned Asterisk 22 arm64 build. |
| `asterisk/pjsip.conf.example` | Asterisk PJSIP template: extension `1001` (softphone) and trunk `gsmbridge`. Copy to `asterisk/pjsip.conf`. |
| `asterisk/extensions.conf` | Asterisk dialplan: normalizes Indian numbers for Jio outbound calls and routes inbound calls to `1001`. |
| `asterisk/logger.conf` | Minimal Asterisk logger configuration. |
| `start_asterisk.sh` | Builds (if needed) and starts the `asterisk` container. |
| `sms-api/Dockerfile` | Builds the optional SMS HTTP API image. |
| `sms-api/sms_api.py` | Optional authenticated HTTP wrapper around the bridge Web UI SMS endpoint. |
| `start_sms_api.sh` | Starts the optional `sms-api` container. Requires `SMS_API_KEY` in `.env`. |

## Generated files (git-ignored)

`.env`, `askpass.sh`, `config.toml`, `proxy.env`, `asterisk/pjsip.conf`,
`patched/gsm-sip-bridge`, `ttyODU`, `data/`, `logs/`, and `.bak-*` backups
contain live secrets or runtime state and must never be committed.
`.gitignore` excludes them; verify with `git status` before every commit.

The guided helper `scripts/pi/setup_config.py` (run on the Pi) creates the
private files from these templates with random secrets, correct permissions,
and backups.

## Container modes

Both long-running containers use `--network host` and `--restart=unless-stopped`.
`gsm-sip-bridge` additionally runs `--privileged` with `/dev/net/tun`,
`/var/run/netns`, and `/sys` mounts because it creates the ePDG IPsec tunnel,
network namespaces, and XFRM state. Do not expose the Web UI (`8080`) or the
optional SMS API (`8090`) to untrusted networks.
