#!/usr/bin/env python3
"""Install or verify dropbear SSH on a JODU52140 ODU over telnet.

Why this exists
---------------
The JODU52140 (Quectel RG520F-JO / SDX65) exposes AT commands through
`/sbin/lux_atc`, not through the serial device used on the 51642. The Pi-side
at_proxy.py runs one locked `lux_atc` command over SSH per AT request. That
requires an SSH daemon on the ODU. This script installs the community
dropbearmulti binary into /persist and appends a start block to
/etc/init.post_boot.sh. It leaves the stock telnet daemon on port 23 alone and
does not touch modem, IMS, APN, or flash configuration.

Safety
------
- The binary is downloaded only from the pinned Frozenxc/JioAF URL and its
  SHA-256 is verified before it is moved into place.
- The init script is backed up once before the first modification.
- Running the script again is idempotent and checks current status.
- Nothing is flashed or written to MTD; only /persist and /etc are touched.
- No reboot is required or performed.

Usage
-----
    python3 install_dropbear_52140.py                # install + verify
    python3 install_dropbear_52140.py --status       # read-only verification
    ODU_PASSWORD=... python3 install_dropbear_52140.py --host 192.168.225.1

Requires Python 3.7+ on the machine that can reach the ODU management IP.
"""
from __future__ import annotations

import argparse
import os
import re
import socket
import sys
import time

DEFAULT_HOST = "192.168.225.1"
DEFAULT_PORT = 23
DEFAULT_USER = "root"
DEFAULT_PASSWORD = "oelinux123"  # stock JODU52140 root password

DROPBEAR_URL = "https://raw.githubusercontent.com/Frozenxc/JioAF/main/devices/52140/dropbearmulti"
DROPBEAR_SHA256 = "6e76f91ad0ee28757e3f220335a6ba48e270b9062adaf0084e4f3ab59c2ce916"
INIT_PATH = "/etc/init.post_boot.sh"
INIT_BACKUP = "/etc/init.post_boot.sh.bak-jodu52140-dropbear"
MARKER = "dropbear SSH (gsm-sip-bridge AT proxy)"

INIT_BLOCK_PRINTF = (
    "\\n# dropbear SSH (gsm-sip-bridge AT proxy)\\n"
    "mkdir -p /etc/dropbear\\n"
    "if [ ! -f /etc/dropbear/dropbear_rsa_host_key ]; then\\n"
    "    /persist/dropbearmulti dropbearkey -t rsa -f /etc/dropbear/dropbear_rsa_host_key\\n"
    "fi\\n"
    "/persist/dropbearmulti dropbear -p 22 -r /etc/dropbear/dropbear_rsa_host_key\\n"
)

ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


class Telnet:
    def __init__(self, host: str, port: int, timeout: float = 10.0) -> None:
        self.s = socket.create_connection((host, port), timeout=timeout)
        self.s.settimeout(0.5)
        self.buf = b""
        self.n = 0

    def _strip_iac(self, data: bytes) -> bytes:
        out = bytearray()
        i = 0
        while i < len(data):
            b = data[i]
            if b == 0xFF and i + 1 < len(data):
                cmd = data[i + 1]
                if cmd in (0xFB, 0xFC, 0xFD, 0xFE) and i + 2 < len(data):
                    i += 3
                    continue
                if cmd == 0xFA:
                    j = data.find(b"\xff\xf0", i)
                    i = (j + 2) if j != -1 else len(data)
                    continue
                i += 2
                continue
            out.append(b)
            i += 1
        return bytes(out)

    def pump(self) -> bool:
        try:
            data = self.s.recv(65536)
            if not data:
                return False
            self.buf += self._strip_iac(data)
            return True
        except socket.timeout:
            return False
        except OSError:
            return False

    def read_until_re(self, regex: re.Pattern[bytes] | bytes, timeout: float) -> bool:
        if isinstance(regex, bytes):
            regex = re.compile(regex)
        end = time.time() + timeout
        while time.time() < end:
            if regex.search(self.buf):
                return True
            self.pump()
        return False

    def send(self, data: bytes) -> None:
        self.s.sendall(data)

    def take(self) -> bytes:
        data, self.buf = self.buf, b""
        return data

    def close(self) -> None:
        try:
            self.s.close()
        except OSError:
            pass


PROMPT_RE = re.compile(rb"root@[^\r\n]*[#$]\s*$")


def login(t: Telnet, user: str, password: str) -> bool:
    if not t.read_until_re(rb"login:\s*$", 15):
        return False
    t.take()
    t.send((user + "\r\n").encode())
    if not t.read_until_re(rb"assword:\s*$", 10):
        return False
    t.take()
    t.send((password + "\r\n").encode())
    ok = t.read_until_re(PROMPT_RE, 15)
    t.take()
    return ok


