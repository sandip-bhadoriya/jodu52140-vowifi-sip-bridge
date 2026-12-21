# Verification record

This page records what was actually observed on the reference JODU52140
deployment on 2026-12-20 (UTC), and what remains unverified. No phone
numbers, SIM/modem identifiers, secrets, or LAN addresses are reproduced
here.

## Reference environment

| Item | Observed |
|---|---|
| ODU | Jio AirFiber JODU52140 (Quectel RG520F-JO / SDX65), ODU kernel `sdxlemur 5.4.242-perf ... armv7l` |
| ODU IMS config (read-only) | `AT+QCFG="ims"` -> `+QCFG: "ims",2,0` — unchanged before and after |
| ODU SSH addition | `/persist/dropbearmulti` SHA-256 `6e76f91ad0ee28757e3f220335a6ba48e270b9062adaf0084e4f3ab59c2ce916`; init block marker in `/etc/init.post_boot.sh`; syntax valid; TCP 22 and TCP 23 listening |
| Pi | Raspberry Pi 4 Model B Rev 1.4, aarch64 |
| Pi OS / kernel | Debian GNU/Linux 13 (trixie), `6.18.65+rpt-rpi-v8` |
| Docker | 29.10.2 (host networking containers) |
| Bridge container image | `ghcr.io/selvakn/gsm-sip-bridge@sha256:7f688598c1cbaccc431c15b47181d16cb4c6dc502453bd57b00cdff7136c5c8d` (OCI index digest for tag `latest`, reported version 8.29.0) |
| Asterisk container | locally built `local/asterisk-pbx:22` (Asterisk 22.12.0 arm64 build downloaded in Dockerfile) |
| Patched binary in container | SHA-256 `9a84f1dc19e20c8e7a5785fa3dee596b54b78976a9de474ea04711dc297e7b45`, bind-mounted from `/opt/gsm-sip-bridge/patched/gsm-sip-bridge` over `/usr/local/bin/gsm-sip-bridge` |

The GHCR digest was checked against the registry: `manifests/latest` and
`manifests/sha256:7f6885...` both returned HTTP 200 with an OCI image index
and the same digest, so the pin is pullable on a fresh Pi.

## Pinned downloads verified

| Artifact | Pinned source | Verified SHA-256 |
|---|---|---|
| Patched binary release bundle `jodu51642-voip-bridge-pi-arm64-v8.29.0-jio-update-fix.1-587f18d5.tar.gz` | `Lucifer1590/JODU51642_SIP` release `v8.29.0-jio-update-fix.1` | `a9c65df9bce56cfcde497e93d5016e47fea08681abeefb42bded163be4fac3ce` |
| Patched `gsm-sip-bridge` arm64 binary extracted from bundle | same release | `9a84f1dc19e20c8e7a5785fa3dee596b54b78976a9de474ea04711dc297e7b45` |
| `dropbearmulti` (ODU armv7l) | `Frozenxc/JioAF` `devices/52140/dropbearmulti` | `6e76f91ad0ee28757e3f220335a6ba48e270b9062adaf0084e4f3ab59c2ce916` |

`scripts/pi/fetch_patched_binary.sh` was executed end-to-end on the Pi
against the pinned GitHub release into a temporary destination: it verified
the release bundle hash, extracted only `./patched/gsm-sip-bridge`, verified
the binary hash, and installed it with mode `755`.

## Outbound call fix — observed result

Configuration in the running bridge:

```toml
originating_headers = ["icsi", "preferred-identity", "supported", "allow"]
```

With both the patched binary and this header set, a test outbound call to a
mobile number (not recorded here) produced:

1. Reliable `183 Session Progress` from Jio with `Require: timer,100rel`
   and `RSeq: 1`.
2. `PRACK` accepted by Jio.
3. Carrier setup-time in-dialog `UPDATE` requests with SDP (two observed).
   The patched bridge answered each with `200 OK` carrying SDP and
   `Session-Expires: 1800;refresher=uac`.
4. Final `200 OK` to the `INVITE`; bridge sent `ACK`.
5. Call bridged with media verdict `both-ways` and non-zero RTP counters in
   both directions (carrier and PBX legs).
6. PBX sent `BYE` to hang up the call.

Earlier failures on the same line had included `487 Request Terminated`
(SIP `14018`, invalid SDP offer or answer) when the minimal or partial
header set was used. Upstream 8.29.0 declines a setup-time `UPDATE` with
`405`; the patch in `patches/` changes that to answer the UPDATE with SDP.
The verified fix therefore requires **both** the patched binary **and** all
four `originating_headers`.

## Service health observed after the test

- Temporary verbose tracing (`RUST_LOG`) was removed and `.env` restored
  from the pre-trace backup.
