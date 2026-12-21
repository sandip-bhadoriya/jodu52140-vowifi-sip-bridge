#!/usr/bin/env python3
"""Guided configuration generator for the JODU52140 VoWiFi/SIP bridge.

Run this on the Raspberry Pi with sudo after copying deploy/ to
/opt/gsm-sip-bridge:

    sudo python3 scripts/pi/setup_config.py

It asks a few questions, generates strong random passwords, and creates the
four private files from the bundled templates:

    /opt/gsm-sip-bridge/.env                    (mode 600)
    /opt/gsm-sip-bridge/askpass.sh              (mode 700)
    /opt/gsm-sip-bridge/config.toml             (mode 600)
    /opt/gsm-sip-bridge/asterisk/pjsip.conf     (mode 644)
    /opt/gsm-sip-bridge/proxy.env               (mode 600)

The templates are never modified. Existing private files are backed up with a
timestamp before replacement. Personal identifiers and passwords are read
without echoing them to the screen.

This script does not start services or change the ODU. It only writes local
configuration files on the Pi.
"""
from __future__ import annotations

import argparse
import getpass
import ipaddress
import os
import re
import secrets
import shlex
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

DEFAULT_CONFIG_DIR = "/opt/gsm-sip-bridge"
STOCK_ODU_PASSWORD = "oelinux123"
DEFAULT_ODU_HOST = "192.168.225.1"


class UserCancelled(Exception):
    pass


def ask_text(prompt: str, default: str | None = None) -> str:
    suffix = f" [{default}]" if default else ""
    try:
        value = input(f"{prompt}{suffix}: ").strip()
    except (EOFError, KeyboardInterrupt):
        raise UserCancelled()
    if value == "" and default is not None:
        return default
    return value


def ask_hidden(prompt: str) -> str:
    try:
        value = getpass.getpass(f"{prompt} (hidden): ")
    except (EOFError, KeyboardInterrupt):
        raise UserCancelled()
    return value.strip()


def ask_yes(prompt: str, default_yes: bool = True) -> bool:
    hint = "Y/n" if default_yes else "y/N"
    value = ask_text(f"{prompt} [{hint}]").lower()
    if not value:
        return default_yes
    return value in ("y", "yes")


def ask_validated(prompt: str, default: str | None, validator, error: str) -> str:
    while True:
        value = ask_text(prompt, default)
        if not value:
            print(f"  ! {error}")
            continue
        ok, cleaned = validator(value)
        if ok:
            return cleaned
        print(f"  ! {error}")


def ask_hidden_validated(prompt: str, validator, error: str) -> str:
    while True:
        value = ask_hidden(prompt)
        ok, cleaned = validator(value)
        if ok:
            return cleaned
        print(f"  ! {error}")


def clean_digits(value: str) -> str:
    return re.sub(r"\s+", "", value)


def v_imsi(value: str) -> tuple[bool, str]:
    value = clean_digits(value)
    if value.isdigit() and 14 <= len(value) <= 15:
        return True, value
    return False, ""


def v_imei(value: str) -> tuple[bool, str]:
    value = clean_digits(value)
    if value.isdigit() and len(value) == 15:
        return True, value
    return False, ""


def v_msisdn(value: str) -> tuple[bool, str]:
    digits = re.sub(r"[\s+()\-]", "", value)
    if not digits.isdigit():
        return False, ""
    # Indian mobile numbers are 10 digits; the line expects country code + number.
    if len(digits) == 10:
        digits = "91" + digits
    if 11 <= len(digits) <= 15:
        return True, digits
    return False, ""


def v_ipv4(value: str) -> tuple[bool, str]:
    try:
        ip = ipaddress.ip_address(value.strip())
    except ValueError:
        return False, ""
    if ip.version != 4:
        return False, ""
    return True, str(ip)


def v_cidr(value: str) -> tuple[bool, str]:
    try:
        net = ipaddress.ip_network(value.strip(), strict=False)
    except ValueError:
        return False, ""
    if net.version != 4:
        return False, ""
    return True, str(net)


def v_three_digits(value: str) -> tuple[bool, str]:
    value = value.strip()
    if value.isdigit() and len(value) == 3:
        return True, value
    return False, ""


