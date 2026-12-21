# AI-agent playbook

This playbook lets an AI coding agent (for example OpenCode using DeepSeek,
or another assistant with shell access to the Pi) install, verify, or
diagnose this stack **without touching anything out of scope**. The agent
must also follow [`../AGENTS.md`](../AGENTS.md); if the two conflict, the
stricter safety rule wins.

The human operator stays responsible for approving changes, supplying
secrets privately, and testing calls.

## What the agent needs

- Shell access to the Pi (SSH or local terminal) with `sudo`/Docker rights,
  and the repository cloned/uploaded there.
- Network path from the Pi to the ODU management address (default
  `192.168.225.1`) and to GitHub/GHCR.
- The user's private values made available in files on the Pi (not pasted
  into chat): ODU root password, chosen SIP/Web UI/SMS secrets, IMSI, IMEI,
  MSISDN, MNC, LAN subnet, Pi LAN IP.
- A submit/test call approved by the user (the agent must not call arbitrary
  numbers or publish any number).

If the agent only has access to the Git repository and not the live devices,
it can still review/update docs, templates, scripts, run syntax checks and
sanitization scans, and prepare commands for the human to execute.

## Copy-paste prompt: fresh deployment

> You are helping deploy the `jodu52140-vowifi-sip-bridge` repository on a
> **JODU52140** ODU and a 64-bit Raspberry Pi.
> Repository on the Pi: `<REPO_DIR>`. ODU: `<ODU_LAN_IP>`. Pi LAN IP:
> `<PI_LAN_IP>`. Only touch the JODU52140 target the user identified.
>
> Hard rules:
> - Read `AGENTS.md`, `docs/start-here.md`, `docs/prerequisites.md`,
>   `docs/architecture.md`, `docs/pi-guide.md`, `docs/odu-guide.md`, and
>   `docs/troubleshooting.md` first.
> - Never reboot the ODU, write to flash/MTD, or change modem/IMS/APN
>   settings. The only ODU writes allowed are from
>   `scripts/odu/install_dropbear_52140.py` (Dropbear binary plus a backed-up
>   init block).
> - Never print or commit passwords, IMSI, IMEI, MSISDN, phone numbers, LAN
>   IPs, raw logs, or `.env`/`config.toml`/`askpass.sh`/`pjsip.conf`
>   contents. User-specific values are already prepared on the Pi in
>   `/opt/gsm-sip-bridge`.
> - Do not bypass hash checks or replace pinned binaries.
>
> Work in phases and stop if any gate fails:
> 1. Read-only preflight: run `sudo scripts/pi/preflight.sh`; report only
>    pass/fail/warn summary lines.
> 2. ODU: run `install_dropbear_52140.py --status` first. Only if it reports
>    incomplete, run the installer without `--status` (use the password
>    provided in the local helper/file; mask it). Re-run `--status` and
>    require `RESULT: OK`, SSH 22 and telnet 23 up, and IMS config unchanged.
> 3. Confirm `/opt/gsm-sip-bridge` has `.env` (mode 600), `askpass.sh` (mode
>    700), `config.toml` (mode 600) with
>    `originating_headers = ["icsi", "preferred-identity", "supported", "allow"]`,
>    `pcsc_reader = true`, `tunnel_engine = "strongswan"`,
>    `register_request_uri = "home-domain"`, `respond_on_client = true`,
>    `sms_delivery_report = true`, and valid user placeholders; and
>    `asterisk/pjsip.conf` (mode 644) with matching trunk/phone passwords.
>    Do not display values; verify structurally.
> 4. Install/enable `gsm-at-proxy.service`, load and persist xfrm modules.
> 5. Run `start_asterisk.sh`; confirm endpoints `1001` and `gsmbridge`.
> 6. Run `scripts/pi/fetch_patched_binary.sh`; require SHA-256
>    `9a84f1dc19e20c8e7a5785fa3dee596b54b78976a9de474ea04711dc297e7b45`.
> 7. Run `start_container.sh`; wait for `(healthy)`; run
>    `scripts/pi/verify_stack.sh` and require 0 failures. Confirm Web UI
>    `/login` returns 200 and report that the human should check
>    `http://<PI_LAN_IP>:8080` for pcsc0 Healthy/registered.
> 8. Tell the user how to register softphone extension 1001 and ask them to
>    perform an approved outbound test call. After the call, inspect bridge
>    logs with all numbers/identifiers redacted and check for: reliable 183
>    with `Require: timer,100rel`, PRACK, setup UPDATE answered 200 OK with
>    SDP and Session-Expires, final 200 OK + ACK, two-way media, clean BYE.
> Give me a final report with phases completed, failures/warnings, and
> anything unverified (inbound calls, SMS handset delivery, reboot
> persistence).

## Copy-paste prompt: outbound calls fail at answer time

