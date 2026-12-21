# Architecture

> **New here?** The beginner's path is
> [`start-here.md`](start-here.md) → [`pi-guide.md`](pi-guide.md) (Chapter 1)
> → [`odu-guide.md`](odu-guide.md) → [`pi-guide.md`](pi-guide.md)
> (Chapter 2). This page is the technical reference behind those guides.

## High-level diagram

```mermaid
flowchart LR
    Phone["Softphone (SIP 1001)"] -->|"UDP 5060"| PBX["Asterisk 22 PBX<br/>Docker, host network"]
    PBX -->|"PJSIP trunk gsmbridge<br/>127.0.0.1:5060"| Bridge["gsm-sip-bridge 8.29.0<br/>Docker, host network"]
    Bridge -->|"ePDG IKEv2/IPsec + IMS SIP<br/>Gm IPsec"| Jio["Jio ePDG / IMS core"]
    Bridge -->|"PC/SC client<br/>127.0.0.1:15963"| USIM["vowifi-usim-bridge loop<br/>+ pcscd / vpcd"]
    USIM -->|"/dev/ttyODU"| Proxy["at_proxy.py<br/>PTY ttyODU"]
    Proxy -->|"SSH, flock, lux_atc<br/>TCP 22, LAN"| ODU["JODU52140 ODU<br/>/sbin/lux_atc"]
    ODU --- SIM[("Jio USIM")]
    Client["Browser / optional SMS API"] -->|"8080 / 8090"| Bridge
    Phone <-->|"RTP (10000-20000)"| PBX
    PBX <-->|"RTP"| Bridge
    Bridge <-->|"RTP inside IPsec"| Jio
```

## Components on the reference deployment

| Component | Where | Role |
|---|---|---|
| **JODU52140 ODU** | Separate router | Runs the Quectel RG520F-JO modem and hosts the USIM. Stock firmware has no usable SIP client for this setup. The modem's AT interface is accessed via `/sbin/lux_atc`. |
| **Dropbear SSH** | ODU, `/persist/dropbearmulti`, TCP 22 | Installed by `scripts/odu/install_dropbear_52140.py` from the pinned JioAF binary, started immediately and appended to `/etc/init.post_boot.sh` for future boots. Stock telnet on 23 remains available. |
| **`at_proxy.py`** | Pi host, `/opt/gsm-sip-bridge/at_proxy.py`, systemd `gsm-at-proxy.service` | Creates a PTY symlinked as `ttyODU`. Each AT line written by the container is executed on the ODU as one `flock -x /var/lock/lux_atc.lock timeout -s KILL 15 /sbin/lux_atc '<cmd>'` over SSH. Returns cleaned `lux_atc` output. Serializes access so the ODU's own AT poller and the bridge do not collide. |
| **`gsm-sip-bridge` container** | Pi, `ghcr.io/selvakn/gsm-sip-bridge@sha256:7f688598...` (upstream 8.29.0) + bind-mounted patched binary | Runs `supervise`, `charon` (strongSwan), `pcscd --foreground`, `vowifi-sip-agent`, `vowifi-ims-agent`, and the main bridge. Builds the ePDG tunnel, registers IMS, handles SIP call bridging and SMS-over-IMS, and serves the Web UI/API on `8080`. |
| **`vowifi-usim-bridge` retry loop** | Entrypoint subshell inside the bridge container | `supervise` does not spawn this helper for `pcsc_reader` lines, so `container_entry.sh` keeps one running with `--modem /dev/ttyODU --vpcd-host 127.0.0.1 --vpcd-port 15963`. It talks to the SIM via PC/SC and retries until `pcscd` is ready. |
| **`pcscd` + `vpcd`** | Inside bridge container | Provides a virtual PC/SC reader named `"Jio ODU SIM"` via `/etc/reader.conf.d/vpcd` (mounted from `deploy/vpcd.conf`) and `/usr/lib/pcsc/drivers/serial/libifdvpcd.so`. `gsm-sip-bridge` sees it as line `pcsc0`. |
| **Patched `gsm-sip-bridge` binary** | `/opt/gsm-sip-bridge/patched/gsm-sip-bridge`, bind-mounted to `/usr/local/bin/gsm-sip-bridge:ro` | Replaces the upstream 8.29.0 binary inside the container with a Jio setup-`UPDATE` fix from the pinned Lucifer1590 release. SHA-256 is checked before start. |
| **Asterisk 22 PBX** | Pi, `local/asterisk-pbx:22`, Docker host network | PJSIP registrar for softphone extension `1001` and trunk `gsmbridge`. Normalizes Indian dialed numbers, bridges audio between softphone and bridge, routes inbound mobile calls to `1001`. |
| **Web UI** | Bridge container, TCP 8080 | Shows line state (`pcsc0`, Tunnel/IPsec/Gm/Uplink, registration), lets you send SMS/review SMS, and provides the authenticated API used by the optional SMS service. |
| **Optional SMS API** | `sms-api` container, TCP 8090 | Authenticated HTTP wrapper (`POST /sms`) that logs in to the bridge Web UI API and forwards SMS requests. Not required for calling. |