def v_mnc(value: str) -> tuple[bool, str]:
    value = value.strip()
    if value.isdigit() and 2 <= len(value) <= 3:
        return True, value
    return False, ""


def v_password(value: str) -> tuple[bool, str]:
    if not value:
        return False, ""
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        return False, ""
    return True, value


def detect_lan() -> tuple[str | None, str | None]:
    """Best-effort detection of the Pi's LAN IP and subnet."""
    ip: str | None = None
    prefix = 24
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("192.0.2.1", 80))
            ip = s.getsockname()[0]
        finally:
            s.close()
    except OSError:
        ip = None
    try:
        out = subprocess.check_output(
            ["ip", "-4", "-o", "addr", "show", "scope", "global"],
            stderr=subprocess.DEVNULL,
            timeout=3,
            text=True,
        )
        for line in out.splitlines():
            m = re.search(r"\binet\s+(\d+\.\d+\.\d+\.\d+)/(\d+)", line)
            if m and (ip is None or m.group(1) == ip):
                ip = m.group(1)
                prefix = int(m.group(2))
                break
    except (OSError, subprocess.SubprocessError):
        pass
    net = None
    if ip:
        try:
            net = str(ipaddress.ip_network(f"{ip}/{prefix}", strict=False))
        except ValueError:
            net = None
    return ip, net


def mask_identifier(value: str, keep_start: int = 3, keep_end: int = 2) -> str:
    if len(value) <= keep_start + keep_end:
        return "*" * len(value)
    return value[:keep_start] + "*" * (len(value) - keep_start - keep_end) + value[-keep_end:]


def backup_existing(path: Path) -> Path | None:
    if not path.exists():
        return None
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    backup = path.with_name(f"{path.name}.bak-{stamp}")
    n = 1
    while backup.exists():
        backup = path.with_name(f"{path.name}.bak-{stamp}-{n}")
        n += 1
    shutil.copy2(path, backup)
    return backup


def write_file(path: Path, content: str, mode: int) -> Path | None:
    path.parent.mkdir(parents=True, exist_ok=True)
    backup = backup_existing(path)
    tmp = path.with_name(f".{path.name}.tmp-{os.getpid()}")
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
    try:
        os.write(fd, content.encode("utf-8"))
        os.fsync(fd)
    finally:
        os.close(fd)
    os.chmod(tmp, mode)
    os.replace(tmp, path)
    return backup


def render_template(template_path: Path, replacements: list[tuple[str, str]], leftovers: list[str]) -> str:
    text = template_path.read_text(encoding="utf-8")
    for old, new in replacements:
        count = text.count(old)
        if count < 1:
            raise RuntimeError(f"Template {template_path.name} is missing expected placeholder: {old}")
        text = text.replace(old, new)
    for token in leftovers:
        if token in text:
            raise RuntimeError(f"Template {template_path.name} still contains placeholder: {token}")
    return text


