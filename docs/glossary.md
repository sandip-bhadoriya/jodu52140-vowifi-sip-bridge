# Glossary

Plain-language explanations of the words used in this project. You do not
need to memorise them; come back here whenever a guide uses a term you do not
know.

## Devices and roles

| Term | What it means |
|---|---|
| **ODU** (Outdoor Unit) | The Jio AirFiber box that holds the SIM and connects your home to Jio. In this project it is the **JODU52140**. |
| **JODU52140** | The specific AirFiber model this project supports (Quectel RG520F-JO modem / SDX65 chip). Commands and file paths here assume this model. |
| **Raspberry Pi** | A small, cheap, always-on computer. It runs the phone system in this project. Pi 4 or Pi 5, 64-bit. |
| **Softphone** | An app that turns your PC or mobile into a SIP telephone (for example Linphone, Zoiper, MicroSIP). |
| **SIM / USIM** | The small chip from Jio that identifies your mobile line. It stays in the ODU. |
| **Router / LAN** | Your home network. "LAN" means Local Area Network — devices on the same home network. |

## Calls and telephony

| Term | What it means |
|---|---|
| **VoWiFi** | Voice over Wi-Fi. Making phone calls through an internet connection instead of the mobile voice network. |
| **VoLTE** | Voice over LTE. Calls carried over the 4G/5G data network. |
| **SIP** | Session Initiation Protocol. The standard language phones and phone systems use to set up and end calls. |
| **RTP** | Real-time Transport Protocol. Carries the actual audio of a call. |
| **PBX** | Private Branch Exchange. A small phone system. Here it is **Asterisk**. |
| **Asterisk** | Free, open-source phone system software. It connects your softphone to the bridge. |
| **Extension** | A short internal number for a phone. This project uses `1001` for your softphone. |
| **Trunk** | The connection between two phone systems. Here the trunk `gsmbridge` links Asterisk to the bridge. |
| **Codec** | The method used to compress audio (for example G.722, ulaw, alaw). Both ends must support the same codec. |
| **MSISDN** | The technical name for your own mobile phone number. |
| **PSTN** | Public Switched Telephone Network — the ordinary mobile/landline phone network. |

## Mobile network and SIM

| Term | What it means |
|---|---|
| **IMSI** | International Mobile Subscriber Identity. A 15-digit number stored on the SIM that identifies your subscription. **Private.** |
| **IMEI** | International Mobile Equipment Identity. A 15-digit number identifying the modem/phone hardware. **Private.** |
| **MCC** | Mobile Country Code. For India it is `405`. |
| **MNC** | Mobile Network Code. Identifies the operator within a country. For Jio it is normally the 3 digits after `405` in your IMSI. |
| **APN** | Access Point Name. The setting that tells the SIM how to reach the internet. This project does **not** change it. |
| **IMS** | IP Multimedia Subsystem. The carrier system that handles VoWiFi/VoLTE calls and SMS over data. |
| **ePDG** | Evolved Packet Data Gateway. The carrier's secure entry point for VoWiFi. |
| **IPsec / IKEv2** | The encryption used to build a secure tunnel to the carrier's ePDG. |
| **AT command** | A short text command used to talk to a modem/SIM (for example `AT+CIMI` returns the IMSI). |

## Linux, networking, and tools

| Term | What it means |
|---|---|
| **Terminal / shell** | A text window where you type commands. See [`terminal-basics.md`](terminal-basics.md). |
| **SSH** | Secure Shell. A way to log in to another computer (here, the Pi or the ODU) over the network with encryption. |
| **Telnet** | An older, unencrypted remote-login protocol. The stock ODU uses it on port 23. |
| **Dropbear** | A small SSH server. This project adds it to the ODU so the Pi can log in securely. |
| **PTY** | Pseudo-terminal. A pretend serial port created in software. `at_proxy.py` exposes one as `ttyODU`. |
| **`ttyODU`** | The virtual device on the Pi that the bridge container uses to send AT commands to the ODU. |
| **Docker** | Software that runs apps in isolated "containers". This project runs Asterisk and the bridge in containers. |
| **Container** | A packaged, isolated running app. Easier to install and remove than software installed directly on the system. |
| **Image** | The saved template a container is created from. |
| **systemd / service** | Linux's background-service manager. `gsm-at-proxy.service` is a systemd service. |
| **Kernel module** | A driver loaded into the Linux kernel. This project needs `xfrm_user` and `xfrm_interface` for IPsec. |
| **Port** | A numbered channel on a computer. For example, SIP uses UDP `5060`, the Web UI uses TCP `8080`. |
| **Firewall** | Software that allows or blocks network traffic. |
| **Hash / SHA-256** | A fingerprint of a file. If the hash matches, the file is exactly the expected one. Used to check downloads. |
| **`sudo`** | "Run this command as administrator." |
| **`nano`** | A simple text editor used in the terminal. |
| **`.env` file** | A plain-text file of settings/passwords read by programs. **Private.** |

## This project's parts

| Term | What it means |
|---|---|
| **`gsm-sip-bridge`** | The main program that builds the VoWiFi tunnel, registers with Jio's IMS, and bridges SIP calls and SMS. |
| **Bridge** | Short for `gsm-sip-bridge`. |
| **Patched binary** | A modified copy of the bridge program that fixes Jio calls dropping at answer time. Downloaded and hash-checked by a script. |
| **`at_proxy.py`** | A small helper on the Pi that relays AT commands to the ODU over SSH. |
| **`vowifi-usim-bridge`** | A helper inside the bridge container that turns the ODU's SIM into a virtual card reader. |
| **PC/SC** | The standard way software talks to smart cards/SIMs. The bridge sees the SIM as reader `pcsc0`. |
| **`pcsc0`** | The name the bridge gives to your SIM line. You will see it in the Web UI. |
| **Web UI** | The bridge's web page on port `8080`, used to check status and send SMS. LAN-only. |
| **SMS API** | An optional small service on port `8090` that lets other programs send SMS. Not needed for calling. |

If a term is still unclear, open an issue after the repository is published —
but never include personal data or secrets.