The host's own `pcscd.service` is **not** used and can remain inactive; PC/SC
runs inside the bridge container.

## Why the 52140 differs from the 51642 recipe

The 52140 (Quectel RG520F-JO / SDX65) does not expose the SIM through a
plain serial AT port in the same way as the 51642 (`/dev/smd11` + `atcli`).
Instead, the reference architecture uses:

1. **SSH-accessed `/sbin/lux_atc`** on the ODU through `at_proxy.py`, with a
   remote `flock`. The stock 52140 has telnet only, so Dropbear is added on
   port 22. Dropbear lives in `/persist` and is started from
   `/etc/init.post_boot.sh`; nothing is flashed and telnet remains enabled.
2. **`pcsc_reader = true`** on a `gsm-sip-bridge` line, with
   `tunnel_engine = "strongswan"`. Upstream `supervise` expects a PC/SC
   reader; `vowifi-usim-bridge` + `vpcd` turns the `AT+CSIM` APDU traffic
   from the PTY into that virtual reader.
3. **`AT+CSIM` quoting normalization** in `at_proxy.py`: `lux_atc` expects
   the hex APDU argument in double quotes; the proxy normalizes the unquoted
   form if one arrives:
   `AT+CSIM=10,00A4...` -> `AT+CSIM=10,"00A4..."`.
4. **Timeout budgeting in `at_proxy.py`:** normal AT commands get a 4.5 s
   subprocess budget to fit the bridge's ~5 s AT expectation (`lux_atc`
   startup adds ~1 s); `AT+CSIM=` APDUs get 18 s.

## SIM/AT data path

```text
gsm-sip-bridge (pcsc_reader line)
  -> PC/SC client to 127.0.0.1:15963
  -> pcscd in container with reader "Jio ODU SIM"
  -> libifdvpcd.so -> TCP vpcd channel 0x3E5B
  -> vowifi-usim-bridge (inside container)
  -> /dev/ttyODU  (bind mount of /opt/gsm-sip-bridge/ttyODU -> /dev/pts/N)
  -> at_proxy.py (host PTY master)
  -> ssh root@<ODU_LAN_IP> "flock -x /var/lock/lux_atc.lock timeout -s KILL 15 /sbin/lux_atc 'AT...'"
  -> ODU modem / USIM
```

`at_proxy.py` writes each command and response to
`/opt/gsm-sip-bridge/logs/at_proxy.log` (it logs AT commands/responses,
which may include identifiers such as IMSI responses — treat this log as
private).

## Network and IPsec path

`gsm-sip-bridge` runs with `--privileged --network host` and mounts
`/dev/net/tun`, `/sys` (ro), and `/var/run/netns` (rshared). On startup,
`supervise` starts `charon` and the agents. The bridge:

1. Uses strongSwan to establish an IKEv2/IPsec ePDG tunnel to the carrier's
   ePDG (Jio) using EAP-AKA over the virtual USIM.
2. Creates an internal network namespace (`ims0`) with veth pairs and
   installs XFRM state/policies for the Gm interface toward the P-CSCF.
3. Registers over IMS SIP using `register_request_uri = "home-domain"`, then
   answers network-initiated requests on the Gm client leg
   (`respond_on_client = true`).
4. Keeps the IPsec/IMS state alive and exposes status through the Web UI.

Required kernel modules on the Pi: `xfrm_user` and `xfrm_interface`, loaded
at boot from `/etc/modules-load.d/gsm-sip-bridge-xfrm.conf`.

## Outbound call flow (verified Jio behavior)

1. Softphone dials a number on extension `1001`; Asterisk `[from-phone]`
   normalizes Indian formats to a 10-digit national number and dials
   `PJSIP/<number>@gsmbridge`.
2. Bridge sends the outbound IMS `INVITE` with the configured
   `originating_headers`:
   `icsi`, `preferred-identity`, `supported`, `allow`. This adds MTSI
   ICSI/service headers, `P-Preferred-Identity`, `Supported: 100rel, timer`
   (enabling reliable provisional responses/session timer), and the full
   MTSI `Allow` list.
