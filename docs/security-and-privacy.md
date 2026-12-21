# Security and privacy notes

> **New to this?** Read [`terminal-basics.md`](terminal-basics.md) and the
> plain-English overview in [`start-here.md`](start-here.md) first. This page
> is the detailed reference.

This repository is safe to publish **only because** live secrets and personal
data were kept out of it. Read this before replacing that safety with an
internet-facing setup.

## What is intentionally absent

- No real phone numbers, MSISDN, IMSI, IMEI, subscriber names, account
  numbers, SIP Call-IDs, SMS contents, or call/SMS records.
- No real passwords, Web UI sessions, API keys, SSH keys, tokens, or TLS
  private keys. `.env`, `askpass.sh`, `config.toml`, `proxy.env`, and
  `asterisk/pjsip.conf` exist only as `*.example` templates with
  `CHANGE_ME_*` / `YOUR_*` placeholders.
- No personal LAN/public IP addresses, ISP details, hostnames, usernames,
  or local Windows drive paths. `192.168.225.1` is the JODU52140 factory LAN
  default, and `127.0.0.1` / generic example ranges are documentation
  values.
- No raw logs, packet captures, SIP traces, carrier identifiers, live
  database (`data/store.db`), or ODU firmware/config backups.
- No third-party executable binaries or firmware. Fetch scripts download
  pinned artifacts from their upstream sources and verify SHA-256 hashes.
- The Web UI screenshot (`docs/images/sip-webui-overview.jpg`) was captured
  with the phone number masked (`•••• ••••`), the reveal button hidden, the
  network MNC masked as `405-XXX`, and no credentials or LAN addresses
  visible.

`.gitignore` excludes the generated secret/runtime files (including
`proxy.env` and the timestamped `.bak-*` backups made by the guided setup
helper; those backups contain old secrets, so treat them privately too).
Before any commit, verify with `git status --short --ignored`; if a secret was
ever committed, treat it as leaked: rotate it and remove it from history as
well as the current tree.

## Trust model and inherent risks

This is a **LAN-only, single-operator, self-hosted** design. Several parts
are powerful by nature:

| Area | Risk | Mitigation |
|---|---|---|
| Pi host / Docker | The bridge container runs `--privileged` with host networking and `/sys`, `/var/run/netns` mounts. Access to Docker or root on the Pi is effectively root control of the bridge and network namespace operations. | Keep the Pi on a trusted LAN; do not give untrusted users shell/Docker access; keep OS patched; restrict SSH to keys from known hosts. |
| Web UI (TCP 8080) | Plain HTTP, binds `0.0.0.0`, single password from `.env`; anyone with the password on the LAN can manage lines/SMS. | Never port-forward 8080. Use a host firewall to allow only trusted LAN clients. For remote access use a VPN or a TLS reverse proxy with strong auth. Use a long unique `WEBUI_PASSWORD`. |
| Optional SMS API (TCP 8090) | Plain HTTP bearer token, no TLS, default bind `0.0.0.0`, can send SMS to any recipient (unless `SMS_API_DEFAULT_TO` restricts) at your line's cost. | Leave it stopped if unused. Use a 32+ char random key, firewall port 8090, optionally set `SMS_API_HOST=127.0.0.1` or restrict `SMS_API_DEFAULT_TO`. Never expose publicly. |
| ODU telnet (23) and Dropbear SSH (22) | Plaintext password login on the LAN; stock root password may be widely known. `at_proxy.py` uses `StrictHostKeyChecking=no` + `UserKnownHostsFile=/dev/null`, so it does not verify the ODU host key. | Do not expose ODU ports beyond the LAN. If you change the ODU root password, update `askpass.sh` immediately (or use key-based SSH and adjust `at_proxy.py`). Treat `askpass.sh` as a password-equivalent file. |
| `askpass.sh` and `.env` | Secrets are stored in plain text on the Pi (`askpass.sh` root `700`, `.env` `600`). | Restrict Pi access, use disk encryption where practical, never back up these files to cloud/untrusted storage unencrypted, never commit them. |
| `asterisk/pjsip.conf` | Must be readable by the Asterisk container user (mode `644` on this host setup), so any local Pi user can read SIP secrets. | Keep the Pi single-operator/trusted; firewall SIP to LAN; rotate passwords if host access changes. On multi-user hosts, use a matching UID/GID or container user mapping instead. |
| Logs | `at_proxy.log` records AT commands/responses (SIM identifiers can appear); Docker/Asterisk logs, Web UI, and SIP traces can contain numbers, IPs, and addresses. | Treat logs as private; redact before sharing; remove temporary `RUST_LOG` overrides; rotate/clean logs; don't enable SIP logger long-term. |
| SMS database (`data/store.db`) | Holds SMS content/numbers on the Pi. | Restrict `/opt/gsm-sip-bridge/data` permissions, encrypt backups, delete securely if decommissioned. |
| Carrier/ODU changes | Modem/IMS/APN or flash changes could break the ODU or violate carrier terms. | This repository deliberately makes none; the only ODU writes are Dropbear to `/persist` and an init start block. Keep it that way. |