def run_cmd(t: Telnet, cmd: str, wait: float = 60.0) -> str:
    t.n += 1
    marker = f"__MK{t.n}__"
    t.send((cmd + "\n").encode())
    t.send((f"echo {marker}\n").encode())
    ok = t.read_until_re(
        re.compile(rb"__MK" + str(t.n).encode() + rb"__\r?\n(?:root@[^\r\n]*[#$]\s*$)"),
        timeout=wait,
    )
    raw = t.take().decode("utf-8", "replace")
    raw = ANSI_RE.sub("", raw).replace("\r\n", "\n").replace("\r", "\n")
    lines = []
    for line in raw.split("\n"):
        if line.strip() == marker:
            continue
        if re.match(r"^root@[^\s]*:[^\s]*[#$]\s*$", line):
            continue
        lines.append(line)
    if lines and lines[0].strip() == cmd.strip():
        lines = lines[1:]
    text = "\n".join(lines).rstrip()
    if not ok:
        text += "\n<<TIMEOUT>>"
    return text


def first_sha256(text: str) -> str | None:
    m = re.search(r"\b([0-9a-fA-F]{64})\b", text)
    return m.group(1).lower() if m else None


def check_status(t: Telnet, quiet: bool = False) -> dict:
    binary_out = run_cmd(t, "sha256sum /persist/dropbearmulti 2>/dev/null || echo MISSING")
    binary_hash = first_sha256(binary_out)
    binary_ok = binary_hash == DROPBEAR_SHA256

    marker_out = run_cmd(
        t,
        f"grep -c '{MARKER}' {INIT_PATH} 2>/dev/null || echo 0",
    )
    marker_ok = bool(re.search(r"(?m)^\s*[1-9]\d*\s*$", marker_out))

    listen_out = run_cmd(
        t,
        "netstat -lnt 2>/dev/null | grep -E ':(22|23)[[:space:]]' || true",
    )
    ssh_ok = bool(re.search(r"[:.]22\s", listen_out))
    telnet_ok = bool(re.search(r"[:.]23\s", listen_out))

    init_out = run_cmd(
        t,
        f"sh -n {INIT_PATH}; echo INIT_SYNTAX_RC=$?",
    )
    syntax_ok = "INIT_SYNTAX_RC=0" in init_out

    ims_out = run_cmd(t, "lux_atc 'AT+QCFG=\"ims\"' 2>&1 || true", wait=30)
    ims_line = next((ln.strip() for ln in ims_out.splitlines() if "+QCFG" in ln), "")

    result = {
        "binary_hash": binary_hash,
        "binary_ok": binary_ok,
        "marker_ok": marker_ok,
        "ssh_ok": ssh_ok,
        "telnet_ok": telnet_ok,
        "syntax_ok": syntax_ok,
        "ims_line": ims_line,
        "listen_out": listen_out,
    }
    if not quiet:
        print("Status:")
        print(f"  /persist/dropbearmulti sha256: {binary_hash or 'missing'}")
        print(f"  binary matches pinned hash: {'yes' if binary_ok else 'NO'}")
        print(f"  init post_boot marker present: {'yes' if marker_ok else 'NO'}")
        print(f"  init syntax valid: {'yes' if syntax_ok else 'NO'}")
        print(f"  SSH listener (22): {'yes' if ssh_ok else 'NO'}")
        print(f"  Telnet listener (23): {'yes' if telnet_ok else 'NO'}")
        if ims_line:
            print(f"  IMS config (read-only check): {ims_line}")
        else:
            print("  IMS config (read-only check): no +QCFG line seen")
    return result