def askpass_content(password: str) -> str:
    return (
        "#!/bin/sh\n"
        "# Generated by setup_config.py: ODU root password for at_proxy.py.\n"
        f"echo {shlex.quote(password)}\n"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--config-dir",
        default=DEFAULT_CONFIG_DIR,
        help=f"runtime directory (default: {DEFAULT_CONFIG_DIR})",
    )
    args = parser.parse_args()
    cfg_dir = Path(args.config_dir)

    templates = {
        "env": cfg_dir / ".env.example",
        "askpass": cfg_dir / "askpass.sh.example",
        "config": cfg_dir / "config.toml.example",
        "pjsip": cfg_dir / "asterisk" / "pjsip.conf.example",
    }
    missing = [str(p) for k, p in templates.items() if k != "askpass" and not p.is_file()]
    if missing:
        print("ERROR: required template files are missing:", file=sys.stderr)
        for m in missing:
            print(f"  {m}", file=sys.stderr)
        print(
            "Copy the deploy/ directory to the runtime directory first "
            "(see docs/pi-guide.md, step 2.1).",
            file=sys.stderr,
        )
        return 1

    if hasattr(os, "geteuid") and os.geteuid() != 0:
        print(
            "ERROR: please run this script with sudo so it can write "
            f"{cfg_dir} with private permissions.",
            file=sys.stderr,
        )
        return 1

    print("=" * 68)
    print(" JODU52140 VoWiFi/SIP bridge - guided setup")
    print("=" * 68)
    print(
        "This writes private configuration files on the Raspberry Pi.\n"
        "It does not touch the ODU and does not start any services.\n"
        "Inputs for SIM/modem identifiers and passwords are hidden while typing.\n"
        "Keep the real values private; never paste them in chat or issues.\n"
    )

    try:
        print("-- Raspberry Pi network --")
        default_ip, default_net = detect_lan()
        if default_ip:
            print(f"Detected this Pi's LAN IP: {default_ip}")
        pi_ip = ask_validated(
            "Pi LAN IP address",
            default_ip,
            v_ipv4,
            "Enter an IPv4 address such as 192.168.1.50",
        )
        default_net = default_net or ".".join(pi_ip.split(".")[:3] + ["0"]) + "/24"
        while True:
            lan_net = ask_validated(
                "LAN subnet in CIDR form",
                default_net,
                v_cidr,
                "Enter a network such as 192.168.1.0/24",
            )
            if ipaddress.ip_address(pi_ip) in ipaddress.ip_network(lan_net):
                break
            print(f"  ! {pi_ip} is not inside {lan_net}; check the subnet.")
            default_net = None

        print("\n-- ODU and SIM details --")
        odu_host = ask_validated(
            "ODU LAN IP address",
            DEFAULT_ODU_HOST,
            v_ipv4,
            "Enter the ODU's IPv4 address (factory default is 192.168.225.1)",
        )
        odu_pw_raw = ask_hidden(
            "ODU root password (press Enter to use the stock factory password)"
        )
        if not odu_pw_raw:
            odu_password = STOCK_ODU_PASSWORD
        else:
            ok, cleaned = v_password(odu_pw_raw)
            if not ok:
                print("  ! password contains unsupported control characters")
                return 1
            odu_password = cleaned

        imsi = ask_hidden_validated(
            "IMSI from the ODU SIM (14-15 digits)",
            v_imsi,
            "IMSI must be 14-15 digits. Get it with: ssh root@<ODU> \"lux_atc 'AT+CIMI'\"",
        )
        imei = ask_hidden_validated(
            "IMEI from the ODU modem (15 digits)",
            v_imei,
            "IMEI must be exactly 15 digits. Get it with: ssh root@<ODU> \"lux_atc 'AT+CGSN'\"",
        )
        msisdn = ask_hidden_validated(
            "Your own Jio mobile number (country code + number, no +)",
            v_msisdn,
            "Enter digits only, e.g. 91 followed by your 10-digit number (a bare 10-digit number gets 91 added)",
        )
        mcc = ask_validated(
            "MCC (3-digit country code)",
            "405",
            v_three_digits,
            "MCC must be 3 digits; India and Jio use 405",
        )
        default_mnc = imsi[3:6] if imsi.startswith(mcc) and len(imsi) >= 6 else None
        mnc = ask_validated(
            "MNC (2-3 digit network code; for Jio India usually digits 4-6 of the IMSI)",
            default_mnc,
            v_mnc,
            "MNC must be 2 or 3 digits",
        )
    except UserCancelled:
        print("\nCancelled; nothing was written.")
        return 130

    print("\n-- Please confirm (no secrets shown) --")
    print(f"  Pi LAN IP / subnet : {pi_ip} / {lan_net}")
    print(f"  ODU LAN IP         : {odu_host}")
    print(f"  IMSI (masked)      : {mask_identifier(imsi)}")
    print(f"  IMEI (masked)      : {mask_identifier(imei)}")
    print(f"  Own number (masked): {mask_identifier(msisdn)}")
    print(f"  MCC / MNC          : {mcc} / {mnc}")
    if not ask_yes("Write configuration files now?", default_yes=True):
        print("Cancelled; nothing was written.")
        return 1

    trunk_pw = secrets.token_urlsafe(24)
    webui_pw = secrets.token_urlsafe(24)
    phone_pw = secrets.token_urlsafe(24)
    sms_key = secrets.token_urlsafe(24)

    env_text = render_template(
        templates["env"],
        [
            ("PBX_TRUNK_PASSWORD=CHANGE_ME_TRUNK_PASSWORD", f"PBX_TRUNK_PASSWORD={trunk_pw}"),
            ("WEBUI_PASSWORD=CHANGE_ME_WEBUI_PASSWORD", f"WEBUI_PASSWORD={webui_pw}"),
            ("PHONE_PASSWORD=CHANGE_ME_PHONE_PASSWORD", f"PHONE_PASSWORD={phone_pw}"),
            ("SMS_API_KEY=CHANGE_ME_SMS_API_KEY", f"SMS_API_KEY={sms_key}"),
        ],
        [
            "CHANGE_ME_TRUNK_PASSWORD",
            "CHANGE_ME_WEBUI_PASSWORD",
            "CHANGE_ME_PHONE_PASSWORD",
            "CHANGE_ME_SMS_API_KEY",
        ],
    )
    askpass_text = askpass_content(odu_password)
    config_text = render_template(
        templates["config"],
        [
            ('imsi_override = "YOUR_IMSI"', f'imsi_override = "{imsi}"'),
            ('imei_override = "YOUR_IMEI"', f'imei_override = "{imei}"'),
            ('msisdn = "YOUR_MSISDN_WITH_COUNTRY_CODE"', f'msisdn = "{msisdn}"'),
            ('mcc = "405"', f'mcc = "{mcc}"'),
            ('mnc = "YOUR_MNC"', f'mnc = "{mnc}"'),
        ],
        [
            "YOUR_IMSI",
            "YOUR_IMEI",
            "YOUR_MSISDN_WITH_COUNTRY_CODE",
            "YOUR_MNC",
        ],
    )
    pjsip_text = render_template(
        templates["pjsip"],
        [
            ("local_net=YOUR_LAN_SUBNET", f"local_net={lan_net}"),
            ("external_media_address=YOUR_PI_LAN_IP", f"external_media_address={pi_ip}"),
            ("external_signaling_address=YOUR_PI_LAN_IP", f"external_signaling_address={pi_ip}"),
            ("password=CHANGE_ME_PHONE_PASSWORD", f"password={phone_pw}"),
            ("password=CHANGE_ME_TRUNK_PASSWORD", f"password={trunk_pw}"),
        ],
        [
            "YOUR_LAN_SUBNET",
            "YOUR_PI_LAN_IP",
            "CHANGE_ME_PHONE_PASSWORD",
            "CHANGE_ME_TRUNK_PASSWORD",
        ],
    )
    proxy_text = (
        "# Read by gsm-at-proxy.service (at_proxy.py uses ODU_HOST).\n"
        f"ODU_HOST={odu_host}\n"
    )

    targets = [
        (cfg_dir / ".env", env_text, 0o600),
        (cfg_dir / "askpass.sh", askpass_text, 0o700),
        (cfg_dir / "config.toml", config_text, 0o600),
        (cfg_dir / "asterisk" / "pjsip.conf", pjsip_text, 0o644),
        (cfg_dir / "proxy.env", proxy_text, 0o600),
    ]
    written: list[tuple[Path, int, Path | None]] = []
    for path, content, mode in targets:
        try:
            backup = write_file(path, content, mode)
        except OSError as e:
            print(f"ERROR: could not write {path}: {e}", file=sys.stderr)
            return 1
        written.append((path, mode, backup))

    print("\nConfiguration files written:")
    for path, mode, backup in written:
        line = f"  {path} (mode {mode:o})"
        if backup is not None:
            line += f"  [previous file backed up to {backup}]"
        print(line)

    print("\n" + "=" * 68)
    print(" SAVE THESE NOW - they are shown only here and in root-only files")
    print("=" * 68)
    print(f" Web UI  : http://{pi_ip}:8080")
    print(f"           password: {webui_pw}")
    print(" Softphone (SIP account):")
    print("           username / extension: 1001")
    print(f"           password: {phone_pw}")
    print(f"           server / proxy: {pi_ip}")
    print("           port: 5060   transport: UDP")
    print("=" * 68)
    print(
        "\nThe SIP trunk password and optional SMS API key were also generated\n"
        "and saved in .env; they are not printed here.\n"
        "To view passwords again later on the Pi:\n"
        "  sudo grep -E '^(WEBUI_PASSWORD|PHONE_PASSWORD)=' "
        f"{cfg_dir}/.env\n\n"
        "Next: continue with docs/pi-guide.md (Chapter 2, starting at step 2.4).\n"
        "Do not share this terminal output or the files above."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