## Hardening checklist

- [ ] Use unique, randomly generated (32+ char) values for
      `PBX_TRUNK_PASSWORD`, `WEBUI_PASSWORD`, `PHONE_PASSWORD`, and (if used)
      `SMS_API_KEY`. Never reuse the ODU root password for any of them.
- [ ] Keep the Pi and its administrative/SIP/Web UI ports on a trusted LAN
      or VLAN. Forward **no** inbound ports (22, 23, 5060, 8080, 8090) from
      the internet. Remote access should go through a VPN.
- [ ] Enable a host firewall (`ufw`/`nftables`) restricting 22, 23 (from Pi
      is outbound to ODU), 5060/udp, 10000–20000/udp, 8080/tcp, and optional
      8090/tcp to expected LAN peers.
- [ ] If you do not use the SMS API, leave `SMS_API_KEY` unset and do not run
      `start_sms_api.sh`.
- [ ] Change the ODU's stock telnet/root password if your threat model
      requires it, and update `askpass.sh` + `askpass.sh.example` use
      accordingly. Note that changing the ODU password may affect other
      management tooling.
- [ ] Disable password SSH on the Pi itself in favor of keys; restrict
      `sudo`/Docker group membership to the operator account.
- [ ] Keep `.env` `600`, `askpass.sh` `700`, `config.toml` `600`, and review
      `config.toml`/`pjsip.conf` permissions after upgrades.
- [ ] Verify hashes (`scripts/pi/fetch_patched_binary.sh`,
      `verify_stack.sh`, `preflight.sh`); never bypass hash checks.
- [ ] Do not leave `RUST_LOG` verbose tracing enabled; remove it from `.env`
      and recreate the container after debugging.
- [ ] Monitor bridge Web UI/Asterisk call logs for unexpected activity;
      ensure Jio's SIM/line is not being abused for international/premium
      calls through your PBX dialplan.
- [ ] Restrict who can reach the Asterisk SIP ports; use strong extension
      passwords; do not create open inbound routes to the PSTN beyond what
      you need.
- [ ] Back up only the templates/customizations you want, encrypt backups,
      and never put `.env`, `askpass.sh`, live `config.toml`,
      `asterisk/pjsip.conf`, `data/`, or `logs/` in git or public cloud.
- [ ] Treat screenshots as personal data until masked. Before publishing
      any Web UI screenshot, hide the number, Show button, SMS contents,
      Events, Call IDs, host/IP values, and browser tabs/bookmarks.

## If a secret leaks

1. Rotate immediately:
   - SIP trunk password: update `PBX_TRUNK_PASSWORD` in `.env` and
     `[gsmbridge]` in `asterisk/pjsip.conf`, then recreate `gsm-sip-bridge`
     (`start_container.sh`) and `asterisk` (`start_asterisk.sh`).
   - Web UI password: update `WEBUI_PASSWORD` in `.env`, recreate
     `gsm-sip-bridge`; existing Web UI sessions become invalid on restart.
   - Softphone password: update `PHONE_PASSWORD` and `[1001]` in
     `pjsip.conf`, recreate `asterisk`, and update the softphone.
   - SMS API key: update `SMS_API_KEY`, recreate `sms-api`.
   - ODU root password: change it on the ODU and update `askpass.sh`; verify
     `at_proxy` still works.
2. Remove the leaked material from git history (and anywhere public) and if
   it was pushed to GitHub, treat the old credentials as compromised even
   after history rewrites. Contact GitHub support if needed for cached data.
3. For exposed Web UI/SMS services, bind to localhost/firewall immediately
   and check logs for unauthorized access. `data/store.db` and logs may
   contain personal data — review before deleting.
4. SIM identifiers (IMSI/IMEI/MSISDN) cannot be "rotated" like passwords;
   avoid publishing them, and if they are exposed, note that SIM-swap/phishing
   risk depends on your carrier's protections.

## Privacy when asking an AI agent for help

- Do not paste real `.env`, `askpass.sh`, live `config.toml`,
  `asterisk/pjsip.conf`, raw `at_proxy.log`, raw Docker/Asterisk logs, or
  unmasked screenshots into a chat or issue. Replace numbers with
  placeholders (`919XXXXXXXXX`, `999999999999999`), LAN IPs with
  `192.168.1.10`/`192.168.1.0/24`, and tokens with `REDACTED`.
- AI tools and their model providers may log prompts/tool output. Treat
  anything you send as potentially retained; mask first.
- When an agent runs commands, ask it to print only keys, hashes, counts,
  exit codes, and status values rather than full files or logs.
- Review the agent's final diff and `git status` before committing; see
  [`AGENTS.md`](../AGENTS.md).
