# Terminal basics

This page is a five-minute survival guide for the terminal. You do not need
to become a Linux expert. You only need to know how to open a terminal, paste
a command, read the result, and edit one file with `nano`.

## What is a terminal?

A terminal (also called a shell or command line) is a window where you type
text commands instead of clicking buttons. On the Raspberry Pi it is the
`Terminal` application. When you connect from another computer with SSH, you
get the same kind of window remotely.

You will see a prompt like this:

```text
pi@jio-pi:~ $
```

The prompt tells you which user and computer you are on, and which folder you
are in. Type your command **after** the `$` and press Enter. The `$` itself is
not part of the command.

Some examples show `#` instead of `$`. A `#` prompt usually means you are
root (administrator). Be extra careful when the prompt is `#`.

## Opening a terminal

- **On the Pi with a monitor and keyboard:** click the terminal icon, or open
  the application menu and choose **Terminal**.
- **From Windows:** press `Win`, type `PowerShell`, open it, then run:

  ```powershell
  ssh pi@192.168.1.50
  ```

  Replace `pi` with your Pi username and `192.168.1.50` with your Pi's real
  address. The first time, SSH asks whether to trust the Pi's fingerprint;
  type `yes` and press Enter. Then type the Pi password (nothing appears
  while typing).
- **From macOS or Linux:** open Terminal and run the same `ssh` command.
- **If you changed the Pi's hostname** to `jio-pi`, some networks let you use
  `ssh pi@jio-pi.local` instead of an IP address.

To find the Pi's address while you are on the Pi itself, run:

```bash
hostname -I
```

The first address printed is usually the LAN address, for example
`192.168.1.50`.

## Copying and pasting

- **Windows Terminal / PowerShell:** select text with the mouse, then
  right-click to copy. To paste into the SSH window, right-click again (or
  press `Ctrl+Shift+V`).
- **Raspberry Pi desktop terminal:** select text and press `Ctrl+Shift+C` to
  copy, `Ctrl+Shift+V` to paste. A middle-click usually pastes.
- **PuTTY:** selecting text copies it automatically; right-click pastes.

When you copy a command from this documentation, copy the **whole block**,
including line breaks if it is a multi-line block. Paste it into the terminal
and press Enter.

> **Do not paste real passwords into a chat, issue, or AI assistant.** If a
> command needs a password, let the terminal prompt you for it.

## Typing passwords

When `sudo`, `ssh`, or a setup script asks for a password, the terminal shows
**nothing** — no dots, no stars. This is normal. Type the password and press
Enter. If you make a mistake, press Enter and try again.

## Stopping and scrolling

| Action | Keys |
|---|---|
| Stop the command that is currently running | `Ctrl+C` |
| Leave a long output viewer (`less`, a manual page, a log pager) | `q` |
| Scroll up/down in a terminal | mouse wheel, or `Shift+PageUp` / `Shift+PageDown` |
| Clear the screen | `Ctrl+L` |
| Recall an earlier command | Up arrow |
| Log out of an SSH session | `exit` |

## `sudo`: running one command as administrator

`sudo` means "run this one command with administrator rights". The guide uses
it for installing software, writing to `/opt`, and talking to Docker. When
prompted, type your Pi password (again, nothing appears).

If you see `sudo: command not found`, check for a typo. If you see
`permission denied`, you probably forgot `sudo` in front of the command.

## Editing a file with `nano`

The Pi guides ask you to edit a few text files. `nano` is the simplest
terminal editor:

1. Open the file, for example:

   ```bash
   sudo nano /opt/gsm-sip-bridge/.env
   ```

2. Move with the arrow keys. Delete with Backspace. Type normally.
3. When finished, press `Ctrl+O` (the letter O, not zero), then press Enter to
   confirm the file name.
4. Press `Ctrl+X` to exit.
5. If you change your mind, press `Ctrl+X`, then `N` when asked whether to
   save.

The bottom of the `nano` window always shows the available shortcuts. `^`
means the Ctrl key.

> **Tip:** if you get lost, press `Ctrl+X`, answer `N` (do not save), and
> start again. Nothing is changed until you save.

## Reading the output

- Lines beginning with `[ OK ]` or a green tick are good.
- Lines beginning with `[WARN]` are usually informational; read them.
- Lines beginning with `[FAIL]` or `ERROR` mean stop and fix that item.
- A long block of text ending with a dollar prompt means the command
  finished. Read the last few lines.
- If the terminal seems frozen, it may be waiting for a password, a `yes/no`
  answer, or a pager. Press Enter, answer the question, or press `q`.

## Common messages and what they mean

| Message | Meaning | What to do |
|---|---|---|
| `command not found` | The program is not installed, or you typed its name incorrectly. | Check the spelling; install the package from the Pi guide. |
| `No such file or directory` | The path is wrong, or an earlier step did not finish. | Check the path and repeat the previous step. |
| `Permission denied` | You need `sudo`, or a file mode is wrong. | Add `sudo` only if the guide says to; check the file permissions. |
| `Could not resolve host` | The Pi has no working internet/DNS. | Check the Pi's network and try `ping -c 2 github.com`. |
| `Connection refused` | A service is not running, or the port is wrong. | Check the service status and the port in the guide. |
| `Are you sure you want to continue connecting?` | First-time SSH fingerprint prompt. | Type `yes` and press Enter (only on your own LAN). |
| `Host key verification failed` | The Pi was reflashed or its address now belongs to another device. | Remove the old key with `ssh-keygen -R <address>` and reconnect. |

## Asking for help without leaking data

Before sharing a command output or screenshot, hide:

- phone numbers, IMSI, IMEI, SIM/account numbers;
- passwords, tokens, API keys, session cookies;
- private LAN/public IP addresses and hostnames;
- raw SMS contents and call logs.

Replace them with words like `REDACTED`, `919XXXXXXXXX`, or `192.168.1.10`.
Never share the files `.env`, `askpass.sh`, `config.toml`, or
`asterisk/pjsip.conf` — they contain live secrets.

Now continue with
[Chapter 1 of the Pi guide](pi-guide.md#chapter-1-get-the-pi-ready).