def install(t: Telnet) -> bool:
    # 1. Check or install the dropbearmulti binary.
    binary_out = run_cmd(t, "sha256sum /persist/dropbearmulti 2>/dev/null || echo MISSING")
    current_hash = first_sha256(binary_out)
    if current_hash == DROPBEAR_SHA256:
        print("dropbearmulti already present with the pinned SHA-256; skipping download.")
    elif current_hash:
        print(
            f"ERROR: /persist/dropbearmulti already exists with a different SHA-256 "
            f"({current_hash}); refusing to overwrite it.",
            file=sys.stderr,
        )
        return False
    else:
        print("Downloading dropbearmulti from Frozenxc/JioAF into /persist...")
        out = run_cmd(
            t,
            "curl -fsSL -m 120 -o /persist/dropbearmulti.new "
            f"'{DROPBEAR_URL}'; echo CURL_RC=$?; "
            "sha256sum /persist/dropbearmulti.new 2>/dev/null || echo NEW_MISSING",
            wait=150,
        )
        new_hash = first_sha256(out)
        if "CURL_RC=0" not in out or new_hash != DROPBEAR_SHA256:
            print("ERROR: download failed or SHA-256 mismatch; removing partial file.", file=sys.stderr)
            run_cmd(t, "rm -f /persist/dropbearmulti.new")
            return False
        move_out = run_cmd(
            t,
            "chmod 755 /persist/dropbearmulti.new && "
            "mv /persist/dropbearmulti.new /persist/dropbearmulti && "
            "sync && sha256sum /persist/dropbearmulti",
        )
        if first_sha256(move_out) != DROPBEAR_SHA256:
            print("ERROR: installed binary hash verification failed after move.", file=sys.stderr)
            return False
        print("Downloaded and verified dropbearmulti.")

    # 2. Back up the init script once, then append the start block if absent.
    backup_out = run_cmd(
        t,
        f"if [ ! -f {INIT_BACKUP} ]; then cp -a {INIT_PATH} {INIT_BACKUP}; fi; "
        f"if [ -f {INIT_BACKUP} ]; then echo BACKUP_OK; else echo BACKUP_MISSING; fi; "
        f"ls -l {INIT_BACKUP}",
    )
    if not re.search(r"(?m)^BACKUP_OK$", backup_out):
        print("ERROR: could not create or see the init backup.", file=sys.stderr)
        return False

    marker_out = run_cmd(t, f"grep -c '{MARKER}' {INIT_PATH} 2>/dev/null || echo 0")
    if re.search(r"(?m)^\s*[1-9]\d*\s*$", marker_out):
        print("Init script already contains the dropbear start block; skipping append.")
    else:
        append_out = run_cmd(
            t,
            f"printf '{INIT_BLOCK_PRINTF}' >> {INIT_PATH} && "
            "chmod +x /etc/init.post_boot.sh && sync; echo APPEND_RC=$?",
        )
        if "APPEND_RC=0" not in append_out:
            print("ERROR: could not append the dropbear block to the init script.", file=sys.stderr)
            return False
        print("Appended dropbear start block to /etc/init.post_boot.sh.")

    syntax_out = run_cmd(t, f"sh -n {INIT_PATH}; echo INIT_SYNTAX_RC=$?")
    if "INIT_SYNTAX_RC=0" not in syntax_out:
        print("ERROR: init script syntax check failed; restoring the backup.", file=sys.stderr)
        run_cmd(t, f"cp -a {INIT_BACKUP} {INIT_PATH} && chmod +x {INIT_PATH}")
        return False

    # 3. Generate a host key if needed and start dropbear now (no reboot).
    run_cmd(
        t,
        "mkdir -p /etc/dropbear; "
        "[ -f /etc/dropbear/dropbear_rsa_host_key ] || "
        "/persist/dropbearmulti dropbearkey -t rsa -f /etc/dropbear/dropbear_rsa_host_key; "
        "echo HOSTKEY_DONE",
        wait=60,
    )
    run_cmd(
        t,
        "if netstat -lnt 2>/dev/null | grep -q '[:.]22[[:space:]]'; then "
        "  echo SSH_ALREADY_LISTENING; "
        "else "
        "  /persist/dropbearmulti dropbear -p 22 -r /etc/dropbear/dropbear_rsa_host_key && "
        "  echo DROPBEAR_STARTED; "
        "fi",
        wait=30,
    )
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--host", default=os.environ.get("ODU_HOST", DEFAULT_HOST))
    parser.add_argument("--port", type=int, default=int(os.environ.get("ODU_TELNET_PORT", str(DEFAULT_PORT))))
    parser.add_argument("--user", default=os.environ.get("ODU_USER", DEFAULT_USER))
    parser.add_argument("--password", default=os.environ.get("ODU_PASSWORD", DEFAULT_PASSWORD))
    parser.add_argument("--status", "--check", action="store_true", help="read-only verification; make no changes")
    args = parser.parse_args()

    try:
        t = Telnet(args.host, args.port)
    except OSError as exc:
        print(f"ERROR: cannot connect to {args.host}:{args.port}: {exc}", file=sys.stderr)
        return 1

    try:
        if not login(t, args.user, args.password):
            print("ERROR: telnet login failed. Check host, password, and that port 23 is reachable.", file=sys.stderr)
            return 1

        print(f"Connected to {args.user}@{args.host} via telnet.")
        if not args.status:
            if not install(t):
                return 1

        status = check_status(t)
        ok = all(
            [
                status["binary_ok"],
                status["marker_ok"],
                status["syntax_ok"],
                status["ssh_ok"],
                status["telnet_ok"],
            ]
        )
        if ok:
            print("RESULT: OK (dropbear SSH on 22 and stock telnet on 23 are available; no reboot needed).")
            return 0
        print("RESULT: INCOMPLETE (see status above).", file=sys.stderr)
        return 1
    finally:
        t.close()


if __name__ == "__main__":
    sys.exit(main())