3. Jio responds with reliable `183 Session Progress`
   (`Require: timer,100rel`, with `RSeq`); the bridge answers with `PRACK`.
4. While the call is still being set up (after the reliable `183`, before
   the final `200 OK`), Jio sends one or more **in-dialog `UPDATE` requests
   carrying an SDP offer**. Upstream 8.29.0 declined these with `405 Method
   Not Allowed`; Jio then aborted the call with `487 Request Terminated`
   (SIP `14018`, "invalid SDP offer or answer"). The patched binary
   (`patches/gsm-sip-bridge-8.29.0-jio-setup-update.patch`) answers each
   setup `UPDATE` with `200 OK` + SDP and session-refresh headers (verified
   with `Session-Expires: 1800;refresher=uac`).
5. Jio sends the final `200 OK` to the `INVITE`; the bridge sends `ACK`.
   RTP media bridges between the carrier leg and the Asterisk/PBX leg.
   Verified result: two-way audio (`both-ways`), non-zero RTP in both
   directions, and PBX-initiated `BYE` on hangup.

Why both fixes are required:

- Without the header set, Jio withholds the reliable `183`/PRACK and
  setup-`UPDATE` behavior or fails the call.
- With the header set but the unpatched binary, Jio's setup `UPDATE` gets
  `405` and the call still aborts with `487`.
- With the patched binary but only `["icsi", "preferred-identity"]`, the
  earlier live test still failed; the verified working combination is
  **all four headers + patched binary**.

## Inbound call and SMS data flow

- **Inbound mobile call:** Jio sends `INVITE` to the registered IMS contact;
  the bridge answers on the Gm client leg (`respond_on_client = true`) and
  bridges the call to Asterisk trunk `gsmbridge`; Asterisk context
  `from-bridge` dials PJSIP/`1001`, ringing the softphone registered as
  `1001`. Routing is configured; verify on your own softphone.
- **SMS over IMS:** inbound/outbound SMS is handled by the bridge's IMS/SMS
  stack and stored in `/data/store.db` inside the container (`deploy/data` on
  the host). `sms_delivery_report = true` makes the bridge send the 3GPP
  RP-ACK delivery report Jio requires. The Web UI's SMS pages use the same
  bridge API. Full handset delivery was not confirmed in the reference
  verification record; test before relying on it.
- **Optional SMS API:** HTTP client -> `sms-api` on `8090` (bearer key) ->
  logs into `http://127.0.0.1:8080/api/login` with `WEBUI_PASSWORD` -> `POST
  /api/lines/pcsc0/sms`. It holds the session cookie, regenerates on `401`,
  and returns the bridge response.

## Container and service lifecycle

- `gsm-at-proxy.service` (systemd): `Type=simple`, `Restart=always`,
  `RestartSec=3`, enabled at boot. Creates `/opt/gsm-sip-bridge/ttyODU`
  symlink to the PTY slave when it starts.
- `asterisk` container: `local/asterisk-pbx:22`, `--network host`,
  `--restart=unless-stopped`, configs bind-mounted read-only.
- `gsm-sip-bridge` container: `--restart=unless-stopped`, environment from
  `.env`, entrypoint `/container_entry.sh` (bind-mounted ro). On a manual
  restart, `start_container.sh` gracefully stops the old container
  (`docker stop -t 30`) so the IMS line can de-register, removes it, cleans
  a stale `/var/run/netns/ims0` only if present, and recreates it.
- `container_entry.sh` starts the `vowifi-usim-bridge` retry loop in the
  background, then `exec`s `gsm-sip-bridge supervise`. It intentionally does
  **not** echo the Web UI password (the upstream Lucifer entrypoint did; the
  password is only in `.env`/`config.toml` here).
- `sms-api` container (optional): `--network host`, `env-file .env`,
  `--restart=unless-stopped`, started manually by `start_sms_api.sh`.

### Reboot caveat (be explicit)

The Pi reboot path was **not** exercised in the reference deployment and
has a known sharp edge: on reboot, `at_proxy.py` creates a new PTY, while a
Docker auto-restart of the existing `gsm-sip-bridge` container reuses the
bind mount resolved when it was created. After any Pi reboot:

1. Check `systemctl status gsm-at-proxy` and
   `readlink -f /opt/gsm-sip-bridge/ttyODU`.
2. Run `scripts/pi/verify_stack.sh`.
3. If `ttyODU` or bridge health is wrong, run
   `sudo /opt/gsm-sip-bridge/start_container.sh` to recreate the container
   against the current PTY.

ODU reboot behavior (Dropbear start block in `/etc/init.post_boot.sh`) is
also configured but was not verified by rebooting the reference ODU; avoid
ODU reboots.
