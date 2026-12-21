# ODU guide — JODU52140 (step by step)

> [!CAUTION]
> 🔴 **Educational and self-hosted experimentation use only** — not affiliated
> with Jio or any vendor. See the full
> [disclaimer](start-here.md#educational-purpose-disclaimer). Keep a working
> primary phone; VoIP setups may not support emergency calls.

This is **Part 2** of the beginner's path. Complete
[Chapter 1 of the Pi guide](pi-guide.md#chapter-1-get-the-pi-ready) first.

> **Where do I type these commands?** On the **Raspberry Pi**, not on the
> ODU. The ODU has no keyboard or screen. The helper script on the Pi logs
> into the ODU over your local network and makes the changes for you. You
> never need to open the ODU, attach a serial cable, or flash anything.

## What this part does

The Pi needs to send tiny SIM-card commands (AT commands) to the SIM inside
the ODU. On stock firmware the ODU provides a command tool called
`/sbin/lux_atc`, but it only accepts logins through **telnet** on port 23,
which is old and unencrypted.

This guide adds a small **SSH server** (Dropbear) on the ODU so the Pi can log
in and run those commands. SSH is used only on your local network.

What gets added on the ODU:

| Path | Purpose |
|---|---|
| `/persist/dropbearmulti` | A small SSH server binary, downloaded from the pinned upstream source and hash-checked before use. |
| `/etc/init.post_boot.sh` | One marked start block appended, so Dropbear starts on future boots. The original file is backed up once. |
| `/etc/dropbear/` | An SSH host key generated on the ODU. |

What this guide **does not** do:

- no reboot;
- no firmware update;
- no flash or MTD writes;
- no change to APN, IMS, modem, Wi-Fi, or Jio account settings;
- no removal of stock telnet (port 23 stays available);
- no change to your internet or TV service.

> **Time needed:** about 5–10 minutes after the Pi is ready.

## Before you start

1. The Pi is prepared and this repository is cloned at
   `~/jodu52140-vowifi-sip-bridge`.
2. The Pi and the ODU are on the same local network. On a stock AirFiber
   setup the ODU is usually the router and its management address is
   `192.168.225.1`. If you changed that address, use your real one below.
3. You know the ODU `root` password. Stock units use the factory default
   `oelinux123`; if you changed it, keep the new password ready.
4. The ODU has working internet. The ODU itself downloads the small SSH
   binary from GitHub during installation.

Check that the Pi can reach the ODU before changing anything. Run these on the
Pi:

```bash
ping -c 2 192.168.225.1
timeout 3 bash -c "</dev/tcp/192.168.225.1/23" && echo "ODU telnet is reachable"
```

Expected: the ping replies, and the second command prints
`ODU telnet is reachable`.

If the ping fails, **stop here**. Fix the network first (is the Pi connected
to the ODU's LAN or Wi-Fi? is the ODU address really `192.168.225.1`?). Do not
change APN/IMS settings or reboot the ODU to work around a LAN problem.

> If your ODU uses a different LAN address, replace `192.168.225.1` in every
> command on this page with that address. You can also add
> `--host <your-odu-address>` to the helper commands.

## Step O1 — Run the read-only status check

On the Pi:

```bash
cd ~/jodu52140-vowifi-sip-bridge
sudo python3 scripts/odu/install_dropbear_52140.py --status
```

If the ODU root password is **not** the stock default, add it privately:

```bash
sudo python3 scripts/odu/install_dropbear_52140.py --status --password 'YOUR_ODU_PASSWORD'
```

Use single quotes around the password. Do not save this command with the real
password in a file, screenshot, or chat.

On a fresh ODU the script prints a status block similar to:

```text
Status:
  /persist/dropbearmulti sha256: missing
  binary matches pinned hash: NO
  init post_boot marker present: NO
  init syntax valid: yes
  SSH listener (22): NO
  Telnet listener (23): yes
  IMS config (read-only check): +QCFG: "ims",2,0
RESULT: INCOMPLETE (see status above).
```

That is expected before installation. The important line is the IMS check:
`+QCFG: "ims",2,0` is the normal stock value. The status command makes **no
changes**.

## Step O2 — Install the SSH helper

Still on the Pi:

```bash
cd ~/jodu52140-vowifi-sip-bridge
sudo python3 scripts/odu/install_dropbear_52140.py
```

If the ODU address or password is different:

```bash
sudo python3 scripts/odu/install_dropbear_52140.py \
  --host 192.168.225.1 \
  --password 'YOUR_ODU_PASSWORD'
```

Replace the example address with your ODU's address.

What the script does, in order:

1. Logs in to the ODU over telnet on port 23.
2. If `/persist/dropbearmulti` is missing, asks the **ODU** to download it
   from the pinned upstream URL, verifies its SHA-256, and moves it into
   place with mode `755`. If a file already exists with a different hash, the
   script refuses to overwrite it.
3. Backs up `/etc/init.post_boot.sh` once to
   `/etc/init.post_boot.sh.bak-jodu52140-dropbear`.
4. Appends a marked start block to `/etc/init.post_boot.sh`, so Dropbear
   starts on future boots.
5. Checks the modified init script with `sh -n` and restores the backup if the
   syntax is invalid.
6. Generates an SSH host key if needed and starts Dropbear on port 22
   **immediately** — no reboot.
7. Re-runs the status checks.

Expected final lines:

```text
RESULT: OK (dropbear SSH on 22 and stock telnet on 23 are available; no reboot needed).
```

> **If the script says `RESULT: INCOMPLETE` or an error:** stop and read the
> status lines. Do not flash, reboot, or edit the init file by hand. See
> [`troubleshooting.md`](troubleshooting.md#odu-dropbear--telnet-issues).

## Step O3: Verify the ODU yourself

Run the read-only status check again:

```bash
cd ~/jodu52140-vowifi-sip-bridge
sudo python3 scripts/odu/install_dropbear_52140.py --status
```

All of these should now be true:

- `binary matches pinned hash: yes`
- `init post_boot marker present: yes`
- `init syntax valid: yes`
- `SSH listener (22): yes`
- `Telnet listener (23): yes`
- the IMS line still shows `+QCFG: "ims",2,0`
- the last line is `RESULT: OK (...)`

Optional manual checks from the Pi:

```bash
ssh root@192.168.225.1 "lux_atc 'AT+QCFG=\"ims\"'"
```

The first SSH connection asks whether to trust the ODU's new host key. Type
`yes` and press Enter, then enter the ODU root password (nothing appears
while typing). Expected output contains:

```text
+QCFG: "ims",2,0
```

Confirm that stock telnet is still available:

```bash
timeout 3 bash -c "</dev/tcp/192.168.225.1/23" && echo "telnet still available"
```

You can also read the SIM/modem identifiers now (you will need them in the
Pi guide). These commands only read values:

```bash
ssh root@192.168.225.1 "lux_atc 'AT+CIMI'"
ssh root@192.168.225.1 "lux_atc 'AT+CGSN'"
```

- The first returns the **IMSI** (usually 15 digits).
- The second returns the **IMEI** (15 digits).

The output may include the command echo and extra lines. Keep the 15-digit
value private. Never post it in chat, issues, or screenshots.

## Step O4 — Continue with the Pi

The ODU part is finished. Keep the ODU powered on and connected. Continue
with [Chapter 2 of the Pi guide](pi-guide.md#chapter-2-configure-and-start-the-bridge).

If you later change the ODU root password, also update
`/opt/gsm-sip-bridge/askpass.sh` on the Pi (the Pi guide's guided setup can
rewrite it). The Pi uses that file to log in to the ODU.

## If something goes wrong

| Symptom | Likely cause | What to do |
|---|---|---|
| `ERROR: cannot connect to ...:23` | Pi cannot reach the ODU's telnet port. | Check the Pi's LAN, the ODU address, and `ping`. Do not continue until reachable. |
| `ERROR: telnet login failed` | Wrong ODU root password, or another session is holding telnet open. | Close other telnet sessions; retry with `--password '...'` if you changed the password. |
| `Download failed or SHA-256 mismatch` | The ODU has no working DNS/internet, or the download was corrupted. | The script deletes the partial file. Fix the ODU's internet/DNS; do not bypass the hash. |
| `/persist/dropbearmulti already exists with a different SHA-256` | A different or partial binary is already there. | Stop and inspect why. Do not force-overwrite. See the troubleshooting page. |
| `SSH listener (22): NO` after install | Port 22 is occupied, or Dropbear failed to start. | Check the status block and troubleshooting page. Do not reboot the ODU. |
| `Telnet listener (23): NO` | Stock telnet was disabled outside this project. | This project never disables telnet; check what else changed on the ODU. |

For detailed recovery steps, see
[`troubleshooting.md`](troubleshooting.md#odu-dropbear--telnet-issues).

## Undo (advanced, optional)

You only need this if you deliberately decide to remove SSH access from the
ODU. It is **not** part of normal installation or troubleshooting.

From a root shell on the ODU (for example an existing SSH session):

```sh
# Restore the original startup script if the backup exists
cp /etc/init.post_boot.sh.bak-jodu52140-dropbear /etc/init.post_boot.sh
# Remove the added SSH binary and keys
rm -f /persist/dropbearmulti
rm -rf /etc/dropbear
```

The running Dropbear process stops when the ODU next restarts; this project
does not recommend rebooting the ODU just to remove SSH. Stock telnet on port
23 remains available either way. Never reflash the ODU or write to MTD
partitions to undo software files.