> On this JODU52140 deployment, outbound calls ring then drop at answer time
> with SIP `487 Request Terminated` / `14018`. Diagnose read-only where
> possible, without rebooting the ODU or changing modem/IMS/APN settings.
> Check, in order:
> 1. `originating_headers` must be exactly
>    `["icsi", "preferred-identity", "supported", "allow"]` (confirm against
>    `originating_headers` in `/opt/gsm-sip-bridge/config.toml` and the
>    running container's read-only mount).
> 2. `/opt/gsm-sip-bridge/patched/gsm-sip-bridge` exists and hashes to
>    `9a84f1dc19e20c8e7a5785fa3dee596b54b78976a9de474ea04711dc297e7b45`.
> 3. `docker inspect` confirms that file is mounted at
>    `/usr/local/bin/gsm-sip-bridge` in the `gsm-sip-bridge` container.
> 4. `scripts/pi/verify_stack.sh` passes, Web UI line pcsc0 is Healthy, and
>    `scripts/pi/fetch_patched_binary.sh` has been run.
> 5. Bridge logs show Jio's setup-time UPDATE being answered 200 OK with
>    SDP, not 405.
> If the binary/hash or mounts are wrong, tell me exactly which of steps 1–5
> failed and propose the minimal fix from `docs/troubleshooting.md`. Do not
> fabricate fixes like disabling 100rel/PRACK or editing the ODU modem
> config. Mask all phone numbers and identifiers in your report.

## Phase gates and evidence

| Phase | Pass criteria | Evidence to report (masked) |
|---|---|---|
| Preflight | No `[FAIL]` lines | Counts of ok/warn/fail; `uname -m` = `aarch64`; Docker reachable |
| ODU Dropbear | Script exits 0, `RESULT: OK`; IMS config unchanged | Hash prefix `6e76f91a…`; ports 22/23 yes; `+QCFG: "ims",2,0` |
| Config structure | All required keys/flags present; modes correct | Key names/flags only, never values of secrets/identifiers |
| AT proxy | `gsm-at-proxy` active; `ttyODU` is a char device; log has `proxy ready` | Status only; no ODU IPs or password |
| Asterisk | Container running; endpoints `1001`, `gsmbridge` present | Endpoint names/status, no contact IPs |
| Patched binary | Bundle and binary hashes match pins | Two SHA-256 values |
| Bridge start | Container `healthy`; Web UI `/login` HTTP 200 | Container health status; no URLs with private IPs in public output |
| Stack verify | `verify_stack.sh` exits 0 | 0 failures; warning summaries only |
| Web UI line | `pcsc0` Healthy; registration/tunnel/IPsec/Gm/uplink up; PBX registered | Masked screenshot or status words |
| Outbound call | Reliable 183 + PRACK; setup UPDATE -> 200 OK + SDP; 200 OK INVITE + ACK; two-way audio; BYE | Sequence of SIP status/codec facts; numbers/Call-IDs removed |
| Optional SMS API | `/health` 200; authenticated send reaches bridge; user confirms handset delivery | Status codes only; no recipient/text/key |

## Stop conditions (report and wait for the human)

- Architecture is not `aarch64`.
- ODU telnet unreachable, root password unknown/changed unexpectedly, or
  `lux_atc 'AT+QCFG="ims"'` differs from what the user expects.
- `dropbearmulti` or patched-binary download fails hash verification, or a
  different file already exists at the target path.
- Port 5060/8080/8090 is owned by an unrelated service, or Docker/images
  cannot be fetched.
- Config has real-looking secrets accidentally committed or staged.
- Any fix would require ODU reboot, flash/MTD writes, modem/IMS/APN changes,
  changing firmware, touching an unrelated device, or exposing services
  publicly.
- A task asks the agent to reveal passwords or unmasked identifiers.

## Handling secrets and evidence in an agent session

1. Have the human fill templates directly on the Pi (or via a secure file
   transfer) before the agent runs install steps — the recommended path is
   for the human to run
   `sudo python3 <REPO_DIR>/scripts/pi/setup_config.py` in their own
   terminal, so the agent never sees secret values and the generated files
   already have the right modes. The agent should never need to see secret
   values to run the workflow.
2. When inspecting configs, print only structural facts: for example, use
   `grep -n '^originating_headers'`, check file modes with `stat`, and check
   presence of placeholder markers without printing passwords. Never `cat`
   `.env`, `askpass.sh`, `config.toml`, or `asterisk/pjsip.conf` into the
   conversation.
3. When inspecting call logs, filter through a redactor: replace digit runs
   of 10+ chars, `sip:+...@...` URIs, IPv4 addresses, and Authorization
   headers with `REDACTED` before showing the agent or user.
4. Do not save screenshots or logs into the repository. Only the already
   masked `docs/images/sip-webui-overview.jpg` belongs in git.
5. Before committing anything: `git status --short --ignored`,
   `git diff --cached --check`, review changed files for placeholders only,
   and confirm ignored runtime files are not staged.

## Optional prompt: sanitization review before publishing

> Review this repository as if it were about to be made public. Search all
> tracked files (including docs, templates, screenshots metadata/filenames,
> and commit messages) for real phone numbers, IMSI/IMEI/MSISDN values,
> 10.x/192.168.x addresses other than documented defaults/placeholders,
> real usernames or local Windows/macOS paths, passwords/keys/tokens,
> live hostnames, raw logs, and device-identifying data. Check `.gitignore`
> and `git ls-files` to confirm generated files are untracked. Report any
> finding with file and line, or state explicitly that none was found.
> Do not print full secret values if found; quote only the minimal context.
