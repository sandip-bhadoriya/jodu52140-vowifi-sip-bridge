# Raspberry Pi guide — step by step

> [!CAUTION]
> 🔴 **Educational and self-hosted experimentation use only** — not affiliated
> with Jio or any vendor. See the full
> [disclaimer](start-here.md#educational-purpose-disclaimer). Keep a working
> primary phone; VoIP setups may not support emergency calls.

This guide sets up everything on the **Raspberry Pi**. It has two chapters:

1. **Chapter 1 — Get the Pi ready.** Do this first, starting from a blank
   microSD card.
2. **Chapter 2 — Configure and start the bridge.** Do this **after** you finish
   the [ODU guide](odu-guide.md), because it needs the ODU SSH helper.

> **Before you begin:** read [`start-here.md`](start-here.md) and
> [`terminal-basics.md`](terminal-basics.md). The commands below are typed on
> the Pi (directly or over SSH). When a password prompt appears, nothing is
> shown while you type — that is normal.

---

## Chapter 1: Get the Pi ready

### Step 1.1: Check what you have

You need:

- a **Raspberry Pi 4 or Pi 5** (2 GB RAM minimum, 4 GB recommended);
- a microSD card, **16 GB minimum** (32 GB recommended) and a card reader;
- the official Pi power supply;
- an Ethernet cable or Wi-Fi details for your network;
- a PC/laptop with internet access.

> **64-bit is required.** The 32-bit (armhf) Raspberry Pi OS will **not**
> work with the bridge software. If you are unsure, the preflight check in
> Step 1.6 will tell you.

### Step 1.2: Install Raspberry Pi OS (64-bit)

Do this on your PC/laptop:

1. Download and install **Raspberry Pi Imager** from
   <https://www.raspberrypi.com/software/>.
2. Open Imager and choose:
   - **Raspberry Pi Device:** your Pi model (Pi 4 or Pi 5).
   - **Choose OS:** **Raspberry Pi OS (64-bit)**. The desktop version is
     easiest for beginners; the Lite version also works if you will only use
     SSH.
   - **Choose Storage:** your microSD card.
3. Click the settings/gear button (or **Edit Settings**):
   - **Hostname:** for example `jio-pi`.
   - **Username and password:** write these down. You will use them to log in
     to the Pi.
   - **Wireless LAN:** enter your Wi-Fi name and password (skip this if you
     will use an Ethernet cable).
   - **Services tab:** enable **SSH** with **password authentication**.
   - Save the settings.
4. Click **Write** and wait for it to finish. Put the card in the Pi, connect
   power (and Ethernet if you are using it), and wait 1–2 minutes for the
   first boot.

> If Imager asks you to apply the settings when writing, confirm. Do not skip
> enabling SSH if you want to connect from another computer.

### Step 1.3: Open a terminal on the Pi

Choose one of these:

- **Pi with monitor and keyboard:** log in on the desktop, then open
  **Terminal** from the application menu (or the terminal icon on the taskbar).
- **From your Windows PC:** open **PowerShell** (press `Win`, type
  `PowerShell`, press Enter), then run:
  ```powershell
  ssh pi@192.168.1.50
  ```
  Replace `pi` with the username you set in Imager, and replace
  `192.168.1.50` with your Pi's real address. The first time it asks
  `Are you sure you want to continue connecting?` — type `yes` and press
  Enter. Then enter the Pi password (hidden while typing).
- **From macOS or Linux:** open Terminal and run the same `ssh` command.

**How do I find the Pi's address?** If you have a monitor on the Pi, run
`hostname -I` in a terminal; the first address is the Pi's LAN IP. Otherwise
look in your router's admin page under connected devices, using the hostname
you set (`jio-pi`) or the Pi's MAC address. Examples in this guide use
`192.168.1.50` — always replace it with **your** Pi's address.

When you are connected, your prompt looks like:

```text
pi@jio-pi:~ $
```

### Step 1.4: Update the Pi and install required software

Copy and paste this whole block into the Pi terminal, then press Enter. Some
steps take several minutes. If `sudo` asks for a password, type the Pi
password (nothing appears) and press Enter.

```bash
sudo apt-get update
sudo apt-get upgrade -y
sudo apt-get install -y git curl ca-certificates python3 openssh-client iproute2 kmod tar gzip coreutils
```

Now install Docker using Docker's official convenience script:

```bash
curl -fsSL https://get.docker.com -o /tmp/get-docker.sh
sudo sh /tmp/get-docker.sh
rm -f /tmp/get-docker.sh
sudo systemctl enable --now docker
```

> If the download fails with `Could not resolve host`, the Pi has no internet
> or DNS. Fix the network and run the three Docker commands again. Always use
> `sudo docker ...` as shown in this guide.

**Checkpoint — run these checks:**

```bash
uname -m
docker --version
sudo docker info >/dev/null && echo "Docker is ready"
```

You should see:

- `aarch64` from `uname -m` (if it says `armv7l`, you installed 32-bit — go
  back to Step 1.2 and reinstall the 64-bit OS);
- a Docker version line;
- `Docker is ready`.

### Step 1.5: Download this project

Still on the Pi:

```bash
cd ~
git clone https://github.com/sandip-bhadoriya/jodu52140-vowifi-sip-bridge.git
cd ~/jodu52140-vowifi-sip-bridge
ls
```

You should see the project files, including `README.md`, `deploy`, `docs`,
and `scripts`. If `git clone` fails because the repository is private or asks
for a password, download the ZIP from GitHub (**Code → Download ZIP**), copy
it to the Pi, and unzip it; the rest of the guide assumes the folder is
`~/jodu52140-vowifi-sip-bridge`.

### Step 1.6: Run the preflight check

```bash
cd ~/jodu52140-vowifi-sip-bridge
sudo ./scripts/pi/preflight.sh
```

This script is **read-only**; it only inspects the Pi and checks whether the
ODU's ports answer. Read the summary at the end:

- Every line starting with `[ OK ]` is good.
- `[WARN]` lines are usually fine at this stage. It is normal to see a
  warning that ODU port **22** is not reachable yet (the ODU guide adds SSH)
  and that the XFRM modules are not available yet (we load them in Chapter 2).
- Any `[FAIL]` line must be fixed before continuing. The summary must say
  `0 failure(s)`.

If the ODU does not use the factory address `192.168.225.1`, tell the script
your ODU's address:

```bash
sudo ODU_HOST=192.168.225.1 ./scripts/pi/preflight.sh
```

Replace `192.168.225.1` with your ODU's real address.

If the check says ODU port **23** is not reachable, the Pi cannot see the ODU
on the network. Check that the Pi is connected to the ODU's LAN/Wi-Fi and
that the ODU is powered on. Do not continue until this works.

> **Pi Chapter 1 is finished.** Now follow the
> [ODU guide](odu-guide.md) to add the SSH helper on the ODU. When the ODU
> guide says to continue, come back to **Chapter 2** below.

---

## Chapter 2: Configure and start the bridge

**Before starting:** the ODU guide is complete and its final status check
ended with `RESULT: OK`. Your Pi can reach the ODU and SSH into it.

### Step 2.1: Stage the runtime files

Copy the runtime bundle from the repository to `/opt/gsm-sip-bridge`. This is
where the bridge and its private configuration will live.

```bash
sudo install -d -m 755 /opt/gsm-sip-bridge
sudo cp -a ~/jodu52140-vowifi-sip-bridge/deploy/. /opt/gsm-sip-bridge/
sudo chmod 755 /opt/gsm-sip-bridge/at_proxy.py \
    /opt/gsm-sip-bridge/start_container.sh \
    /opt/gsm-sip-bridge/start_asterisk.sh \
    /opt/gsm-sip-bridge/start_sms_api.sh \
    /opt/gsm-sip-bridge/container_entry.sh
ls /opt/gsm-sip-bridge
```

You should see files such as `.env.example`, `askpass.sh.example`,
`config.toml.example`, `at_proxy.py`, `asterisk`, `patched`, `sms-api`,
`start_container.sh`, `start_asterisk.sh`, `vpcd.conf`, and `xfrm.conf`. The
files ending in `.example` are templates; the next steps create the real
private files from them.

### Step 2.2: Collect your personal values

You need a few values that are specific to your SIM and network. Keep them on
the Pi and never post them online.

| Value | Format | Where to get it |
|---|---|---|
| **IMSI** | 14–15 digits | Run the first SSH command below; it prints the 15-digit IMSI. |
| **IMEI** | 15 digits | Run the second SSH command below; it prints the 15-digit IMEI. |
| **Your own Jio number** | Country code + number, digits only, no `+` (for India, `91` followed by your 10-digit number) | MyJio app, phone Settings → About phone → SIM status, or your Jio welcome message. |
| **MNC** | 2–3 digits | India's MCC is `405`. For Jio India the MNC is normally the next **3 digits** after `405` in your IMSI (digits 4–6). If you are unsure, the guided setup in Step 2.3 suggests it. |
| **Pi LAN IP** | e.g. `192.168.1.50` | Run `hostname -I` or `ip -4 addr show` on the Pi. |
| **LAN subnet** | e.g. `192.168.1.0/24` | Run `ip -4 -o addr show scope global` on the Pi and read the `/24` (or similar) after your IP. |
| **ODU root password** | — | Stock factory default `oelinux123`; use your new one if you changed it. |

Read the SIM/modem values (read-only commands, run on the Pi):

```bash
ssh root@192.168.225.1 "lux_atc 'AT+CIMI'"
ssh root@192.168.225.1 "lux_atc 'AT+CGSN'"
```

Enter the ODU root password when asked. The output may contain the command
echo and extra lines; find the 15-digit number. If your ODU uses a different
address, replace `192.168.225.1`.

Find the Pi's network details:

```bash
hostname -I
ip -4 -o addr show scope global
```

- `hostname -I` prints the Pi's LAN IP first (for example `192.168.1.50`).
- The `ip` line looks like `2: eth0 inet 192.168.1.50/24 ...`; the matching
  subnet is `192.168.1.0/24` (replace the host part with `0`).

> **Privacy:** these values identify your SIM and line. The next step stores
> them in root-only files on the Pi. Never share them in chat, screenshots,
> or issues.

### Step 2.3: Create the private config files

Choose **one** of the two options below. Option A is recommended for
beginners; Option B lets you edit each file by hand.

#### Option A — Guided setup (recommended)

```bash
sudo python3 ~/jodu52140-vowifi-sip-bridge/scripts/pi/setup_config.py
```

The script asks a few questions in order. Password and SIM/modem inputs are
hidden while you type.

| Prompt | What to enter |
|---|---|
| Pi LAN IP address | Press Enter to accept the detected Pi IP, or type it (e.g. `192.168.1.50`). |
| LAN subnet in CIDR form | Press Enter to accept the detected subnet, or type it (e.g. `192.168.1.0/24`). |
| ODU LAN IP address | Press Enter for the factory default `192.168.225.1`, or type your ODU's address. |
| ODU root password | Press Enter for the stock factory default, or type your new ODU password (hidden). |
| IMSI | The 15-digit IMSI (hidden). |
| IMEI | The 15-digit IMEI (hidden). |
| Your own Jio mobile number | Digits with country code, e.g. `919XXXXXXXXX`. A bare 10-digit Indian number gets `91` added automatically. |
| MCC | Press Enter for `405` (India). |
| MNC | Press Enter to accept the value derived from your IMSI, or type the 2–3 digit MNC. |
| Write configuration files now? | Press Enter for Yes. |

The script generates four strong random passwords (SIP trunk, Web UI,
softphone, SMS API), fills the templates, sets private file permissions, and
backs up any files it replaces. The ones you need for logging in and for the
softphone are printed once at the end:

```text
Web UI  : http://192.168.1.50:8080
          password: <generated Web UI password>
Softphone (SIP account):
          username / extension: 1001
          password: <generated softphone password>
          server / proxy: 192.168.1.50
          port: 5060   transport: UDP
```

**Save those two passwords in a password manager now.** If you lose them,
you can view them again on the Pi with:

```bash
sudo grep -E '^(WEBUI_PASSWORD|PHONE_PASSWORD)=' /opt/gsm-sip-bridge/.env
```

> Do not share the terminal output or the files in `/opt/gsm-sip-bridge`.

Now skip to **Step 2.4**.

#### Option B — Manual editing (nano)

If you prefer to see exactly what goes into each file, do this instead of
Option A.

1. Copy the templates to their real names and set safe permissions:

   ```bash
   cd /opt/gsm-sip-bridge
   sudo cp .env.example .env
   sudo cp askpass.sh.example askpass.sh
   sudo cp config.toml.example config.toml
   sudo cp asterisk/pjsip.conf.example asterisk/pjsip.conf
   sudo chmod 600 .env config.toml
   sudo chmod 700 askpass.sh
   sudo chmod 644 asterisk/pjsip.conf
   ```

   The permissions matter: `.env` and `config.toml` are root-only;
   `askpass.sh` must be executable; `asterisk/pjsip.conf` must be readable by
   the Asterisk program inside its container.

2. Generate four random passwords (run this four times and note each result —
   the fourth is only needed if you plan to use the optional SMS API):

   ```bash
   python3 -c 'import secrets; print(secrets.token_urlsafe(24))'
   ```

3. Record your ODU address for the proxy helper (use your ODU's address if it
   is not the factory default):

   ```bash
   sudo sh -c 'printf "ODU_HOST=%s\n" "192.168.225.1" > /opt/gsm-sip-bridge/proxy.env'
   sudo chmod 600 /opt/gsm-sip-bridge/proxy.env
   ```

4. Edit `.env`:

   ```bash
   sudo nano /opt/gsm-sip-bridge/.env
   ```

   Replace only these values (save with `Ctrl+O`, Enter, then exit with
   `Ctrl+X`):

   - `PBX_TRUNK_PASSWORD=CHANGE_ME_TRUNK_PASSWORD` → first generated password
     (internal password between the bridge and Asterisk);
   - `WEBUI_PASSWORD=CHANGE_ME_WEBUI_PASSWORD` → second generated password
     (Web UI login);
   - `PHONE_PASSWORD=CHANGE_ME_PHONE_PASSWORD` → third generated password
     (softphone extension `1001`);
   - `SMS_API_KEY=CHANGE_ME_SMS_API_KEY` → fourth generated password if you
     plan to use the optional SMS API, otherwise leave it unchanged.
   - Leave `BRIDGE_WEBUI_URL`, `BRIDGE_LINE_ID`, ports, and comment lines as
     they are. Leave `RUST_LOG` commented out.

5. Edit `askpass.sh`:

   ```bash
   sudo nano /opt/gsm-sip-bridge/askpass.sh
   ```

   Replace `CHANGE_ME_ODU_PASSWORD` inside the quotes with your ODU root
   password. Keep the `#!/bin/sh` line, the `echo '...'` line, and the single
   quotes. If the password contains a single quote, see
   [`configuration.md`](configuration.md#askpasssh).

6. Edit `config.toml`:

   ```bash
   sudo nano /opt/gsm-sip-bridge/config.toml
   ```

   Replace only these placeholders:

   - `imsi_override = "YOUR_IMSI"` → your 15-digit IMSI;
   - `imei_override = "YOUR_IMEI"` → your 15-digit IMEI;
   - `msisdn = "YOUR_MSISDN_WITH_COUNTRY_CODE"` → your number with country
     code and no `+`, e.g. `919XXXXXXXXX`;
   - `mnc = "YOUR_MNC"` → your 2–3 digit MNC (keep `mcc = "405"` for India).

   **Do not change** `originating_headers = ["icsi", "preferred-identity", "supported", "allow"]`,
   `pcsc_reader = true`, `tunnel_engine = "strongswan"`,
   `register_request_uri = "home-domain"`, `respond_on_client = true`,
   `sms_delivery_report = true`, `[outbound] enabled = true`, or the
   `env:...` password references.

7. Edit `asterisk/pjsip.conf`:

   ```bash
   sudo nano /opt/gsm-sip-bridge/asterisk/pjsip.conf
   ```

   Replace:

   - `local_net=YOUR_LAN_SUBNET` → your LAN subnet, e.g. `192.168.1.0/24`;
   - `external_media_address=YOUR_PI_LAN_IP` → your Pi's LAN IP;
   - `external_signaling_address=YOUR_PI_LAN_IP` → your Pi's LAN IP;
   - under the `[1001]` auth section,
     `password=CHANGE_ME_PHONE_PASSWORD` → the **same** value as
     `PHONE_PASSWORD` in `.env`;
   - under the `[gsmbridge]` auth section,
     `password=CHANGE_ME_TRUNK_PASSWORD` → the **same** value as
     `PBX_TRUNK_PASSWORD` in `.env`.

   Keep the section names `[1001]` and `[gsmbridge]` and the existing
   `direct_media=no`, `rewrite_contact=yes`, `rtp_symmetric=yes`, and
   `force_rport=yes` lines.

8. Confirm that no placeholder you were supposed to replace is left:

   ```bash
   sudo grep -nE 'CHANGE_ME_(TRUNK_PASSWORD|WEBUI_PASSWORD|PHONE_PASSWORD|ODU_PASSWORD)|YOUR_(IMSI|IMEI|MSISDN_WITH_COUNTRY_CODE|MNC|LAN_SUBNET|PI_LAN_IP)' \
     /opt/gsm-sip-bridge/.env /opt/gsm-sip-bridge/askpass.sh \
     /opt/gsm-sip-bridge/config.toml /opt/gsm-sip-bridge/asterisk/pjsip.conf
   ```

   No output means all required placeholders were replaced. (A remaining
   `CHANGE_ME_SMS_API_KEY` is fine only if you are not using the SMS API.)

More detail about every option is in
[`configuration.md`](configuration.md).

### Step 2.4: Start the AT proxy service

This small background service lets the bridge talk to the ODU's SIM commands
over SSH. It also creates `/opt/gsm-sip-bridge/ttyODU`, a virtual device the
bridge container uses.

```bash
sudo cp ~/jodu52140-vowifi-sip-bridge/deploy/gsm-at-proxy.service /etc/systemd/system/gsm-at-proxy.service
sudo systemctl daemon-reload
sudo systemctl enable --now gsm-at-proxy.service
sudo systemctl status gsm-at-proxy.service --no-pager
```

Expected: the status shows `Active: active (running)` in green. If it shows a
pager, press `q` to return to the prompt.

Check the virtual device and the log:

```bash
ls -l /opt/gsm-sip-bridge/ttyODU
sudo tail -n 5 /opt/gsm-sip-bridge/logs/at_proxy.log
```

Expected:

- `ttyODU` is a symlink pointing to something like `/dev/pts/3`;
- the log contains a line with `proxy ready` and `ODU=root@<your ODU IP>`.

> `at_proxy.log` records AT commands and responses, which can include SIM
> identifiers. Treat it as private.

If the service is not active, check its recent messages:

```bash
journalctl -u gsm-at-proxy -n 30 --no-pager
```

The most common cause is that the ODU SSH helper is not working; repeat the
verification in the [ODU guide](odu-guide.md#step-o3-verify-the-odu-yourself).

### Step 2.5: Load the kernel modules

VoWiFi uses IPsec-style networking features. Load the modules now and make
the Pi load them at every boot:

```bash
sudo cp ~/jodu52140-vowifi-sip-bridge/deploy/xfrm.conf /etc/modules-load.d/gsm-sip-bridge-xfrm.conf
sudo modprobe xfrm_user xfrm_interface
lsmod | grep -E '^xfrm_(user|interface)'
```

Expected: two lines, one for `xfrm_user` and one for `xfrm_interface`.

### Step 2.6: Start Asterisk (the small phone system)

Asterisk handles the SIP phone extension `1001` and connects to the bridge.
The first start builds its container image and downloads a fixed Asterisk
release, so it can take a few minutes and print a lot of build output.

```bash
cd /opt/gsm-sip-bridge
sudo ./start_asterisk.sh
```

When the prompt returns, check the container and its extensions:

```bash
sudo docker ps --filter name=asterisk
sudo docker exec asterisk asterisk -rx 'pjsip show endpoints'
```

Expected:

- the container is listed as `Up ...`;
- the endpoint list includes `1001` and `gsmbridge`.

If the second command says it cannot connect to Asterisk, wait a few seconds
and run it again. If the container is not running, view its last lines with
`sudo docker logs --tail 50 asterisk` (do not share raw logs) and see
[`troubleshooting.md`](troubleshooting.md#asterisk-container-issues).

### Step 2.7: Download the patched bridge binary

Jio's network performs an extra mid-call setup step. The stock
`gsm-sip-bridge` binary does not answer it and outbound calls drop at the
moment the other side answers. A small patch fixes this. This repository does
not bundle the binary; the script downloads the pinned release and verifies
its fingerprint (SHA-256) before installing it.

```bash
sudo ~/jodu52140-vowifi-sip-bridge/scripts/pi/fetch_patched_binary.sh
```

Expected output ends with:

```text
Release bundle checksum OK.
Installed patched binary: /opt/gsm-sip-bridge/patched/gsm-sip-bridge
SHA-256: 9a84f1dc19e20c8e7a5785fa3dee596b54b78976a9de474ea04711dc297e7b45
```

Running the script again is safe. If the checksum fails, stop — do not bypass
the check. See
[`troubleshooting.md`](troubleshooting.md#outbound-call-fails-at-answer-time-487--14018).

### Step 2.8: Start the VoWiFi/SIP bridge

The first start pulls the bridge container image from the internet, which can
take several minutes on a slow connection. The command may look quiet while
it downloads; that is normal.

```bash
cd /opt/gsm-sip-bridge
sudo ./start_container.sh
```

Then check the container:

```bash
sleep 20
sudo docker ps --filter name=gsm-sip-bridge
```

Wait and run the `docker ps` command again every 20–30 seconds until the
status shows `Up ... (healthy)`. The first registration can take up to about a
minute (`health: starting`). If it stays `unhealthy` or keeps restarting, get
the last log lines:

```bash
sudo docker logs --tail 80 gsm-sip-bridge
```

Logs can contain sensitive information; do not paste them publicly. See
[`troubleshooting.md`](troubleshooting.md#sim-reader-pcsc0-and-registration-issues).

### Step 2.9: Run the automatic health check

This read-only script checks every local piece and prints a summary.

```bash
sudo ~/jodu52140-vowifi-sip-bridge/scripts/pi/verify_stack.sh
```

Expected:

- `[ OK ]` lines for the AT proxy, `ttyODU`, permissions, modules, patched
  binary, both containers, Web UI, and Asterisk endpoints/trunk;
- a `[WARN]` line that no softphone is registered as extension `1001` yet
  (expected until Step 2.11);
- `Verification complete: 0 failure(s)`.

If there are failures, fix them using
[`troubleshooting.md`](troubleshooting.md) before continuing.

### Step 2.10: Open the Web UI

On any PC or phone connected to the **same local network** as the Pi, open a
browser and go to:

```text
http://192.168.1.50:8080
```

Replace `192.168.1.50` with your Pi's LAN IP. Enter the Web UI password from
Step 2.3 (the guided setup printed it, or view it on the Pi with
`sudo grep '^WEBUI_PASSWORD=' /opt/gsm-sip-bridge/.env`).

You should see a line card like this (phone number and MNC masked):

![Web UI showing line pcsc0 healthy and registered](images/sip-webui-overview.jpg)

Check for:

- version `8.29.0`;
- **PBX**: `registered`;
- line name `pcsc0`, label `VoWiFi · Jio (405-XXX)`;
- status **Healthy**;
- **Registration**: `registered`;
- **Tunnel up**, **IPsec up**, **Gm up**, **Uplink up**;
- `Calls now 0`.

If it still says starting/registering, wait 30–60 seconds and refresh the
page. If the page does not open at all: check that you are on the same
network as the Pi and try opening `http://127.0.0.1:8080` in a browser on the
Pi itself.

> Keep the Web UI on your LAN. Never forward port `8080` from the internet.
> Before taking a screenshot, hide the number and the Show button.

### Step 2.11: Register your softphone

A **softphone** is an app that lets your PC or phone act as a SIP telephone.
Any SIP client works; common examples are Linphone, Zoiper, and MicroSIP
(Windows). Install one on a device on the same LAN as the Pi and add a SIP
account with:

| Field in the app | Value |
|---|---|
| Account name | Anything, e.g. `Jio Pi` |
| SIP server / proxy / domain | Your Pi's LAN IP, e.g. `192.168.1.50` |
| Port | `5060` |
| Transport | `UDP` |
| Username / extension / auth username | `1001` |
| Password | The softphone password from Step 2.3 |
| Register / enabled | On |

If the app asks for both "domain" and "proxy", use the Pi's IP for both.
Disable TLS/SRTP initially unless you know you need them.

Check registration on the Pi:

```bash
sudo docker exec asterisk asterisk -rx 'pjsip show contacts'
```

Expected: a line containing `1001/sip:...` (your softphone) and a line
containing `gsmbridge/sip:...` (the bridge). The output contains LAN IP
addresses, so do not share it publicly.

If your softphone will not register: confirm the password matches the one
printed by the guided setup (or `PHONE_PASSWORD` in `.env`), confirm port
`5060` is UDP, confirm Asterisk is running, and confirm the device is on the
same LAN as the Pi.

### Step 2.12: Make your first test call

Use your softphone to call a mobile number **that you control** (for example
your second phone), and ask permission before calling anyone else.

- In India, dial the 10-digit mobile number. You may also dial `91XXXXXXXXXX`
  or `+91XXXXXXXXXX`; the dialplan removes the country prefix before sending
  the call to Jio.
- The other phone should ring. Answer it and check that you can hear each
  other in both directions.
- Hang up. The call should end cleanly.

What a working call looks like in the bridge logs (do not share the logs
themselves — they contain numbers):

```bash
sudo docker logs --tail 100 gsm-sip-bridge
```

A successful call includes a `183 Session Progress` with
`Require: timer,100rel`, a `PRACK` exchange, a setup `UPDATE` receiving
`200 OK` with SDP, a final `200 OK`, an `ACK`, two-way media, and a `BYE` on
hangup. See
[`troubleshooting.md`](troubleshooting.md#outbound-call-fails-at-answer-time-487--14018)
for the exact pattern.

If the call **never rings**, check that your softphone shows registered and
that the bridge is healthy. If the phone **rings and then drops at the moment
it is answered** (SIP `487` / `14018`), the patched binary or header set is
not active — use that troubleshooting section.

### Step 2.13: Optional SMS HTTP API

Skip this step if you do not need an HTTP endpoint for sending SMS. Calling
does not depend on it.

The guided setup already created a random `SMS_API_KEY` in `.env`. If you
edited files manually, make sure `SMS_API_KEY` is not the `CHANGE_ME...`
placeholder. Start the optional service:

```bash
cd /opt/gsm-sip-bridge
sudo ./start_sms_api.sh
sudo docker ps --filter name=sms-api
curl -sS http://127.0.0.1:8090/health
```

Expected health response:

```json
{"status": "ok", "service": "sms-api"}
```

To request a test SMS, replace `919XXXXXXXXX` with the recipient's number
(country code + number, digits only) and run on the Pi:

```bash
SMS_API_KEY=$(sudo awk -F= '/^SMS_API_KEY=/{print $2}' /opt/gsm-sip-bridge/.env)
curl -sS -X POST http://127.0.0.1:8090/sms \
  -H "Authorization: Bearer $SMS_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"to":"919XXXXXXXXX","text":"test from my Pi bridge"}'
unset SMS_API_KEY
```

The response is the bridge's acknowledgement of the submission. **Confirm on
the recipient's handset yourself** — end-to-end handset delivery was not
independently verified in the reference build. Never forward port `8090` to
the internet; it has no TLS. If unused, stop it with
`sudo docker rm -f sms-api`.

### Step 2.14: Reboot, stop, and update

**After a Pi reboot:** the AT proxy starts again, but it may create a new
`/dev/pts/N`. Docker's auto-restart can keep the old device mount. Check:

```bash
systemctl status gsm-at-proxy --no-pager
readlink -f /opt/gsm-sip-bridge/ttyODU
sudo ~/jodu52140-vowifi-sip-bridge/scripts/pi/verify_stack.sh
```

If the bridge is unhealthy or the device looks wrong, recreate the bridge
container (it stops gracefully first):

```bash
cd /opt/gsm-sip-bridge && sudo ./start_container.sh
```

**ODU reboot:** avoid rebooting the ODU. The Dropbear start block is designed
to start SSH on future boots, but this was not exercised on the reference
unit.

**Stopping everything** (only if you really want to stop the service):

```bash
sudo docker rm -f sms-api 2>/dev/null || true          # optional SMS API
sudo docker stop -t 30 gsm-sip-bridge                  # de-registers IMS first
sudo docker stop asterisk
sudo systemctl disable --now gsm-at-proxy.service
```

**Updating the repository:** pull the new version, review what changed, copy
the runtime scripts/templates across (this does not overwrite your private
files), then recreate the affected containers:

```bash
cd ~/jodu52140-vowifi-sip-bridge
git pull
sudo cp -a deploy/. /opt/gsm-sip-bridge/
cd /opt/gsm-sip-bridge
sudo ./start_asterisk.sh       # if Asterisk config changed
sudo ./start_container.sh      # if bridge scripts changed
```

### Step 2.15: If something goes wrong

| Symptom | First thing to check |
|---|---|
| `command not found` in the terminal | Re-run Step 1.4; check your spelling. |
| A step says `Permission denied` | Did you include `sudo` exactly as shown? Were the `cp`/`chmod` commands from Step 2.1/2.3 run? |
| Web UI does not open | Same LAN? Is the Pi IP right? On the Pi: `curl -sI http://127.0.0.1:8080/login` should show `200`. |
| Web UI shows `pcsc0` not Healthy | Run `verify_stack.sh`; wait a minute and refresh; see [SIM reader troubleshooting](troubleshooting.md#sim-reader-pcsc0-and-registration-issues). |
| No softphone contact `1001` | Check server IP, port `5060` UDP, username `1001`, and the softphone password. |
| Call rings, drops when answered (`487` / `14018`) | Confirm the patched binary hash and the four `originating_headers`; see [487 troubleshooting](troubleshooting.md#outbound-call-fails-at-answer-time-487--14018). |
| Call connects but no audio / one-way audio | Check `direct_media=no`, same LAN, and host firewall/RTP ports; see [No audio](troubleshooting.md#no-audio-or-one-way-audio). |
| SMS API says `401` | The request must send `Authorization: Bearer <SMS_API_KEY>` (or `X-API-Key`). |

The full first-aid and detailed diagnostics are in
[`troubleshooting.md`](troubleshooting.md). When asking for help, mask all
numbers, IP addresses, IDs, and secrets first.
