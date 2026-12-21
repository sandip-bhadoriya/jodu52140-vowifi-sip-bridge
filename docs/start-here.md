# Start here — beginner's guide

[![Educational use only — not affiliated with Jio or any vendor](https://img.shields.io/badge/EDUCATIONAL%20USE%20ONLY-not%20affiliated%20with%20Jio-red?style=for-the-badge)](#educational-purpose-disclaimer)

> **New to Linux, Docker, or SIP?** This page is for you. Read it once from
> top to bottom, then follow the two device guides in the order shown below.
> You do **not** need to understand every technical detail to get a working
> setup — but you do need to follow the commands exactly and in order.

## What this project does, in plain English

Your **Jio AirFiber JODU52140** is a router with a Jio SIM card inside it.
This project lets a small computer (a **Raspberry Pi**) use that SIM to make
and receive normal phone calls through a **SIP phone app** on your PC or
mobile. It can optionally send SMS too.

You end up with:

- a SIP phone app (for example on your laptop) that can call mobile numbers
  through your Jio line;
- incoming mobile calls ringing that app;
- the Jio SIM staying in the ODU, with your normal Jio internet/TV untouched;
- an optional small web page and API for SMS.

You do **not** need to open the ODU, solder anything, flash firmware, change
your APN/IMS settings, reboot the ODU, or forward ports on your router.

## Educational-purpose disclaimer

> [!CAUTION]
> 🔴 **PLEASE READ THIS BEFORE USING THE PROJECT.**
>
> This project is shared **for educational and self-hosted experimentation
> purposes only**. It is not affiliated with, endorsed by, or supported by
> Reliance Jio, Jio AirFiber, Quectel, Raspberry Pi, Asterisk/Sangoma, or any
> other vendor. You use it entirely at your own risk.
>
> - VoIP/VoWiFi setups like this are **not a replacement for a normal phone
>   service** and may not support emergency calls. Keep a working primary
>   phone.
> - You are responsible for complying with your carrier's terms of service,
>   your SIM/plan rules, and local telecom and radio regulations.
> - The authors and contributors provide no warranty and accept no liability
>   for service disruption, charges, warranty loss, account action, or any
>   other damage resulting from use of this project.
> - Only use it on devices and SIMs you own or are authorised to manage.

## Is this project for you?

This is a **do-it-yourself project**, not a commercial product. It is a good
fit if:

- you own or manage a **JODU52140** and can reach its management page/LAN;
- you have a **Raspberry Pi 4 or 5 with a 64-bit OS** (2 GB RAM minimum,
  4 GB recommended);
- you can copy and paste commands into a terminal and follow exact steps;
- you have about **1–2 hours** for the first install (downloads can be slow);
- you are willing to test calls on a number you control.

It is **not** a good fit if you need a plug-and-play box, cannot access the
ODU's LAN, or are not allowed to change the ODU's software.

> This repository targets the **JODU52140** only. Do not run it on a different
> ODU model unless you have checked that model's AT interface and recovery
> path yourself.

## What you need

| Item | Details |
|---|---|
| ODU | JODU52140, powered on, active Jio SIM, normal internet working |
| Raspberry Pi | Pi 4 or Pi 5, **64-bit** OS, 2 GB+ RAM, 16 GB+ microSD (32 GB recommended), official power supply |
| PC/laptop | To write the microSD card and (optionally) to run the SIP phone app |
| Network | Pi and ODU on the same local network; your phone/PC can reach the Pi on that LAN |
| SIP phone app | Any SIP client, for example Linphone, Zoiper, or MicroSIP |
| Time | 30–45 min Pi preparation, ~10 min ODU, 30–45 min configuration |
| Your details | Pi username/password, ODU root password, Jio mobile number, IMSI, IMEI, MNC (the guides show how to find the last three) |

You do **not** need: a monitor for the Pi (optional), a second SIM, a public
IP address, port forwarding, or any change to your Jio plan.

## How the pieces fit together

```text
  SIP phone app  ──►  Raspberry Pi  ──►  Jio network  ──►  mobile network
  (your PC/phone)     (Asterisk +          (VoWiFi)
                       gsm-sip-bridge)
                            │
                            └── SSH ──►  JODU52140 ODU  ──►  Jio SIM
```

- **JODU52140 ODU** — your Jio router. It holds the SIM and connects to Jio.
- **Raspberry Pi** — a small always-on computer that runs the phone system
  (Asterisk) and the VoWiFi/SIP bridge. It talks to the ODU's SIM over SSH.
- **SIP phone app** — the "handset" on your PC or mobile. It registers to the
  Pi on your local network.

## What changes on each device

| Device | What we add | What we do **not** change |
|---|---|---|
| ODU | A small SSH server (`dropbearmulti`) in `/persist`, and a marked start block in `/etc/init.post_boot.sh` (with a one-time backup). | No reboot, no flash/MTD writes, no firmware change, no APN/IMS/modem settings. Stock telnet stays available. |
| Raspberry Pi | Docker, Asterisk, `gsm-sip-bridge`, a systemd helper, and private config files under `/opt/gsm-sip-bridge`. | No change to your home router or Jio account. |
| Phone/PC | A SIP app and one SIP account (`1001`). | Nothing else. |

## Follow the guides in this order

1. **Prepare the Pi** → [`pi-guide.md`](pi-guide.md#chapter-1-get-the-pi-ready)
   Install the 64-bit OS, required software, download this project, and run
   the preflight check.
2. **Prepare the ODU** → [`odu-guide.md`](odu-guide.md)
   Add the SSH helper (no reboot, no flashing). You type these commands on
   the Pi; the helper logs into the ODU for you.
3. **Configure and start on the Pi** →
   [`pi-guide.md`](pi-guide.md#chapter-2-configure-and-start-the-bridge)
   Create the private config files (guided helper or manual), start the
   services, and open the Web UI.
4. **Register a softphone and test a call** →
   [`pi-guide.md`](pi-guide.md#step-211-register-your-softphone)
   and [`pi-guide.md`](pi-guide.md#step-212-make-your-first-test-call).
5. **Optional SMS API** → [`pi-guide.md`](pi-guide.md#step-213-optional-sms-http-api).

> **Do not skip ahead.** Step 3 needs the ODU SSH helper from step 2, and
> step 2 needs the Pi prepared in step 1.

## Before you type anything

- Read [`terminal-basics.md`](terminal-basics.md) (about 5 minutes). It
  explains how to open a terminal, paste commands, type passwords, and use
  the `nano` editor.
- In this documentation, a grey block like the one below is a command to
  copy and paste into the **Pi's terminal**, then press Enter:

  ```bash
  echo "hello from the Pi"
  ```

- Do **not** type the leading `$` or `#` shown in some examples; they are
  prompts, not part of the command.
- Example addresses are not your addresses:
  - `192.168.225.1` is the ODU's factory LAN address. If you changed it, use
    your ODU's real address.
  - `192.168.1.50` is an example Pi address. Replace it with the address
    printed by `hostname -I` on your Pi.
- When a password prompt appears, **nothing is shown while you type**. That
  is normal. Press Enter when done.
- Write down the Pi username/password and the ODU root password before you
  start. You will need them more than once.

## Keeping secrets and personal data safe

- Never post passwords, the ODU root password, your phone number, IMSI,
  IMEI, SMS contents, or raw logs in chat, AI tools, issues, screenshots, or
  videos.
- The setup helper generates strong random passwords and stores them in
  root-only files on the Pi. Save the Web UI and softphone passwords in a
  password manager.
- Keep the Web UI (`8080`), optional SMS API (`8090`), Asterisk (`5060`/RTP),
  and the ODU's telnet/SSH on your **local network only**. Do not forward
  these ports from the internet. For remote access, use a VPN.
- Treat every screenshot as personal data until you have hidden the number,
  the Show button, SMS contents, IP addresses, and any account details.

## What is verified, and what is not

- **Outbound VoWiFi calls:** verified working on the reference JODU52140
  with the pinned patched bridge binary and the documented header set.
- **Inbound call routing:** configured in the templates; test it on your own
  softphone.
- **SMS handset delivery:** configured, but confirm real delivery yourself
  before relying on it.
- **Reboot persistence:** the Pi and ODU reboot paths were not exercised on
  the reference unit. The Pi guide explains what to check after a reboot.

See [`verification.md`](verification.md) for the exact evidence and
limitations.

## If you get stuck

1. Check [`troubleshooting.md`](troubleshooting.md) — it starts with plain
   "first aid" checks.
2. Look up unfamiliar words in [`glossary.md`](glossary.md).
3. If you ask for help, **mask** phone numbers, IMSI/IMEI, IP addresses,
   passwords, and account details first. Share only the minimum lines needed.

Now open [`terminal-basics.md`](terminal-basics.md), then start
[Chapter 1 of the Pi guide](pi-guide.md#chapter-1-get-the-pi-ready).
