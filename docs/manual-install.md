# Installation — quick command checklist

> [!CAUTION]
> 🔴 **Educational and self-hosted experimentation use only** — not affiliated
> with Jio or any vendor. See the full
> [disclaimer](start-here.md#educational-purpose-disclaimer). Keep a working
> primary phone; VoIP setups may not support emergency calls.

This page is a condensed checklist for people who already know their way
around Linux. **Beginners should use [`start-here.md`](start-here.md)** and
the two step-by-step device guides instead:

- [`pi-guide.md`](pi-guide.md) — Raspberry Pi, two chapters;
- [`odu-guide.md`](odu-guide.md) — JODU52140 ODU.

The commands below assume the repository is cloned at
`~/jodu52140-vowifi-sip-bridge`, the runtime directory is
`/opt/gsm-sip-bridge`, the ODU is at `192.168.225.1`, and the Pi's LAN IP is
`192.168.1.50`. Replace those values with your own.

> **Safety:** do not reboot or flash the ODU, do not write to MTD, and do not
> change APN/IMS/modem settings. The only ODU writes are the documented
> Dropbear binary and a backed-up init start block.

## 1. Prepare the Pi

```bash
# 64-bit Raspberry Pi OS / Debian; install prerequisites
sudo apt-get update
sudo apt-get upgrade -y
sudo apt-get install -y git curl ca-certificates python3 openssh-client iproute2 kmod tar gzip coreutils
curl -fsSL https://get.docker.com -o /tmp/get-docker.sh
sudo sh /tmp/get-docker.sh
rm -f /tmp/get-docker.sh
sudo systemctl enable --now docker

# project
cd ~
git clone https://github.com/sandip-bhadoriya/jodu52140-vowifi-sip-bridge.git
cd ~/jodu52140-vowifi-sip-bridge

# read-only host/network check
sudo ./scripts/pi/preflight.sh
```

Expected: `0 failure(s)`. ODU port 22 and XFRM-module warnings are expected
before their setup steps.

## 2. Prepare the ODU (commands run on the Pi)

```bash
cd ~/jodu52140-vowifi-sip-bridge

# read-only status
sudo python3 scripts/odu/install_dropbear_52140.py --status

# install Dropbear on 22, keep telnet 23, no reboot
sudo python3 scripts/odu/install_dropbear_52140.py
# custom address/password:
# sudo python3 scripts/odu/install_dropbear_52140.py --host <ODU_IP> --password '<ODU_PASSWORD>'

# must end with: RESULT: OK
sudo python3 scripts/odu/install_dropbear_52140.py --status
```

Optional read-only checks from the Pi:

```bash
ssh root@192.168.225.1 "lux_atc 'AT+QCFG=\"ims\"'"   # expect +QCFG: "ims",2,0
ssh root@192.168.225.1 "lux_atc 'AT+CIMI'"          # IMSI
ssh root@192.168.225.1 "lux_atc 'AT+CGSN'"          # IMEI
```

## 3. Stage the runtime bundle

```bash
sudo install -d -m 755 /opt/gsm-sip-bridge
sudo cp -a ~/jodu52140-vowifi-sip-bridge/deploy/. /opt/gsm-sip-bridge/
sudo chmod 755 /opt/gsm-sip-bridge/at_proxy.py \
    /opt/gsm-sip-bridge/start_container.sh \
    /opt/gsm-sip-bridge/start_asterisk.sh \
    /opt/gsm-sip-bridge/start_sms_api.sh \
    /opt/gsm-sip-bridge/container_entry.sh
```

## 4. Create the private configuration

### Option A — guided setup

```bash
sudo python3 ~/jodu52140-vowifi-sip-bridge/scripts/pi/setup_config.py
```

It prompts for the Pi IP/subnet, ODU IP/password, IMSI, IMEI, own number,
MCC/MNC; generates random secrets; writes `.env`, `askpass.sh`,
`config.toml`, `asterisk/pjsip.conf`, and `proxy.env` with correct modes;
backs up existing files; and prints the Web UI and softphone passwords once.

### Option B — manual

```bash
cd /opt/gsm-sip-bridge
sudo cp .env.example .env
sudo cp askpass.sh.example askpass.sh
sudo cp config.toml.example config.toml
sudo cp asterisk/pjsip.conf.example asterisk/pjsip.conf
sudo chmod 600 .env config.toml
sudo chmod 700 askpass.sh
sudo chmod 644 asterisk/pjsip.conf
sudo sh -c 'printf "ODU_HOST=%s\n" "192.168.225.1" > /opt/gsm-sip-bridge/proxy.env'
sudo chmod 600 /opt/gsm-sip-bridge/proxy.env
```

Edit the four files (see [`configuration.md`](configuration.md)):

- `.env`: `PBX_TRUNK_PASSWORD`, `WEBUI_PASSWORD`, `PHONE_PASSWORD`, optional
  `SMS_API_KEY`;
- `askpass.sh`: the ODU root password;
- `config.toml`: IMSI, IMEI, MSISDN (digits with country code, no `+`), MNC;
  keep `mcc = "405"` for India and keep
  `originating_headers = ["icsi", "preferred-identity", "supported", "allow"]`;
- `asterisk/pjsip.conf`: LAN subnet, Pi LAN IP (two places), and the phone
  and trunk passwords matching `.env`.

## 5. Start the host helper and modules

```bash
sudo cp ~/jodu52140-vowifi-sip-bridge/deploy/gsm-at-proxy.service /etc/systemd/system/gsm-at-proxy.service
sudo systemctl daemon-reload
sudo systemctl enable --now gsm-at-proxy.service
sudo systemctl status gsm-at-proxy.service --no-pager
ls -l /opt/gsm-sip-bridge/ttyODU
sudo tail -n 5 /opt/gsm-sip-bridge/logs/at_proxy.log   # expect "proxy ready"

sudo cp ~/jodu52140-vowifi-sip-bridge/deploy/xfrm.conf /etc/modules-load.d/gsm-sip-bridge-xfrm.conf
sudo modprobe xfrm_user xfrm_interface
lsmod | grep -E '^xfrm_(user|interface)'
```

## 6. Start Asterisk

```bash
cd /opt/gsm-sip-bridge
sudo ./start_asterisk.sh
sudo docker ps --filter name=asterisk
sudo docker exec asterisk asterisk -rx 'pjsip show endpoints'   # 1001, gsmbridge
```

## 7. Install the patched bridge binary

```bash
sudo ~/jodu52140-vowifi-sip-bridge/scripts/pi/fetch_patched_binary.sh
# expected SHA-256: 9a84f1dc19e20c8e7a5785fa3dee596b54b78976a9de474ea04711dc297e7b45
```

## 8. Start the bridge

```bash
cd /opt/gsm-sip-bridge
sudo ./start_container.sh
sudo docker ps --filter name=gsm-sip-bridge     # wait for (healthy)
sudo ~/jodu52140-vowifi-sip-bridge/scripts/pi/verify_stack.sh
```

Expected: `Verification complete: 0 failure(s)` (a warning that no softphone
is registered yet is normal).

## 9. Web UI and softphone

- Web UI: `http://192.168.1.50:8080` → password from `.env` →
  `pcsc0` **Healthy**, **registered**, Tunnel/IPsec/Gm/Uplink up, PBX
  registered.
- Softphone: server `192.168.1.50`, port `5060`, UDP, user `1001`, password
  `PHONE_PASSWORD` from `.env`.
- Confirm the contact:

  ```bash
  sudo docker exec asterisk asterisk -rx 'pjsip show contacts'
  ```

- Test an outbound call to a number you control. A successful call shows
  reliable `183`/PRACK, setup `UPDATE` answered `200 OK` + SDP, final
  `200 OK`/ACK, two-way media, and a clean `BYE`.

## 10. Optional SMS API

```bash
cd /opt/gsm-sip-bridge
sudo ./start_sms_api.sh
curl -sS http://127.0.0.1:8090/health
# POST /sms with Authorization: Bearer <SMS_API_KEY>
```

Never expose `8080` or `8090` to the internet. Handset delivery was not
independently verified in the reference build; confirm it yourself.

## 11. Reboot / update notes

After a Pi reboot, check the PTY and stack:

```bash
systemctl status gsm-at-proxy --no-pager
readlink -f /opt/gsm-sip-bridge/ttyODU
sudo ~/jodu52140-vowifi-sip-bridge/scripts/pi/verify_stack.sh
```

If the bridge is unhealthy or the device changed, recreate the container with
`cd /opt/gsm-sip-bridge && sudo ./start_container.sh`. Avoid rebooting the
ODU; its Dropbear start block was not exercised with a reboot.

Stop services:

```bash
sudo docker rm -f sms-api 2>/dev/null || true
sudo docker stop -t 30 gsm-sip-bridge
sudo docker stop asterisk
sudo systemctl disable --now gsm-at-proxy.service
```

Update the project: `git pull`, review the diff, copy `deploy/.` over
`/opt/gsm-sip-bridge/` (this does not overwrite your private files), then
recreate the affected containers. Do not overwrite `.env`, `askpass.sh`,
`config.toml`, `proxy.env`, or `asterisk/pjsip.conf` with repository files.

Full explanations, screenshots, and recovery steps:
[`start-here.md`](start-here.md), [`pi-guide.md`](pi-guide.md),
[`odu-guide.md`](odu-guide.md), and [`troubleshooting.md`](troubleshooting.md).
