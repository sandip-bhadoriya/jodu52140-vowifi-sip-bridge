# Requirements checklist

This page lists everything the JODU52140 VoWiFi/SIP setup needs. If you are
new, start with [`start-here.md`](start-here.md) instead; come back here for
the detailed requirements.

> **Scope:** this project is for the **Jio AirFiber JODU52140** only. Do not
> run it on a different ODU model unless you have checked that model's AT
> interface and recovery path yourself.

## 1. Hardware and operating system

| Item | Requirement | Reference deployment |
|---|---|---|
| ODU | **Jio AirFiber JODU52140** (Quectel RG520F-JO / SDX65), powered and online | JODU52140, kernel `sdxlemur 5.4.242-perf`, armv7l |
| SIM | Active Jio USIM in the ODU; normal 5G data connection working; VoWiFi allowed on your plan | Working Jio USIM; no APN/IMS changes |
| Pi | **64-bit (aarch64)** single-board computer. 32-bit/armhf is not supported by the pinned bridge image or binary. 2 GB RAM minimum, 4 GB+ recommended. | Raspberry Pi 4 Model B Rev 1.4, Raspberry Pi OS / Debian 13 (trixie), 64-bit kernel 6.18 |
| Storage | 16 GB+ microSD (32 GB recommended); about 2 GB free for images, Asterisk, and data/logs | 30 GB rootfs |
| Network | Pi and ODU on the same local network; your PC/phone softphone can reach the Pi on that LAN; ODU has internet access | Pi and softphone on the LAN; ODU at its management address |
| Power | Stable official supply for the Pi; ODU stays on its existing power | — |
| SIP client | Any SIP softphone app on your PC or mobile (Linphone, Zoiper, MicroSIP, etc.) | — |

## 2. Software on the Pi

