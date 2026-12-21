# Troubleshooting

> **New to this?** Read [`terminal-basics.md`](terminal-basics.md) first so
> you know how to paste commands and read errors, and look up unfamiliar words
> in [`glossary.md`](glossary.md). The beginner guides are
> [`pi-guide.md`](pi-guide.md) and [`odu-guide.md`](odu-guide.md).

Start with read-only diagnostics. Never paste raw logs containing phone
numbers, IMSI/IMEI, IP addresses, Call-IDs, Authorization headers, or
passwords into issues or chat; redact them first.

## First diagnostics

On the Pi:

```bash
sudo systemctl status gsm-at-proxy --no-pager
ls -l /opt/gsm-sip-bridge/ttyODU
sudo tail -n 50 /opt/gsm-sip-bridge/logs/at_proxy.log
sudo docker ps -a --filter name=asterisk --filter name=gsm-sip-bridge --filter name=sms-api
sudo docker inspect --format '{{.State.Status}} health={{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' gsm-sip-bridge
sudo docker logs --tail 150 gsm-sip-bridge
sudo docker logs --tail 80 asterisk
sudo docker exec asterisk asterisk -rx 'pjsip show endpoints'
sudo docker exec asterisk asterisk -rx 'pjsip show contacts'
sudo ip netns list
sudo "$REPO_DIR/scripts/pi/verify_stack.sh"
```

Treat every log/output as potentially private. `pjsip show contacts` prints
softphone IP addresses; `at_proxy.log` logs AT commands/responses.

## ODU Dropbear / telnet issues

### Script says telnet login failed / cannot connect

- Confirm the Pi can reach the ODU management IP and TCP 23:
  `timeout 3 bash -c "</dev/tcp/<ODU_LAN_IP>/23" && echo open`.
- Confirm the ODU root password. Stock units use the factory password; if
  it was changed, pass it with `--password '<ODU_ROOT_PASSWORD>'` or
  `ODU_PASSWORD`. With `sudo`, environment variables may need
  `sudo ODU_PASSWORD='...' python3 ...` or the `--password` flag.
- Make sure another telnet client is not holding the session; close it and
  retry. The ODU telnet server may allow only one session at a time.
- Do not change APN/IMS or reboot the ODU to "fix" login.

### Download failed or SHA-256 mismatch

- The installer runs `curl -fsSL` **on the ODU** to fetch
  `https://raw.githubusercontent.com/Frozenxc/JioAF/main/devices/52140/dropbearmulti`,
  then verifies SHA-256
  `6e76f91ad0ee28757e3f220335a6ba48e270b9062adaf0084e4f3ab59c2ce916`.
  On failure it deletes `/persist/dropbearmulti.new` and exits non-zero.
- If `CURL_RC` is non-zero, the ODU lacks working DNS/internet/TLS for
  `raw.githubusercontent.com`. Resolve network egress/DNS for the ODU; do not
  alter IMS/APN or flash settings as a workaround.
- If `/persist/dropbearmulti` already exists with a different SHA-256, the
  script refuses to overwrite it. Inspect why it differs (older/different
  build, partial copy) and decide deliberately; do not force-overwrite
  blindly.
- Never bypass the hash check by editing `DROPBEAR_SHA256`.

### `RESULT: INCOMPLETE` after install

Check the status block printed by the script:

- `binary matches pinned hash: NO` — download/install did not complete or
  wrong binary is present.
- `init post_boot marker present: NO` — the block append failed; the script
  restored the backup if syntax failed.
- `init syntax valid: NO` — restore `/etc/init.post_boot.sh` from
  `/etc/init.post_boot.sh.bak-jodu52140-dropbear` before retrying (the
  script also does this automatically if the syntax check catches it).
- `SSH listener (22): NO` — Dropbear did not start. Check whether port 22
  is occupied by another daemon (`netstat -lnt` on the ODU), or start it
  manually with `/persist/dropbearmulti dropbear -p 22 -r
  /etc/dropbear/dropbear_rsa_host_key` only after confirming the host key
  exists. Do not reboot the ODU.
- `Telnet listener (23): NO` — the stock telnet daemon was stopped or
  disabled outside this procedure; this project never stops it.

To restore a modified init script intentionally: back up the current file,
then copy `/etc/init.post_boot.sh.bak-jodu52140-dropbear` back to
`/etc/init.post_boot.sh` (if the backup exists), validate with `sh -n`, and
remove `/persist/dropbearmulti` and `/etc/dropbear/` only if you also want to
remove SSH access. Never write to MTD/flash.

## AT proxy issues

### `ttyODU` missing or container exits with "PTY missing"

- `gsm-at-proxy.service` must be active and running
  `/usr/bin/python3 /opt/gsm-sip-bridge/at_proxy.py`.
