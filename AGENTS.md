# AGENTS.md — instructions for AI agents

This repository is a sanitized deployment recipe for a **Jio AirFiber
JODU52140** ODU (`Quectel RG520F-JO` / SDX65) bridged to a **Raspberry Pi**
running `gsm-sip-bridge` and Asterisk. It is usable by humans following
[`docs/start-here.md`](docs/start-here.md) (beginner path) or
[`docs/manual-install.md`](docs/manual-install.md) (command checklist), and by
AI coding agents following this file and `docs/ai-agent-playbook.md`.

## Non-negotiable safety rules

1. **Only touch the JODU52140 device the user has explicitly identified as
   the target.** Do not touch any other ODU model or any unrelated device.
   This repository is for the **52140** only.
2. **On any ODU:** no reboot, no flash/MTD writes, no modem/IMS/APN changes,
   no erasing `/persist` or `/etc`. Do not change `AT+QCFG="ims"` (the
   reference unit stays at `+QCFG: "ims",2,0`). The only permitted ODU writes
   are the documented installer operations: verifying/installing
   `/persist/dropbearmulti` and appending the marked dropbear start block to
   `/etc/init.post_boot.sh` after backing it up.
3. **On a working live deployment, prefer read-only checks.** Use
   `scripts/odu/install_dropbear_52140.py --status`,
   `scripts/pi/preflight.sh`, `scripts/pi/verify_stack.sh`, Web UI, `docker
   logs/inspect`, and Asterisk CLI. Do **not** restart/recreate containers,
   edit `/opt/gsm-sip-bridge/{.env,config.toml,askpass.sh,asterisk/pjsip.conf}`,
   rotate secrets, stop services, or alter firewall/network settings unless
   the user explicitly asks for that change.
4. **Never print or expose secrets or personal data** in chat, commands that
   get logged, docs, screenshots, issues, or commits. That includes ODU root
   passwords, SIP/Web UI/SMS keys, IMSI, IMEI, MSISDN/phone numbers, real
   names/usernames, host IPs/domains, SSH host keys, `.env`, `askpass.sh`,
   live `config.toml`, `asterisk/pjsip.conf`, Asterisk contact lists, raw
   SIP traces, and raw call/SMS records.
5. **Never commit generated/live files.** Only `*.example` templates belong
   in git. `.gitignore` excludes `.env`, `askpass.sh`, `config.toml`,
   `asterisk/pjsip.conf`, `patched/gsm-sip-bridge`, `ttyODU`, `data/`, and
   `logs/`. `git add -f` on any of these is forbidden.
6. **Never bypass integrity checks.** Do not overwrite a binary whose
   SHA-256 differs from the pinned value, and do not set
   `SKIP_PATCHED_HASH_CHECK=1` in committed scripts. If a download or hash
   fails, stop and report.
7. **Do not expose services to the internet.** The Web UI (`8080`), optional
   SMS API (`8090`), Asterisk SIP (`5060`), and the ODU's telnet/SSH ports
   are LAN-only. No port forwarding, no public bind, no disabling auth.
8. **Stop and ask** when: architecture is not `aarch64`; ODU telnet/SSH is
   unreachable or uses an unknown root password; a port (5060/8080/8090) is
   already owned by another service; a hash mismatches; the ODU's IMS config
   differs from what the user expects; or any step would require a reboot,
   firmware/flash change, or touching an unrelated device.

## What must not be "simplified" in the reference config

- `originating_headers = ["icsi", "preferred-identity", "supported", "allow"]`
  in `config.toml`. Dropping `supported` and/or `allow` reintroduces
  answer-time `487 Request Terminated` (SIP `14018`) failures on Jio.
- The **patched** `gsm-sip-bridge` binary (SHA-256
  `9a84f1dc19e20c8e7a5785fa3dee596b54b78976a9de474ea04711dc297e7b45`) mounted
  over `/usr/local/bin/gsm-sip-bridge`. The patch lets the bridge answer
  Jio's setup-time SDP `UPDATE` with `200 OK` + SDP. Both the patch and the
  four-header set are required for the verified outbound fix.
- `pcsc_reader = true` with `tunnel_engine = "strongswan"`,
  `register_request_uri = "home-domain"`, `respond_on_client = true`,
  `sms_delivery_report = true`, `mcc = "405"`, and the user's own MNC in the
  `[[vowifi.line]]` block.
- `deploy/at_proxy.py` must keep running one `flock`-serialized
  `/sbin/lux_atc` command per AT request over SSH; do not switch the 52140
  to raw serial access or `/dev/smd11`.
- `deploy/container_entry.sh` must not echo `WEBUI_PASSWORD` or other
  secrets to container logs.

## Deployment workflow for a new 52140

Read `docs/start-here.md`, `docs/prerequisites.md`, `docs/architecture.md`,
`docs/pi-guide.md`, `docs/odu-guide.md`, and `docs/troubleshooting.md` before
acting. The device guides are the human-facing source of truth; keep them in
sync with the scripts.

1. **Preflight (read-only):** confirm `aarch64` host, Docker, Python 3,
   `curl`, `tar`, `sha256sum`, `ssh`, `/dev/net/tun`, `xfrm_user` +
   `xfrm_interface`, and LAN reachability to the target ODU. Run
   `sudo scripts/pi/preflight.sh` (expect ODU warnings before install).
