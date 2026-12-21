# JODU52140 VoWiFi → SIP Bridge (Jio AirFiber 52140)

[![Educational use only — not affiliated with Jio or any vendor](https://img.shields.io/badge/EDUCATIONAL%20USE%20ONLY-not%20affiliated%20with%20Jio-red?style=for-the-badge)](docs/start-here.md#educational-purpose-disclaimer)

> [!CAUTION]
> 🔴 **EDUCATIONAL AND SELF-HOSTED EXPERIMENTATION ONLY — NOT AFFILIATED WITH JIO OR ANY VENDOR.**
> This project is shared **for educational and self-hosted experimentation
> only**. It is not affiliated with, endorsed by, or supported by Reliance
> Jio, Jio AirFiber, Quectel, Raspberry Pi, Asterisk/Sangoma, or any other
> vendor. You use it at your own risk. VoIP setups like this are **not a
> replacement for a normal phone service** and may not support emergency
> calls. You are responsible for complying with your carrier's terms, your
> SIM/plan rules, and local telecom/radio regulations. Only use it on devices
> and SIMs you own or are authorised to manage. See the full disclaimer in
> [`docs/start-here.md`](docs/start-here.md#educational-purpose-disclaimer).

Turn a **Jio AirFiber JODU52140** and a **Raspberry Pi** into a small phone
system: a SIP phone app on your PC or mobile can make and receive normal calls
through the Jio SIM that stays in your ODU. An optional small API can send SMS.

> **New to Linux, Docker, or SIP? Start with
> [`docs/start-here.md`](docs/start-here.md).** It explains the project in
> plain English and shows the exact order to follow. Everything else on this
> page is a summary for people who already know their way around.

![gsm-sip-bridge Web UI on the reference JODU52140 deployment; phone number masked](docs/images/sip-webui-overview.jpg)

*Reference Web UI after the outbound fix (phone number and reveal button
masked before capture).*

## Start here

Choose the path that fits you:

| You are… | Go to |
|---|---|
| **New to this** and want step-by-step instructions | [`docs/start-here.md`](docs/start-here.md) → [`docs/pi-guide.md`](docs/pi-guide.md) → [`docs/odu-guide.md`](docs/odu-guide.md) |
| Comfortable with Linux and want the command checklist | [`docs/manual-install.md`](docs/manual-install.md) |
| Setting up or supervising an **AI agent** | [`AGENTS.md`](AGENTS.md) and [`docs/ai-agent-playbook.md`](docs/ai-agent-playbook.md) |
| Looking up a word or command | [`docs/glossary.md`](docs/glossary.md) and [`docs/terminal-basics.md`](docs/terminal-basics.md) |

The beginner path is split by device so you never have to guess where to type
a command:

1. **Pi, Chapter 1** — install the 64-bit OS, Docker, and this project, then
   run the read-only preflight check.
2. **ODU guide** — add a small SSH helper on the ODU (no reboot, no flashing).
3. **Pi, Chapter 2** — create the private config files, start the services,
   and open the Web UI.
4. **Softphone and test call** — register a SIP app and make an approved test
   call.

## What this project does

- Keeps the **factory ODU and its Jio SIM** in place and leaves your normal
  Jio internet/TV service alone.
- Runs [`gsm-sip-bridge`](https://github.com/selvakn/gsm-sip-bridge) +
  [Asterisk 22](https://www.asterisk.org/) on a 64-bit Raspberry Pi.
- Lets any SIP softphone register to Asterisk (extension `1001`) and place
  outbound calls over Jio's VoWiFi/IMS core.
- Optionally exposes a small authenticated HTTP API for sending SMS.

It does **not** open the ODU, flash firmware, change APN/IMS/modem settings,
reboot the ODU, or forward ports on your router.

## Status — what is verified

- **Outbound VoWiFi calls: verified working** on the reference JODU52140 with
  the pinned patched `gsm-sip-bridge` binary and
  `originating_headers = ["icsi", "preferred-identity", "supported", "allow"]`.
  A test call completed with reliable `183`/PRACK, setup `UPDATE` answered
  `200 OK` + SDP, final `200 OK`/ACK, two-way audio, and a clean `BYE`.
- **Inbound routing and SMS handset delivery:** configured in the templates but
  not independently verified in the reference record — test them on your own
  line. See [`docs/verification.md`](docs/verification.md).
- **No ODU reboot, flashing, MTD writes, or modem/IMS/APN changes** were
  performed. The only ODU additions are Dropbear SSH in `/persist` and a
  marked start block in `/etc/init.post_boot.sh`.

## How it works

```mermaid
flowchart LR
    Phone["Softphone (SIP 1001)"] -->|"UDP 5060"| PBX["Asterisk 22<br/>Docker host network"]
    PBX -->|"PJSIP trunk gsmbridge<br/>127.0.0.1:5060"| Bridge["gsm-sip-bridge 8.29.0<br/>patched, Docker host network"]
    Bridge -->|"ePDG IPsec + IMS SIP"| Jio["Jio ePDG / IMS core"]
    Bridge -->|"PC/SC 127.0.0.1:15963"| USIM["vowifi-usim-bridge + pcscd<br/>inside bridge container"]
    USIM -->|"/dev/ttyODU"| Proxy["at_proxy.py<br/>PTY ttyODU"]
    Proxy -->|"SSH + flock lux_atc<br/>ODU TCP 22"| ODU["JODU52140 ODU"]
    ODU --- SIM[("Jio USIM")]
    Browser["Web UI / optional SMS API"] -->|"8080 / 8090"| Bridge
```

- **`gsm-sip-bridge` 8.29.0** builds the strongSwan ePDG tunnel, registers IMS
  with Jio, bridges SIP/RTP and SMS, and serves the Web UI. It is pinned to
  `ghcr.io/selvakn/gsm-sip-bridge@sha256:7f688598...`.
- **Patched binary overlay:** the upstream 8.29.0 binary declines Jio's
  setup-time SDP `UPDATE` with `405`, causing `487 Request Terminated`
  (`14018`) at answer time. The pinned Lucifer1590 release
  (`v8.29.0-jio-update-fix.1`) supplies a patched binary
  (SHA-256 `9a84f1dc...`), verified by `fetch_patched_binary.sh` and mounted
  into the container by `start_container.sh`. The patch is archived in
  [`patches/`](patches/gsm-sip-bridge-8.29.0-jio-setup-update.patch).
- **`at_proxy.py`:** the 52140 exposes AT commands through `/sbin/lux_atc`, not
  a USB/serial AT port on the Pi. The host proxy runs one
  `flock -x /var/lock/lux_atc.lock` + `timeout` + `lux_atc` command per AT
  request over SSH to the ODU and exposes a PTY (`ttyODU`).
- **`vowifi-usim-bridge` + `pcscd`/`vpcd`:** presents the ODU-hosted SIM as a
  PC/SC reader (`Jio ODU SIM`, line `pcsc0`), using `pcsc_reader = true` in
  `config.toml`.
- **Asterisk 22:** PJSIP endpoint `1001` for a softphone, trunk `gsmbridge` to
  the bridge, dialplan normalization for Indian numbers, inbound routing to
  `1001`.
- **Dropbear on the ODU:** installed on TCP 22 via the pinned JioAF
  `dropbearmulti` binary (SHA-256 `6e76f91a...`), with stock telnet on 23
  preserved. No reboot needed or performed.
- **Optional SMS HTTP API:** small authenticated service that forwards
  `POST /sms` to the bridge Web UI API; not required for calling.

More detail: [`docs/architecture.md`](docs/architecture.md).

## What you need (summary)

- **JODU52140 only** with an active Jio SIM, attached to 5G with its normal data
  APN; ODU stock telnet (port 23) reachable from the Pi and the ODU `root`
  password.
- **64-bit Raspberry Pi** (aarch64; Pi 4 verified, Pi 5 should work), Raspberry
  Pi OS / Debian 13, Docker, Python 3, OpenSSH client, `curl`, `tar`,
  `sha256sum`, `git`; internet access to GitHub/GHCR from the Pi, plus
  internet/DNS on the ODU for its one-time Dropbear download.
- Kernel modules `xfrm_user` and `xfrm_interface`; `/dev/net/tun`.
- Your own values: IMSI, IMEI, MSISDN, 3-digit MNC, LAN subnet, Pi LAN IP, and
  new SIP/Web UI passwords. The guided setup generates the passwords and the
  guides show how to read the SIM values. Details:
  [`docs/prerequisites.md`](docs/prerequisites.md).

## Repository layout

```text
.
├── AGENTS.md                         # rules and workflow for AI agents
├── SECURITY.md
├── LICENSE                           # GPL-3.0
├── deploy/                           # runtime bundle copied to /opt/gsm-sip-bridge
│   ├── .env.example                  # secrets/ports template
│   ├── askpass.sh.example            # ODU password helper template
│   ├── config.toml.example           # gsm-sip-bridge config (working header set)
│   ├── at_proxy.py                   # locked lux_atc SSH/PTY proxy for 52140
│   ├── gsm-at-proxy.service          # systemd unit
│   ├── container_entry.sh            # usim-bridge loop + supervise
│   ├── start_container.sh            # digest pin + patched binary hash check
│   ├── start_asterisk.sh / start_sms_api.sh
│   ├── vpcd.conf / xfrm.conf
│   ├── patched/README.md             # how the patched binary is fetched
│   ├── asterisk/                     # Dockerfile, extensions.conf, logger.conf, pjsip template
│   └── sms-api/                      # optional SMS API + Dockerfile
├── docs/
│   ├── start-here.md                 # beginner overview and roadmap
│   ├── terminal-basics.md            # five-minute terminal survival guide
│   ├── glossary.md                   # plain-language terms
│   ├── pi-guide.md                   # Raspberry Pi, two chapters
│   ├── odu-guide.md                  # JODU52140 ODU steps
│   ├── manual-install.md             # quick command checklist
│   ├── architecture.md
│   ├── prerequisites.md
│   ├── configuration.md
│   ├── troubleshooting.md
│   ├── verification.md
│   ├── security-and-privacy.md
│   ├── ai-agent-playbook.md
│   ├── credits.md
│   └── images/sip-webui-overview.jpg # redacted screenshot
├── patches/gsm-sip-bridge-8.29.0-jio-setup-update.patch
├── scripts/odu/install_dropbear_52140.py
├── scripts/pi/{preflight,fetch_patched_binary,verify_stack}.sh
├── scripts/pi/setup_config.py        # guided config-file generator
└── third_party/                      # preserved upstream license texts
```

## AI agents

- [`AGENTS.md`](AGENTS.md): mandatory rules, stop conditions, reference
  settings that must not be simplified, and pre-commit checks.
- [`docs/ai-agent-playbook.md`](docs/ai-agent-playbook.md): copy-paste prompts,
  phase gates/evidence table, and secret-handling instructions.

AI assistance for this repository came from **OpenCode** with the
**DeepSeek V4.1 Flash** model; see [`docs/credits.md`](docs/credits.md).

## Important caveats

- **Do not** reboot or flash the 52140, write to MTD, or modify
  modem/IMS/APN settings. The ODU installer only writes Dropbear files and a
  backed-up init block.
- **Pi reboot:** auto-restart may reuse the old PTY bind; check
  `verify_stack.sh` and re-run `start_container.sh` if needed. ODU reboot
  persistence was not exercised.
- **Exposure:** Web UI (`8080`), optional SMS API (`8090`), Asterisk
  (`5060`/RTP), and ODU telnet/SSH are LAN-only. Use a VPN for remote access;
  never port-forward them. See
  [`docs/security-and-privacy.md`](docs/security-and-privacy.md).
- **SMS:** `sms_delivery_report = true` is required by Jio for SMS-over-IMS;
  confirm real handset delivery yourself.

## Credits and license

Thanks to **Selvakn** (`gsm-sip-bridge`), **Lucifer1590**
(`JODU51642_SIP`), **Frozenxc** (`JioAF`), **slythel2**
(`freepbx-arm64-install`), **Dropbear SSH**, and the Asterisk/Debian/Docker/
strongSwan/pcsc-lite communities. Full attribution, AI-assistance disclosure,
and license texts are in [`docs/credits.md`](docs/credits.md) and
[`third_party/`](third_party/README.md).

Original work here is released under **GPL-3.0** (`LICENSE`); files adapted
from `Lucifer1590/JODU51642_SIP` remain available under **MIT** as noted in
`third_party/`. No third-party project endorses this repository. This is an
educational/self-hosted project; check your carrier's terms and your local
regulations before using it.