- `at_proxy.py` creates `/opt/gsm-sip-bridge/ttyODU` as a symlink to
  `/dev/pts/N`. If it exits, the link may be missing; check
  `journalctl -u gsm-at-proxy -n 50 --no-pager` and
  `/opt/gsm-sip-bridge/logs/at_proxy.log`.
- The container needs the resolved PTY character device to exist at start.
  If `ttyODU` changed, re-run `sudo /opt/gsm-sip-bridge/start_container.sh`.

### `at_proxy.log` shows SSH errors or timeouts

- Example log: `ssh rc=255 ...` or `timeout`. Check from the Pi:
  `ssh root@<ODU_LAN_IP> "lux_atc 'ATI'"`. It should print modem info without
  hanging.
- Verify `askpass.sh` is executable (`700`), prints only the password line,
  and contains the current ODU root password. Test that it runs without
  displaying the secret: `sudo /opt/gsm-sip-bridge/askpass.sh >/dev/null &&
  echo helper-runs`.
- SSH uses `StrictHostKeyChecking=no` + `UserKnownHostsFile=/dev/null` in
  `at_proxy.py` because the ODU host key can change; this is acceptable only
  on a trusted LAN. It means SSH does not authenticate the ODU's host key
  cryptographically.
- `lux_atc` startup adds ~1 s; normal commands get a 4.5 s budget and
  `AT+CSIM=` gets 18 s. A slow/oversubscribed LAN or Wi-Fi hop can cause
  timeouts. Keep the Pi wired/prefer low latency to the ODU.
- `flock -x /var/lock/lux_atc.lock` serializes commands with other ODU
  users. Do not remove the lock or attach a persistent raw reader to modem
  AT devices; that steals replies from the ODU's own poller.
- `lux_atc` expects quoted hex for `AT+CSIM`; `at_proxy.py` normalizes
  `AT+CSIM=<len>,<hex>` to `AT+CSIM=<len>,"<hex>"`. If you modify the proxy,
  keep that normalization.

## SIM reader (`pcsc0`) and registration issues

### Web UI unreachable or login fails

- Web UI: `http://<PI_LAN_IP>:8080`; only LAN devices should reach it.
- The password is the value of `WEBUI_PASSWORD` in
  `/opt/gsm-sip-bridge/.env`. `container_entry.sh` in this repository does
  **not** print it to logs (older bundles did).
- `docker logs` should show the bridge listening; if the container is
  restarting, inspect why (`docker logs --tail 200 gsm-sip-bridge`).
- If `start_container.sh` exits on a hash mismatch, re-run
  `sudo "$REPO_DIR/scripts/pi/fetch_patched_binary.sh"`; do not set
  `SKIP_PATCHED_HASH_CHECK=1` unless you intentionally built your own binary.
- If port 8080 is occupied (`ss -lntup | grep ':8080'`), stop the unrelated
  service or choose a different port consistently; do not expose the Web UI
  publicly.

### `pcsc0` never becomes Healthy / no SIM reader inside the bridge

- Confirm the entrypoint loop is running:

  ```bash
  sudo docker top gsm-sip-bridge -eo pid,ppid,args | grep -E 'vowifi-usim-bridge|pcscd|gsm-sip-bridge|charon'
  ```

  Expected children of `supervise`: `pcscd --foreground`,
  `vowifi-sip-agent`, `vowifi-ims-agent --line 0`, `charon`, and (from the
  entrypoint loop) `vowifi-usim-bridge --modem /dev/ttyODU --vpcd-host
  127.0.0.1 --vpcd-port 15963`.
- The `pcsc_reader` line does not spawn `vowifi-usim-bridge` from
  `supervise`; `container_entry.sh` must keep the loop alive. The first
  attempts can fail while `pcscd` starts; the loop retries every second.
  If it is missing, check that `/container_entry.sh` is the mounted
  `deploy/container_entry.sh`.
- Confirm `vpcd.conf` is mounted:
  `sudo docker exec gsm-sip-bridge cat /etc/reader.conf.d/vpcd` should show
  `FRIENDLYNAME "Jio ODU SIM"`, `DEVICENAME /dev/null:0x3E5B`, and
  `libifdvpcd.so`. The custom reader name is required because `gsm-sip-bridge`
  and the virtual SIM bridge agree on that identity.
- Check `at_proxy.log` for `AT+CSIM=` entries. If they never appear, the
  container's `vowifi-usim-bridge` is not reaching `/dev/ttyODU` or the
  virtual PC/SC channel is not established.
- Verify the line uses `pcsc_reader = true` and `tunnel_engine = "strongswan"`
  (the SWU tunnel engine has no PC/SC support).

### Line stays unregistered / tunnel not up