- `gsm-sip-bridge` was gracefully recreated and reported `Up ... (healthy)`.
- Web UI (`http://<PI_LAN_IP>:8080`, screenshot redacted) showed:
  - version `8.29.0`, PBX `registered`;
  - line `pcsc0`, `VoWiFi · Jio (405-XXX)` (MNC masked as `XXX` in the
    published screenshot), **Healthy**;
  - Number masked (`•••• ••••`), Show button hidden before capture;
  - Registration `registered`; Registration/Tunnel/IPsec/Gm/Uplink status
    indicators all up; `Calls now 0`.
- `gsm-at-proxy.service` active/running; `ttyODU` symlink resolved to a
  character device.
- Asterisk running; endpoints `1001` and `gsmbridge` present;
  `gsmbridge` contact registered; a softphone `1001` contact registered.
- Container health check `healthy`.

## Scripts tested

| Script | Validation performed |
|---|---|
| `scripts/odu/install_dropbear_52140.py` | `--status` executed from the Pi against the reference ODU over telnet; returned `RESULT: OK` with all checks passing. Local `py_compile` passes. The write path is the same operation used to set up the reference ODU (Dropbear binary + marked init block), but was not re-run on a second fresh ODU for this record. |
| `scripts/pi/preflight.sh` | Syntax checked (`bash -n`); commands were exercised individually on the Pi. |
| `scripts/pi/setup_config.py` | Executed on the reference Pi in a temporary config directory with obvious dummy values (`999999999999999`, `888888888888888`, `919000000001`, `405`/`999`, `192.168.1.50`, `192.168.1.0/24`). Verified: generated `.env`/`config.toml`/`proxy.env` mode `600`, `askpass.sh` `700`, `asterisk/pjsip.conf` `644`; no `CHANGE_ME_*`/`YOUR_*` placeholders left; trunk and phone passwords match `pjsip.conf`; `originating_headers` retained; `askpass.sh` passes `sh -n`; `config.toml` parses with `tomllib` and contains the entered IMSI/IMEI/MSISDN/MCC/MNC. Temporary files were deleted after the test. |
| `scripts/pi/fetch_patched_binary.sh` | Executed on the Pi against the pinned release into a temp destination; bundle and binary hashes verified. |
| `scripts/pi/verify_stack.sh` | Executed read-only on the reference Pi; `0 failure(s)` after accepting informational warnings. |
| `deploy/start_container.sh`, `start_asterisk.sh`, `start_sms_api.sh`, `container_entry.sh`, `deploy/at_proxy.py`, `deploy/sms-api/sms_api.py` | Syntax checked; the running reference containers were created with the equivalent configuration (the repo adds the digest pin, patched-binary hash check, and removes Web UI password logging from the entrypoint). |

## Known limitations / not verified here

- **Inbound call routing** (`from-bridge` -> extension `1001`) is configured
  in the templates but is not covered by this verification record; test it
  with your softphone.
- **SMS end-to-end handset delivery** was not independently confirmed in
  this record. The bridge's SMS-over-IMS path and RP-ACK behavior
  (`sms_delivery_report = true`, required by Jio) are in place; the optional
  SMS HTTP API forwards submissions to the bridge. Verify actual handset
  delivery on your own line.
- **ODU reboot persistence** (Dropbear start block in
  `/etc/init.post_boot.sh`) was not verified by rebooting the ODU. The ODU
  was deliberately not rebooted; nothing was flashed or written to MTD.
- **Pi reboot persistence** was not exercised; see the PTY caveat in
  [`architecture.md`](architecture.md#reboot-caveat-be-explicit) and
  [`pi-guide.md`](pi-guide.md#step-214-reboot-stop-and-update).
- The host-only `sms-api` image build via `deploy/sms-api/Dockerfile` was
  not needed on the reference deployment; the service's sending path uses
  the shared `sms_api.py` logic.

## Final privacy audit (2026-12-21)

Before publishing, the repository was checked again for personal data:

- **Working tree and full git history:** both commits (`6f4f2f0` and
  `f835697`) were scanned for phone/SIM-like digit runs, private `10.x`
  addresses, the local OS user path, local usernames, and the private Pi
  helper values. No matches were found in tracked files or history.
- **Comparison against the live Pi configuration (values kept in memory,
  never printed):** tracked files were compared with the live `.env`
  passwords, `askpass.sh` value, `config.toml` IMSI/IMEI/MSISDN/MNC,
  `asterisk/pjsip.conf` passwords, and `proxy.env` ODU address. No live
  secret or personal value appears in the repository. The only match was the
  publicly known stock factory ODU default already documented as an
  intentional example.
- **Web UI screenshot:** the JPEG contains only the standard JFIF and ICC
  profile header segments — no EXIF, GPS, author, comment, or software/path
  metadata. The image has no visible phone number, reveal button, password,
  or private network address.
- **Intentionally public:** the project URL and Git commit author reference
  the public GitHub account handle and its GitHub noreply address only.
  There are no real names, mobile numbers, IMSI/IMEI/MSISDN values, LAN/ISP
  addresses, passwords, tokens, raw logs, or SMS/call records.

At the time of this audit the GitHub repository is still **private**; make
it public only after the owner's explicit approval.
