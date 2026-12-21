# Configuration reference

> **Beginner shortcut:** you do not have to edit these files by hand. The
> guided helper
> `sudo python3 ~/jodu52140-vowifi-sip-bridge/scripts/pi/setup_config.py`
> asks a few questions, generates random secrets, fills every placeholder,
> sets the correct permissions, and backs up existing files. See
> [`pi-guide.md`](pi-guide.md#step-23-create-the-private-config-files). Use
> this page when you want to understand or manually change a value.

All tracked configuration files are **templates**. Replace every
`CHANGE_ME_*` and `YOUR_*` placeholder in your private copies on the Pi.
Never edit the tracked examples to add real values, and never commit the
generated files.

## Placeholder summary

| Placeholder | Where | Meaning |
|---|---|---|
| `CHANGE_ME_ODU_PASSWORD` | `deploy/askpass.sh.example` | Password for `root` on the JODU52140 (stock units use the factory default; use your actual password if changed). |
| `CHANGE_ME_TRUNK_PASSWORD` | `deploy/.env.example`, `deploy/asterisk/pjsip.conf.example` | Shared SIP secret between `gsm-sip-bridge` (`[sip]`) and Asterisk PJSIP trunk `gsmbridge`. Must match in both files. |
| `CHANGE_ME_WEBUI_PASSWORD` | `deploy/.env.example` | Password for the `gsm-sip-bridge` Web UI (`http://<PI_LAN_IP>:8080`). |
| `CHANGE_ME_PHONE_PASSWORD` | `deploy/.env.example`, `deploy/asterisk/pjsip.conf.example` | SIP password for softphone extension `1001`; not read by `gsm-sip-bridge`. Must match in `pjsip.conf`. |
| `CHANGE_ME_SMS_API_KEY` | `deploy/.env.example` | Optional bearer/`X-API-Key` secret for the optional SMS HTTP API. Leave unset if unused. |
| `YOUR_IMSI` | `deploy/config.toml.example` | 15-digit SIM IMSI (`lux_atc 'AT+CIMI'`). Required for a `pcsc_reader` line. |
| `YOUR_IMEI` | `deploy/config.toml.example` | 15-digit modem IMEI (`lux_atc 'AT+CGSN'`). Optional upstream (auto-generated from IMSI if omitted) but pinned here as in the verified deployment. |
| `YOUR_MSISDN_WITH_COUNTRY_CODE` | `deploy/config.toml.example` | Own mobile number in international digits **without** `+`, e.g. `919XXXXXXXXX` (12 digits for India). Used for line identity/alerts and Web UI override. |
| `YOUR_MNC` | `deploy/config.toml.example` | 3-digit mobile network code for your Jio circle (derived from your IMSI; `405` is India's MCC). |
| `YOUR_LAN_SUBNET` | `deploy/asterisk/pjsip.conf.example` | Local LAN CIDR of the Pi and softphones, e.g. `192.168.1.0/24`. |
| `YOUR_PI_LAN_IP` | `deploy/asterisk/pjsip.conf.example` | Pi's LAN IP address, used as Asterisk external media/signaling address. |

Documentation-only placeholders: `<REPO_DIR>` (where you cloned this
repository), `<ODU_LAN_IP>` (factory default `192.168.225.1`), `<PI_LAN_IP>`
(same value as `YOUR_PI_LAN_IP`), `<ODU_ROOT_PASSWORD>`, `<10_DIGIT_RECIPIENT>`.

## Files and permissions on the Pi

Runtime directory: `/opt/gsm-sip-bridge` (the scripts assume this path unless
you edit `gsm-at-proxy.service`).

| Private file | Source template | Recommended mode | Notes |
|---|---|---|---|
| `/opt/gsm-sip-bridge/.env` | `.env.example` | `600`, root | Read by Docker `--env-file` and `start_sms_api.sh`. |
| `/opt/gsm-sip-bridge/askpass.sh` | `askpass.sh.example` | `700`, root | Plain-text ODU root password used by `at_proxy.py` via `SSH_ASKPASS`. |
| `/opt/gsm-sip-bridge/config.toml` | `config.toml.example` | `600`, root | Mounted read-only into the bridge container (which runs as root). |
| `/opt/gsm-sip-bridge/asterisk/pjsip.conf` | `asterisk/pjsip.conf.example` | `644`, root | Mounted read-only; Asterisk inside the container drops privileges to its `asterisk` user, so it must be world-readable on the host. Keep the Pi itself trusted/LAN-only. |

Also ignored/generated: `patched/gsm-sip-bridge` (downloaded binary),
`ttyODU` (PTY symlink created by `at_proxy.py`), `data/` (bridge state/SMS
database), and `logs/` (`at_proxy.log`).

## `.env`

`deploy/.env.example` defines:

| Key | Purpose |
|---|---|
| `PBX_TRUNK_PASSWORD` | Referenced from `config.toml` as `env:PBX_TRUNK_PASSWORD`. Also must be copied into `asterisk/pjsip.conf` under the `[gsmbridge]` auth section. |
| `WEBUI_PASSWORD` | Referenced from `config.toml` as `env:WEBUI_PASSWORD`; also used by `sms_api.py` to log in to the Web UI API. |
| `PHONE_PASSWORD` | Reference copy of the softphone `1001` password (must match `pjsip.conf`). |
| `SMS_API_KEY` | Optional. Required only for `start_sms_api.sh`; must not start with `CHANGE_ME`; use 32+ random characters. |
| `SMS_API_PORT` | Optional SMS API listen port, default `8090`. |
| `SMS_API_DEFAULT_TO` | Optional default recipient (country code + digits) when a request omits `to`. Leave empty if unused. |
| `SMS_API_COUNTRY_CODE` | Optional; bare 10-digit recipients get `+<code>` prefixed (e.g. `91`). |
| `BRIDGE_WEBUI_URL` | Where `sms-api` reaches the bridge, default `http://127.0.0.1:8080`. |
| `BRIDGE_LINE_ID` | IMS line id for SMS; a PC/SC reader line is named `pcsc0`. |
| `RUST_LOG` | Troubleshooting only (commented out in the example). Remove it after collecting logs, re-create the container, and do not leave verbose tracing enabled. |

Generate secrets with a password manager or
`python3 -c 'import secrets; print(secrets.token_urlsafe(32))'`. Do not reuse
the Web UI, trunk, phone, and SMS API secrets.

## `config.toml` (`gsm-sip-bridge`)

Based on `config.toml.example` from upstream 8.29.0, trimmed to the verified
Jio/ODU52140 deployment:

| Section / key | Value or placeholder | Why it matters on JODU52140 |
|---|---|---|
| `[logging] level` | `"info"` | Keep at `info` normally; use temporary `RUST_LOG` for tracing. |
| `[sip] server` / `port` | `"127.0.0.1"` / `5060` | Registers as trunk `gsmbridge` to Asterisk on the host network. |
| `[sip] username` / `password` | `"gsmbridge"` / `env:PBX_TRUNK_PASSWORD` | Must match `[gsmbridge]` in `pjsip.conf`. |
| `[sip] transport` / `local_port` | `"udp"` / `5062` | Local SIP side toward Asterisk. |
| `[bridge] sip_destination` | `"1001"` | Destination for inbound mobile calls on the PBX; must match the softphone extension in `extensions.conf`. |
| `[outbound] enabled` | `true` | Allows Asterisk to place outbound calls through Jio. |
| `[cs] enabled` | `false` | No circuit-switched fallback path on this ODU. |
| `[vowifi] enabled` | `true` | Runs the VoWiFi/ePDG line. |
| `[vowifi] tunnel_engine` | `"strongswan"` | Required for `pcsc_reader` lines and the pinned image's strongSwan integration. |
| `[vowifi] register_request_uri` | `"home-domain"` | Required by Jio: REGISTER must use the 3GPP home-domain realm, not the literal P-CSCF address. |
| `[vowifi] respond_on_client` | `true` | Required by Jio: network-initiated SIP requests must be answered on the Gm client leg the bridge registered over. |
| `[vowifi] sms_delivery_report` | `true` | Required for Jio SMS-over-IMS: acknowledges delivered SMS at the 3GPP layer (RP-ACK) so the message centre releases texts. |
| `[vowifi] originating_headers` | `["icsi", "preferred-identity", "supported", "allow"]` | **Critical for outbound calls on this line.** Supplies the MTSI/`100rel` capability set; combined with the patched binary it makes Jio stop aborting at answer time. Do not drop any of the four names. |
| `[[vowifi.line]] pcsc_reader` | `true` | Uses the PC/SC reader presented by `vowifi-usim-bridge` (`pcsc0`), because the 52140 modem is not USB-enumerated on the Pi. |
| `[[vowifi.line]] imsi_override` | `YOUR_IMSI` | Mandatory for a `pcsc_reader` line: binds the line to the SIM/reader identity and avoids repeated AT reads. |
| `[[vowifi.line]] imei_override` | `YOUR_IMEI` | Pins the IMEI used in the IMS Contact identity (otherwise an IMEI may be read/generated). |
| `[[vowifi.line]] msisdn` | `YOUR_MSISDN_WITH_COUNTRY_CODE` | Own number for line identity/alerts and Web UI display/override; use digits only including country code (`919XXXXXXXXX`). |
| `[[vowifi.line]] mcc` / `mnc` | `"405"` / `YOUR_MNC` | Network identity (India Jio MCC `405`; 3-digit MNC from your IMSI). Upstream can derive these on some lines, but the verified deployment pins them; if you enter the wrong MNC, the ePDG FQDN/IMS realm will be wrong. |
| `[sms] enabled` / `db_path` | `true` / `"/data/store.db"` | SMS over IMS storage inside the container's `/data` bind mount. |
| `[webui] enabled` / `listen_addr` / `port` / `password` | `true` / `"0.0.0.0"` / `8080` / `env:WEBUI_PASSWORD` | Management UI and API. LAN-only; never port-forward `8080`. |

Notes:

- `mcc`/`mnc` are optional upstream and can be derived from the SIM. If your
  line fails to register and you suspect MNC length, verify your IMSI prefix
  first; do not guess more than one value.
- Keep `msisdn` without a leading `+` if you follow the verified 12-digit
  format (`91XXXXXXXXXX`). The upstream example shows a leading `+`; both
  may parse, but the reference deployment used digits only.
- `imei_override` is a device identity; treat it as private and do not post
  it in issues or logs.

## `askpass.sh`

```
#!/bin/sh
echo 'CHANGE_ME_ODU_PASSWORD'
```

- Must be executable (`chmod 700 askpass.sh`).
- `at_proxy.py` invokes `ssh` with `SSH_ASKPASS=<script>`,
  `SSH_ASKPASS_REQUIRE=force`, and `DISPLAY=:0`; `ssh` prints the script's
  output as the password.
- If the password contains a single quote, either use double quotes and
  escape shell metacharacters correctly or write the password to a
  root-only file and print it with `cat /path/to/file`. Keep it to one line.
- The file is plain text. Full-disk encryption/secure boot and restricting
  Pi access are your responsibility.

## `asterisk/pjsip.conf`

Copy `asterisk/pjsip.conf.example` to `asterisk/pjsip.conf` and set:

- `local_net=YOUR_LAN_SUBNET` so Asterisk recognizes local SIP endpoints.
- `external_media_address=YOUR_PI_LAN_IP` and
  `external_signaling_address=YOUR_PI_LAN_IP`.
- Under the two `type=auth` sections, replace
  `CHANGE_ME_PHONE_PASSWORD` (for `1001`) and `CHANGE_ME_TRUNK_PASSWORD`
  (for `gsmbridge`). The trunk password **must equal** `PBX_TRUNK_PASSWORD`
  in `.env`; the phone password must equal `PHONE_PASSWORD`.
- Section names `[1001]` and `[gsmbridge]` for endpoint/auth/aor are
  intentional: the AOR name must match the SIP username.

The template sets codecs `ulaw,alaw,g722`, `direct_media=no`,
`rewrite_contact=yes`, `rtp_symmetric=yes`, and `force_rport=yes`. Keep
`direct_media=no` so RTP stays anchored through Asterisk and the bridge.

## `asterisk/extensions.conf`

- Context `from-phone`: normalizes dialed numbers before sending them to
  the bridge. `+91XXXXXXXXXX`, `91XXXXXXXXXX`, and `XXXXXXXXXX` all become a
  bare 10-digit national number. A leading `+` in the Jio Request-URI drew a
  `487` in testing, so keep the `+91` stripping for Indian numbers.
- For a country other than India, copy this file on the Pi and edit the
  patterns under `[from-phone]`/`[outbound]` to match your national dialing;
  keep `Dial(PJSIP/${EXTEN}@gsmbridge,60)`.
- Context `from-bridge`: inbound calls to `1001` or any extension are sent
  to `PJSIP/1001`. Change `1001` for your softphone extension, and update
  `[bridge].sip_destination` in `config.toml` and the `[1001]` endpoint in
  `pjsip.conf` to match.

## Optional SMS HTTP API

`deploy/sms-api/` is a small Python service with no external dependencies.
It logs in to the bridge Web UI API as `WEBUI_PASSWORD`, caches the session
cookie, and forwards:

- `GET /health` -> `200 {"status":"ok","service":"sms-api"}` (no auth)
- `POST /sms` or `POST /send` with header
  `Authorization: Bearer <SMS_API_KEY>` (or `X-API-Key: <SMS_API_KEY>`) and
  JSON body `{"to":"<recipient>","text":"<message>"}`. `to` may be omitted
  when `SMS_API_DEFAULT_TO` is set. If `SMS_API_COUNTRY_CODE` is set, a bare
  10-digit `to` becomes `+<country_code><number>`.
- The service forwards to `POST /api/lines/<BRIDGE_LINE_ID>/sms` on
  `BRIDGE_WEBUI_URL` and returns the bridge's response.
- It listens on `SMS_API_HOST` (default `0.0.0.0`) port `SMS_API_PORT`
  (default `8090`) with no TLS. Use it only on a trusted LAN or bind it to
  `127.0.0.1` if only local callers need it.

The reference build verified the bridge-side submission path only; confirm
delivery to a real handset yourself before depending on it.