- Confirm the `config.toml` values: `register_request_uri = "home-domain"`
  is required by Jio; `respond_on_client = true` is required for Jio;
  `imsi_override` must match the SIM IMSI; `mcc = "405"` and `mnc` must match
  your IMSI's network code. A wrong MNC builds the wrong ePDG FQDN/IMS realm.
- Verify the ODU itself has working data connectivity and the USIM is
  provisioned for VoWiFi. Do not modify the ODU's APN/IMS settings.
- Check the Pi's outbound network allows IKEv2 (UDP 500/4500) and ESP. A
  firewall/VPN that blocks IPsec will prevent the ePDG tunnel even if Web UI
  loads.
- Check `msisdn` format: verified format is digits only with country code
  (`919XXXXXXXXX`, no `+`).
- Check registration logs in `docker logs gsm-sip-bridge`; redact
  identifiers before sharing. If you enable temporary `RUST_LOG` tracing in
  `.env`, remember to remove it and recreate the container afterwards.

## Outbound call fails at answer time: 487 / 14018

### Symptom

The mobile phone rings (or call setup starts), then the call drops when it
would be answered. Bridge logs show `487 Request Terminated` and/or
`14018` ("invalid SDP offer or answer"). No audio path is established.

### Root cause

Jio sends a reliable `183 Session Progress` with `Require: timer,100rel`
and, during call setup, one or more in-dialog `UPDATE` requests carrying an
SDP offer. Upstream `gsm-sip-bridge` 8.29.0 declined an `UPDATE` for an
outbound call still being set up with `405 Method Not Allowed`. Jio then
aborted the INVITE with `487`. In addition, sending only the minimal INVITE
header set (or only `icsi` + `preferred-identity`) did not produce the
working flow on this line; the full four-header set below is required.

### Fix checklist (all must be true)

1. `config.toml` contains exactly:

   ```toml
   originating_headers = ["icsi", "preferred-identity", "supported", "allow"]
   ```

   Verify without dumping secrets:

   ```bash
   sudo docker exec gsm-sip-bridge grep -n 'originating_headers' /etc/gsm-sip-bridge/config.toml
   ```

2. `/opt/gsm-sip-bridge/patched/gsm-sip-bridge` exists with SHA-256
   `9a84f1dc19e20c8e7a5785fa3dee596b54b78976a9de474ea04711dc297e7b45`
   (install/refresh with `sudo "$REPO_DIR/scripts/pi/fetch_patched_binary.sh"`).
3. The running container actually mounts it over
   `/usr/local/bin/gsm-sip-bridge`:

   ```bash
   sudo docker inspect gsm-sip-bridge --format '{{range .Mounts}}{{.Source}} -> {{.Destination}}{{"\n"}}{{end}}'
   ```

   Look for `/opt/gsm-sip-bridge/patched/gsm-sip-bridge ->
   /usr/local/bin/gsm-sip-bridge`. If absent, you started the bridge before
   installing the patched binary, or are using an old `start_container.sh`
   that lacks the mount. Re-run `sudo /opt/gsm-sip-bridge/start_container.sh`
   (which recreates the container gracefully).
4. If you changed `config.toml`, recreate the container so it reads the new
   config: `sudo /opt/gsm-sip-bridge/start_container.sh`. A plain
   `docker restart` also rereads the bind-mounted config, but recreating is
   the tested path.
5. The dialplan normalizes `+91`/`91` to the 10-digit national number.
   A leading `+` in the Jio Request-URI previously drew a `487`; dial a
   10-digit Indian number, or `+91XXXXXXXXXX`/`91XXXXXXXXXX` through
   `extensions.conf`.

### What a fixed outbound call looks like in the logs

Verify with a test call (never publish the called number):

- Bridge sends INVITE with the four header groups; Jio replies reliable
  `183 Session Progress` with `Require: timer,100rel` and `RSeq: 1`.
- Bridge sends `PRACK`; Jio responds `200 OK`.
- Jio sends setup `UPDATE` with SDP (the reference test saw two). The
  patched bridge replies `200 OK` with SDP and
  `Session-Expires: 1800;refresher=uac`.
- Jio sends final `200 OK` to the INVITE; bridge sends `ACK`.
- Media bridges both ways (reference test verdict `both-ways`, non-zero RTP
  counters from both sides), and PBX sends `BYE` on hangup.

If you see setup `UPDATE` -> `405` from the bridge, the patched binary is
not the one running. If you see `183`/PRACK but no setup `UPDATE` and still
fail, verify the four `originating_headers` are actually loaded. Do not
"fix" this by disabling PRACK/100rel or changing ODU modem/NET settings.

## No audio or one-way audio

- Confirm the mobile side answered and the bridge logged bridged media in
  both directions; check Asterisk PJSIP contacts and RTP.
- In `asterisk/pjsip.conf`, keep `direct_media=no`, `rtp_symmetric=yes`,
  `rewrite_contact=yes`, `force_rport=yes` for both endpoints so media stays
  anchored through Asterisk and the bridge.