The [Pi guide, Chapter 1](pi-guide.md#chapter-1-get-the-pi-ready) installs
everything step by step. In summary you need on a 64-bit Raspberry Pi OS /
Debian (bookworm or trixie):

- `python3` (3.7+; 3.13 verified), standard library only;
- `git` (to clone this project; optional if you copy files another way);
- `openssh-client` (`ssh`), `curl`, `tar`, `gzip`, `base64`, `sha256sum`
  (coreutils), `ca-certificates`;
- `iproute2` (`ip`, `ss`), `kmod` (`modprobe`), `systemd`;
- Docker Engine (29.10.2 verified) with the `docker` CLI and daemon running.

The Pi needs internet access to GitHub, `raw.githubusercontent.com`, and
`ghcr.io` during installation for:

- the pinned `ghcr.io/selvakn/gsm-sip-bridge` image;
- the pinned Lucifer1590 release bundle containing the patched binary;
- the pinned Asterisk 22 arm64 build downloaded while building the Asterisk
  container image.

The **ODU itself** also needs working internet/DNS for one download:
`/persist/dropbearmulti` from `raw.githubusercontent.com` (Frozenxc/JioAF).
Its normal Jio connection is enough.

## 3. Kernel and Docker capabilities on the Pi

- Kernel modules `xfrm_user` and `xfrm_interface` must be available. The
  setup loads them and persists them in
  `/etc/modules-load.d/gsm-sip-bridge-xfrm.conf` from `deploy/xfrm.conf`.
- `/dev/net/tun` must exist (used by strongSwan for the ePDG tunnel).
- The `gsm-sip-bridge` container runs `--network host --privileged` with
  `/dev/net/tun`, `/sys`, and `/var/run/netns` mounts.
- The `asterisk` container runs with host networking on UDP 5060 and RTP
  10000–20000.

The read-only preflight check verifies these:

```bash
cd ~/jodu52140-vowifi-sip-bridge
sudo ./scripts/pi/preflight.sh
```

Fix every `[FAIL]` line before continuing. Warnings about ODU port 22 or the
XFRM modules are expected before those steps are done (if your ODU is not at
`192.168.225.1`, add `ODU_HOST=<your-odu-address>` before the command, e.g.
`sudo ODU_HOST=192.168.225.1 ./scripts/pi/preflight.sh`).

## 4. ODU access

- **Management address:** factory default `192.168.225.1`. The Pi must be
  able to reach it. If you changed the ODU's LAN address, use your address in
  the examples.
- **Stock telnet on TCP 23** must be reachable from the Pi, and the ODU
  `root` password must be known. Stock units use the factory default
  `oelinux123`; if you changed it, pass it privately to the helper.
- **SSH on TCP 22 is not present on a stock 52140.** The
  [`ODU guide`](odu-guide.md) adds Dropbear on port 22 so the Pi's AT proxy
  can run `/sbin/lux_atc` commands over SSH. It verifies the binary hash,
  backs up `/etc/init.post_boot.sh`, starts Dropbear immediately, leaves
  telnet on 23 alone, and needs **no reboot, no flashing, and no MTD writes**.
- The 52140 uses `/sbin/lux_atc` for AT commands and `flock -x
  /var/lock/lux_atc.lock` to avoid colliding with the ODU's own AT users.
  There is no raw serial (`/dev/smd11`) access from the Pi in this design.

Quick reachability check from the Pi:

```bash
ping -c 2 192.168.225.1
timeout 3 bash -c "</dev/tcp/192.168.225.1/23" && echo "ODU telnet reachable"
```

If the ODU is not reachable over its LAN address, fix the LAN/route first.
Do not change the ODU's management IP, APN, IMS, or firmware to work around a
network problem.

## 5. Values you must provide privately

These values stay on the Pi in root-only files. The [Pi guide, Step
2.2](pi-guide.md#step-22-collect-your-personal-values) shows how to read the
SIM values.

| Value | Format / source |
|---|---|
| **IMSI** | 14–15 digits from the ODU SIM (`ssh root@<ODU> "lux_atc 'AT+CIMI'"`) |
| **IMEI** | 15 digits from the ODU modem (`ssh root@<ODU> "lux_atc 'AT+CGSN'"`) |
| **Own mobile number (MSISDN)** | Country code + number, digits only, no `+` (India: `91` + 10 digits, e.g. `919XXXXXXXXX`). Use the number tied to the SIM/line. `AT+CNUM` is not guaranteed to return it; check the MyJio app or phone settings. |
| **MCC / MNC** | India/Jio MCC is `405`. The MNC is a 2–3 digit code from your IMSI (Jio India normally 3 digits, the digits after `405`). |
| **ODU root password** | Stock `oelinux123` unless changed. Used by `askpass.sh` on the Pi. |
| **Pi LAN IP and subnet** | From `hostname -I` and `ip -4 -o addr show scope global` (e.g. `192.168.1.50` and `192.168.1.0/24`). |
| **New secrets** | SIP trunk, Web UI, softphone, and optional SMS API passwords. The guided setup generates strong random values for you. |

Never commit these values, paste them into chat or AI tools, or share
screenshots showing them.

## 6. Ports and network exposure

| Where | Port | Purpose | Exposure |
|---|---|---|---|
| ODU | TCP 23 | Stock telnet (setup/management) | LAN only |
| ODU | TCP 22 | Dropbear SSH for the Pi's AT proxy | LAN only |
| Pi | UDP 5060 | Asterisk PJSIP SIP transport | LAN only |
| Pi | UDP 10000–20000 | Asterisk RTP media | LAN only |
| Container | UDP 5062 | Bridge SIP toward Asterisk | Local host |
| Pi | TCP 8080 | `gsm-sip-bridge` Web UI/API | LAN only; never port-forward |
| Pi | TCP 8090 | Optional SMS HTTP API (no TLS) | LAN/localhost only; never port-forward |
| Container | TCP 15963 (`127.0.0.1`) | Virtual PC/SC channel between SIM bridge and `pcscd` | Container-internal |
| Outbound | IKEv2 (UDP 500/4500), ESP, SIP/TLS to Jio | VoWiFi tunnel and IMS | Normal outbound internet |

Check that nothing else already uses UDP 5060 or TCP 8080/8090:

```bash
sudo ss -lntup | grep -E ':(5060|8080|8090)\b' || true
```

## 7. Before any installation

- Read [`security-and-privacy.md`](security-and-privacy.md) and the
  disclaimer in [`start-here.md`](start-here.md).
- Have a recovery plan for the Pi (you can always reflash its microSD), and
  keep the ODU untouched except for the documented Dropbear files.
- Do not expose any of the services above to the internet. Use a VPN for
  remote access.
