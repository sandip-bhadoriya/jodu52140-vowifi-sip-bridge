#!/usr/bin/env python3
"""Expose the JODU52140 AT command interface as a local PTY over SSH.

Adapted from the JODU51642 at_proxy.py: the 51642 ODU uses `atcli`, while the
52140 (Luxshare/QTI) ODU uses `/sbin/lux_atc`. Each AT command written to the
local PTY is answered by one locked, timeout-bounded `lux_atc` invocation over
SSH to the ODU. This avoids attaching a raw reader to /dev/smd11, which is
shared with the ODU's own AT users.

Environment:
  ODU_HOST       ODU LAN address (default: 192.168.225.1)
  ODU_USER       SSH user on the ODU (default: root)
  ODU_ASKPASS    askpass helper path (default: <script-dir>/askpass.sh)
  ODU_SSH_PORT   SSH port (default: 22)
  ODU_AT_LOCK    remote lock file (default: /var/lock/lux_atc.lock)
  ODU_AT_TIMEOUT remote `timeout` seconds for lux_atc (default: 15)

The PTY appears as `<script-dir>/ttyODU`; container configs mount it at
`/dev/ttyODU`.
"""
import os
import pty
import re
import select
import shlex
import subprocess
import threading
import time
import tty
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
PTY_LINK = BASE_DIR / "ttyODU"
LOG_DIR = BASE_DIR / "logs"
LOG_FILE = LOG_DIR / "at_proxy.log"

ODU_HOST = os.environ.get("ODU_HOST", "192.168.225.1")
ODU_USER = os.environ.get("ODU_USER", "root")
ODU_PORT = os.environ.get("ODU_SSH_PORT", "22")
ODU_ASKPASS = os.environ.get("ODU_ASKPASS", str(BASE_DIR / "askpass.sh"))
ODU_AT_LOCK = os.environ.get("ODU_AT_LOCK", "/var/lock/lux_atc.lock")
ODU_AT_TIMEOUT = int(os.environ.get("ODU_AT_TIMEOUT", "15"))

SSH_OPTS = [
    "-T",
    "-p", ODU_PORT,
    "-o", "StrictHostKeyChecking=no",
    "-o", "UserKnownHostsFile=/dev/null",
    "-o", "PubkeyAuthentication=no",
    "-o", "PreferredAuthentications=password",
    "-o", "NumberOfPasswordPrompts=1",
    "-o", "ConnectTimeout=10",
    "-o", "LogLevel=ERROR",
]

log_lock = threading.Lock()

# gsm-sip-bridge emits standard 3GPP AT+CSIM=<len>,"<hex>" normally, but the
# 52140 lux_atc parser requires the hex APDU to be quoted. Normalize an
# unquoted form if one ever arrives.
_RE_CSIM_UNQUOTED = re.compile(r"^(AT\+CSIM=\d+),([0-9A-Fa-f]+)$", re.IGNORECASE)


def normalize_at(cmd: str) -> str:
    m = _RE_CSIM_UNQUOTED.match(cmd)
    if m:
        return '%s,"%s"' % (m.group(1), m.group(2))
    return cmd


def clean_output(raw: bytes) -> bytes:
    """Convert lux_atc output into plain AT response lines."""
    text = raw.decode("utf-8", "replace")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = []
    for ln in text.split("\n"):
        if ln.strip() == "Result:":
            continue
        if ln.strip() == "":
            continue
        lines.append(ln.rstrip())
    if not lines:
        return b"ERROR\r\n"
    out = ("\r\n".join(lines) + "\r\n").encode("utf-8", "replace")
    if b"OK" not in out and b"ERROR" not in out:
        out += b"ERROR\r\n"
    return out


def log(msg: str) -> None:
    line = f"{time.strftime('%Y-%m-%dT%H:%M:%S%z')} {msg}\n"
    with log_lock:
        try:
            LOG_DIR.mkdir(parents=True, exist_ok=True)
            with LOG_FILE.open("a") as f:
                f.write(line)
        except OSError:
            pass


def run_at(cmd: str) -> bytes:
    """Run one AT command through the ODU's locked lux_atc wrapper."""
    if not os.path.exists(ODU_ASKPASS):
        log(f"askpass helper missing: {ODU_ASKPASS}")
    at_cmd = normalize_at(cmd)
    remote = (
        f"flock -x {shlex.quote(ODU_AT_LOCK)} "
        f"timeout -s KILL {ODU_AT_TIMEOUT} /sbin/lux_atc {shlex.quote(at_cmd)}"
    )
    env = os.environ.copy()
    env.update({
        "SSH_ASKPASS": ODU_ASKPASS,
        "SSH_ASKPASS_REQUIRE": "force",
        "DISPLAY": ":0",
    })
    # APDUs can take a few seconds in the modem; normal commands must answer
    # inside gsm-sip-bridge's 5 s AT timeout. lux_atc startup adds ~1 s.
    budget = 18.0 if cmd.upper().startswith("AT+CSIM=") else 4.5
    try:
        cp = subprocess.run(
            ["ssh", *SSH_OPTS, f"{ODU_USER}@{ODU_HOST}", remote],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
            timeout=budget,
        )
        raw, err, rc = cp.stdout, cp.stderr, cp.returncode
        out = clean_output(raw)
        if rc != 0:
            log(f"ssh rc={rc} cmd={cmd!r} stderr={err!r} out={out!r}")
    except subprocess.TimeoutExpired:
        out = b"ERROR\r\n"
        log(f"cmd={cmd!r} timeout")
    else:
        log(f"cmd={cmd!r} at={at_cmd!r} rc={rc} out={out!r} err={err!r}")
    return out


def main() -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    master, slave = pty.openpty()
    tty.setraw(slave)
    slave_name = os.ttyname(slave)
    try:
        PTY_LINK.unlink()
    except FileNotFoundError:
        pass
    PTY_LINK.symlink_to(slave_name)
    log(f"proxy ready {PTY_LINK} -> {slave_name}; ODU={ODU_USER}@{ODU_HOST}")

    os.set_blocking(master, False)
    buf = b""
    while True:
        r, _, _ = select.select([master], [], [], 0.5)
        if not r:
            continue
        try:
            data = os.read(master, 4096)
        except BlockingIOError:
            continue
        except OSError as e:
            log(f"read error {e!r}")
            time.sleep(0.2)
            continue
        if not data:
            continue
        buf += data
        # Commands are terminated by CR and/or LF (AtCommander sends \r\n).
        parts = buf.replace(b"\r\n", b"\n").replace(b"\r", b"\n").split(b"\n")
        buf = parts.pop()
        for raw in parts:
            cmd = raw.decode("ascii", "replace").strip()
            if not cmd:
                continue
            out = run_at(cmd)
            if not out.endswith(b"\n"):
                out += b"\r\n"
            try:
                os.write(master, out)
            except OSError as e:
                log(f"write error {e!r}")


if __name__ == "__main__":
    main()
