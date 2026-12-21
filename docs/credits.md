# Credits and third-party notices

This repository is a sanitized, field-tested deployment recipe for the
**Jio AirFiber JODU52140**. It stands on the work of several upstream
projects and people, and it does not claim their code, binaries, patches, or
documentation as original.

## Upstream projects

### `gsm-sip-bridge` — Selvakn

- Repository: <https://github.com/selvakn/gsm-sip-bridge>
- Used as: the core VoWiFi (ePDG/strongSwan), IMS/SIP, SMS-over-IMS, PC/SC
  reader, and Web UI bridge. The verified deployment runs upstream version
  **8.29.0** from the pinned container image
  `ghcr.io/selvakn/gsm-sip-bridge@sha256:7f688598c1cbaccc431c15b47181d16cb4c6dc502453bd57b00cdff7136c5c8d`.
- License: **GPL-3.0**. The root `LICENSE` file is the GPL-3.0 text carried
  from this project.
- The reference setup uses the upstream `pcsc_reader` feature to make an
  ODU-hosted SIM look like a local PC/SC card reader. The patch in
  `patches/` is a change *to* this upstream project and remains subject to
  its GPL-3.0 license.
- No affiliation or endorsement is implied.

### Lucifer1590 / `JODU51642_SIP`

- Repository: <https://github.com/Lucifer1590/JODU51642_SIP>
- Used as: the starting point for the Raspberry Pi deployment bundle. The
  original project targets the JODU51642; this repository adapts it for the
  JODU52140's `lux_atc` AT interface, `pcsc_reader` path, dropbear SSH
  setup, and Jio outbound-call fix.
- Adapted or reused files include `deploy/at_proxy.py` (originally for
  `/dev/smd11` + `atcli`, rewritten here for SSH + flocked `lux_atc`),
  `deploy/container_entry.sh`, `deploy/start_container.sh` (hardened here
  with an image digest pin, patched-binary hash check, and no secret echo),
  `deploy/start_asterisk.sh`, `deploy/start_sms_api.sh`,
  `deploy/asterisk/` (Dockerfile and Asterisk configuration),
  `deploy/sms-api/`, `deploy/vpcd.conf`, and `deploy/xfrm.conf`.
- The Jio setup-`UPDATE` patch is archived unmodified at
  `patches/gsm-sip-bridge-8.29.0-jio-setup-update.patch`. The pinned release
  `v8.29.0-jio-update-fix.1` publishes the patch, SHA256SUMS, and the patched
  arm64 binary. This repository does **not** redistribute the binary; the Pi
  fetch script downloads the pinned release bundle and verifies both its
  SHA-256 (`a9c65df9bce56cfcde497e93d5016e47fea08681abeefb42bded163be4fac3ce`)
  and the extracted binary's SHA-256
  (`9a84f1dc19e20c8e7a5785fa3dee596b54b78976a9de474ea04711dc297e7b45`).
- License: **MIT**, copyright (c) 2026 odu_tools contributors. The license
  text is preserved at
  `third_party/Lucifer1590-JODU51642_SIP.LICENSE`.
- No affiliation or endorsement is implied.

### Frozenxc / `JioAF`

- Repository: <https://github.com/Frozenxc/JioAF>
- Used as: source for the JODU52140 `dropbearmulti` binary fetched by
  `scripts/odu/install_dropbear_52140.py` from
  `https://raw.githubusercontent.com/Frozenxc/JioAF/main/devices/52140/dropbearmulti`,
  and as device-support reference for the 52140 ODU. The binary is not stored
  in this repository; the installer verifies its SHA-256
  (`6e76f91ad0ee28757e3f220335a6ba48e270b9062adaf0084e4f3ab59c2ce916`)
  before installing it to `/persist/dropbearmulti`.
- License: **MIT**, copyright (c) 2026 Ishatgrepo. The license text is
  preserved at `third_party/Frozenxc-JioAF.LICENSE`. Dropbear itself is a
  separate upstream project by Matt Johnston; its license text is preserved
  at `third_party/dropbear.LICENSE` (also
  <https://github.com/mkj/dropbear>).
- No affiliation or endorsement is implied.

### slythel2 / `freepbx-arm64-install` and Asterisk

- Repository: <https://github.com/slythel2/freepbx-arm64-install>
- Used as: source of the precompiled Asterisk 22 arm64 Debian 12 build
  (`asterisk-22.12.0-build20`, asset
  `asterisk-22-current-arm64-debian12.tar.gz`) downloaded at image build
  time by `deploy/asterisk/Dockerfile`.
- License: repository is **Apache-2.0**; text preserved at
  `third_party/slythel2-freepbx-arm64-install.LICENSE`. Asterisk is a
  separate project by Sangoma/Digium and contributors; see
  <https://www.asterisk.org/> for its licensing terms.
- No affiliation or endorsement is implied.

### Other open-source software

This stack also depends on Debian, Raspberry Pi OS, Docker, strongSwan,
pcsc-lite, Python, and the Debian packages listed in the Dockerfiles. Thanks
to their maintainers. They are fetched from their normal distribution or
upstream channels and are not bundled in this repository.

## AI assistance

Transparency about how this repository was produced:

- **OpenCode** (<https://opencode.ai>) — the AI coding-agent harness used for
  the investigation, code and configuration changes, live test analysis, and
  documentation drafting.
- **DeepSeek** — the model **DeepSeek V4.1 Flash**, used through OpenCode for
  debugging the outbound-call failure, implementing/validating the deployment
  changes, analyzing test evidence, and writing these docs.

These tools are credited for their assistance; they are not affiliated with
this project or with any upstream project listed above. AI-generated output
can contain mistakes, so review and test everything on your own hardware.
The human operator remains responsible for what is deployed and published.

## Licensing summary

- The root `LICENSE` is **GPL-3.0**. Original documentation, scripts, and
  patches in this repository are provided under GPL-3.0, **except** files
  adapted from `Lucifer1590/JODU51642_SIP`, which remain available under the
  **MIT** license shown in `third_party/Lucifer1590-JODU51642_SIP.LICENSE`.
- `patches/gsm-sip-bridge-8.29.0-jio-setup-update.patch` is a derivative of
  `gsm-sip-bridge` (GPL-3.0); the upstream source is available at
  <https://github.com/selvakn/gsm-sip-bridge>.
- No third-party executable binaries are stored in this repository. Fetch
  scripts download them from their pinned upstream URLs and verify hashes.
- Full license texts: `LICENSE` and `third_party/*.LICENSE`.

Questions about licensing or attribution: open an issue in the repository
after the repository is published (avoid including any personal data or
secrets in the issue).

## Educational-use disclaimer

> [!CAUTION]
> 🔴 **For educational and self-hosted experimentation purposes only**, without
> warranty of any kind. Not affiliated with, endorsed by, or supported by
> Reliance Jio, Jio AirFiber, Quectel, Raspberry Pi, Asterisk/Sangoma, or any
> upstream project credited above. See
> [`start-here.md`](start-here.md#educational-purpose-disclaimer) for the
> full disclaimer.
