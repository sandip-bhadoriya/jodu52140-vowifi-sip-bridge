# Security policy

## Reporting

Do not open a public issue containing live credentials, phone numbers,
IMSI/IMEI values, private host IPs, or raw SIP/SMS/call data. After the
repository is published, report security or privacy problems privately to
the repository owner (or open a minimal issue asking for a private channel).

## Secrets in this repository

This repository intentionally contains **no** live secrets or personal data.
All credentials, phone numbers, SIM/modem identifiers, and LAN addresses in
tracked files are placeholders such as `CHANGE_ME_*`, `YOUR_*`, and
`9000000001`.

Files that hold live secrets on the Pi are listed in `.gitignore` and must
never be committed:

- `deploy/.env`
- `deploy/askpass.sh`
- `deploy/config.toml`
- `deploy/proxy.env`
- `deploy/asterisk/pjsip.conf`
- `deploy/patched/gsm-sip-bridge` (downloaded binary, not source)
- timestamped `.bak-*` backups made by `scripts/pi/setup_config.py`

New users should start at [`docs/start-here.md`](docs/start-here.md). See
[`docs/security-and-privacy.md`](docs/security-and-privacy.md) for the full
threat model, LAN-only exposure rules, and hardening notes.

## Supported versions

Only the pinned versions documented in `docs/credits.md` and
`docs/verification.md` were tested. If you upgrade the upstream
`gsm-sip-bridge` image or Asterisk build, re-verify outbound calls and the
patched-binary hash logic yourself.