2. **ODU dropbear (targeted write):**
   `python3 scripts/odu/install_dropbear_52140.py --host <ODU_LAN_IP> --status`
   first; if incomplete, run it without `--status`. Verify it ends with
   `RESULT: OK`, ports 22 and 23 listen, and IMS config is unchanged.
3. **Stage runtime files:** copy `<REPO_DIR>/deploy/.` into
   `/opt/gsm-sip-bridge/`. Create `.env`, `askpass.sh`, `config.toml`, and
   `asterisk/pjsip.conf` from their `.example` templates using values the
   user supplies privately. The human may run
   `sudo python3 <REPO_DIR>/scripts/pi/setup_config.py` (interactive, hidden
   input, random secrets, correct modes) or edit the files manually. Never
   ask the user to paste secrets into chat. Keep `config.toml.example`'s
   working header list and settings. Set permissions: `.env`/`config.toml`
   `600`, `askpass.sh` `700`, `asterisk/pjsip.conf` `644` (Asterisk drops
   privileges inside its container), scripts executable.
4. **AT proxy service:** install `deploy/gsm-at-proxy.service` to
   `/etc/systemd/system/`, adjust paths only if not using
   `/opt/gsm-sip-bridge`, `daemon-reload`, `enable --now gsm-at-proxy`.
   Verify `/opt/gsm-sip-bridge/ttyODU` resolves to a character device and
   `logs/at_proxy.log` records `proxy ready`.
5. **Kernel modules:** copy `deploy/xfrm.conf` to
   `/etc/modules-load.d/gsm-sip-bridge-xfrm.conf` and `modprobe xfrm_user
   xfrm_interface`.
6. **Asterisk:** run `sudo /opt/gsm-sip-bridge/start_asterisk.sh`; verify
   the `asterisk` container is running and PJSIP endpoints `1001` and
   `gsmbridge` exist.
7. **Patched binary:** run
   `sudo <REPO_DIR>/scripts/pi/fetch_patched_binary.sh`; require printed
   SHA-256 `9a84f1...`.
8. **Bridge:** run `sudo /opt/gsm-sip-bridge/start_container.sh`; wait for
   health `healthy`; run `sudo <REPO_DIR>/scripts/pi/verify_stack.sh`.
9. **Web UI:** open `http://<PI_LAN_IP>:8080`, sign in with
   `WEBUI_PASSWORD`, confirm line `pcsc0` is **Healthy**, **registered**,
   and shows **Tunnel up**, **IPsec up**, **Gm up**, **Uplink up**, plus
   **PBX registered**. Never show the number or share screenshots without
   masking.
10. **Outbound call test (ask the user first):** place a test call from
    extension `1001`. Treat the test as passed only if logs show reliable
    `183` (`Require: timer,100rel`, `RSeq`), PRACK accepted, setup `UPDATE`
    answered `200 OK` with SDP and `Session-Expires` (e.g.
    `1800;refresher=uac`), final `200 OK` to INVITE, ACK, two-way audio, and
    a clean BYE. Never put the called number in logs/reports.
11. **Optional SMS API:** only if the user wants it; set a long random
    `SMS_API_KEY` in `.env`, run `start_sms_api.sh`, test `/health` and a
    user-approved recipient. State clearly that handset delivery must be
    confirmed by the user.
12. **Report:** phases completed, commands run, pass/fail evidence with
    personal data masked, and anything configured-but-unverified (for
    example inbound routing or SMS delivery).

## Repository map

- `deploy/` — runtime bundle templates, scripts, Dockerfiles.
- `scripts/odu/install_dropbear_52140.py` — safe ODU dropbear installer and
  read-only `--status`.
- `scripts/pi/preflight.sh` — read-only host checks.
- `scripts/pi/setup_config.py` — interactive generator for the private config
  files (hidden input, random secrets, backups, correct modes).
- `scripts/pi/fetch_patched_binary.sh` — pinned download + SHA-256
  verification of the patched binary.
- `scripts/pi/verify_stack.sh` — read-only installed-stack health checks.
- `patches/` — archived Jio setup-UPDATE patch (GPL-3.0).
- `docs/` — beginner path (`start-here`, `terminal-basics`, `glossary`,
  `pi-guide`, `odu-guide`), quick checklist (`manual-install`), and reference
  pages (architecture, prerequisites, configuration, troubleshooting,
  verification, security/privacy, AI-agent playbook, credits).
- `third_party/` — preserved third-party license texts.

## Before committing or completing a task

- Run `bash -n` on every modified `.sh` file and
  `python3 -m py_compile scripts/odu/install_dropbear_52140.py`.
- Scan the diff and tracked files for real secrets/PII: phone numbers,
  15-digit IMSI/IMEI values, `10.x`/`192.168.x` addresses, local usernames,
  real tokens/passwords, live hostnames, and screenshots containing unmasked
  data. Tests may use only obvious dummy values (`9000000001`,
  `999999999999999`).
- Run `git status --short --ignored` and `git diff --cached --check`; ensure
  no generated file is staged.
- Keep documentation consistent with the scripts (paths, hashes, commands).
- In chat, mask secrets even when the user supplied them; say "configured"
  rather than repeating values.
