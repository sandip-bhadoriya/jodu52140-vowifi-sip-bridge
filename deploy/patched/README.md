# Patched binary directory

The GPL-3.0 upstream `gsm-sip-bridge` binary is not redistributed in this
repository. Fetch the pinned Lucifer1590 release bundle instead:

```bash
sudo <REPO_DIR>/scripts/pi/fetch_patched_binary.sh
```

The helper verifies the release bundle checksum and extracts only the patched
arm64 binary here. `start_container.sh` bind-mounts it over
`/usr/local/bin/gsm-sip-bridge` in the upstream container and verifies:

```text
SHA-256 9a84f1dc19e20c8e7a5785fa3dee596b54b78976a9de474ea04711dc297e7b45
```

The patch itself is archived with attribution in `patches/` at the repository
root. See `docs/troubleshooting.md` for the Jio setup-UPDATE failure this fixes.