- Use a softphone on the same LAN as the Pi; avoid VPNs, carrier-grade NAT,
  or multiple NAT layers between softphone and Pi. SIP/RTP ports are not
  exposed to the internet by this design.
- Make sure the Pi host firewall (if enabled) permits UDP 5060 and RTP
  ports 10000–20000 on the LAN, and the bridge can pass ESP/IKEv2 to Jio.
- Check codec negotiation: the templates allow `ulaw,alaw,g722`; enable one
  of these in the softphone (G.722 preferred). Avoid codecs the carrier does
  not offer.
- Remember: context `from-bridge` always dials extension `1001`; if your
  softphone registers a different username, edit `extensions.conf`,
  `pjsip.conf`, and `[bridge].sip_destination`.

## Asterisk container issues

- `start_asterisk.sh` says a config is missing: create
  `/opt/gsm-sip-bridge/asterisk/pjsip.conf` from the `.example` template.
- Asterisk logs "Permission denied" reading `/etc/asterisk/pjsip.conf`:
  ensure the host file is mode `644` (Asterisk drops privileges inside its
  container). Keep it private by keeping the Pi on a trusted LAN.
- Image build fails: run the build manually to see full output:

  ```bash
  sudo docker build -t local/asterisk-pbx:22 /opt/gsm-sip-bridge/asterisk
  ```

  Typical causes: no DNS/internet for the pinned GitHub release asset,
  missing `ca-certificates` inside build (installed by the Dockerfile), or
  insufficient disk space.
- `pjsip show endpoints` shows endpoints but `gsmbridge` never registers:
  ensure the bridge container is running with host network and that
  `PBX_TRUNK_PASSWORD` matches `[gsmbridge]` in `pjsip.conf`. Restart the
  bridge via `start_container.sh` after changing either; recreate Asterisk
  container via `start_asterisk.sh` after changing `pjsip.conf`.
- Softphone won't register: verify UDP 5060 is listening on Asterisk
  (`sudo ss -lunp | grep ':5060'`), the username/password match `[1001]`,
  and no host firewall blocks it. `docker exec asterisk asterisk -rx
  'pjsip set logger on'` (temporarily) plus `docker logs -f asterisk` can
  show REGISTER attempts, but logs will contain IPs and auth details —
  don't share raw output.

## Optional SMS API issues

- `start_sms_api.sh` exits "Set SMS_API_KEY": put a long random (32+ chars)
  value in `.env`, not starting with `CHANGE_ME`.
- `401 {"error":"unauthorized"}`: send `Authorization: Bearer <SMS_API_KEY>`
  or `X-API-Key`.
- `bridge_unavailable` / "bridge login failed": verify `WEBUI_PASSWORD` in
  `.env` matches the Web UI, the `gsm-sip-bridge` container is healthy, and
  `BRIDGE_WEBUI_URL=http://127.0.0.1:8080`, `BRIDGE_LINE_ID=pcsc0`.
- `to_required`: send a `to` field or configure `SMS_API_DEFAULT_TO`.
- Port 8090 conflict: change `SMS_API_PORT` or stop the other service; the
  container uses host networking.
- The service returns the bridge's acceptance response; **handset delivery
  was not confirmed end-to-end in the reference test**. Check bridge SMS
  logs/Web UI Outbox and test with an approved recipient before relying on
  it. Keep the API LAN/localhost-only; it has no TLS.

## Pi reboot or PTY drift

On reboot, `at_proxy.py` creates a new `/dev/pts/N`; a container auto-
restarted by Docker can still point at the old PTY. Run:

```bash
sudo systemctl status gsm-at-proxy --no-pager
readlink -f /opt/gsm-sip-bridge/ttyODU
sudo "$REPO_DIR/scripts/pi/verify_stack.sh"
```

If the bridge is unhealthy or `ttyODU`/mounts look wrong, recreate the
container with `sudo /opt/gsm-sip-bridge/start_container.sh`. If core
modules are missing, load them with `sudo modprobe xfrm_user xfrm_interface`.

## Safe rollback

Only do this when you intentionally want to stop the service; it is not a
troubleshooting step for a live system someone depends on.

```bash
sudo docker rm -f sms-api 2>/dev/null || true          # optional SMS API
sudo docker stop -t 30 gsm-sip-bridge                  # de-registers IMS first
sudo docker stop asterisk
sudo systemctl disable --now gsm-at-proxy.service
```

The ODU changes are limited to Dropbear; leave them in place if you may
reinstall. If removing them, follow the undo notes in
[`odu-guide.md`](odu-guide.md#undo-advanced-optional) and the stop/update
commands in [`manual-install.md`](manual-install.md#11-reboot--update-notes),
and never flash/erase MTD or reboot the ODU to "clean up".
