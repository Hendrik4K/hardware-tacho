# Installing Hardware Tacho – instructions for AI agents

You are an AI agent asked to install the **Hardware Tacho** Cinnamon applet for a user.
Everything runs as the normal user. **Never use sudo** – it is not needed and the installer refuses to run as root.

## 1. Check that it fits

```bash
echo "$XDG_CURRENT_DESKTOP"; command -v cinnamon && cinnamon --version
```

- Must be a **Cinnamon** session (output contains `Cinnamon`/`X-Cinnamon`). On GNOME, KDE, XFCE etc. stop and tell the user this applet is for Cinnamon only.
- GPU gauges only appear with an AMD Radeon card (`ls /sys/class/drm/card*/device/mem_info_vram_total`). Without one, tell the user that only the CPU and RAM gauges will be shown. This is expected, not an error.

## 2. Install

```bash
cd "$(mktemp -d)" \
  && curl -fsSL -O https://github.com/Hendrik4K/hardware-tacho/releases/latest/download/hardware-tacho-installer.sh \
                 -O https://github.com/Hendrik4K/hardware-tacho/releases/latest/download/SHA256SUMS \
  && sha256sum -c SHA256SUMS \
  && bash hardware-tacho-installer.sh --yes
```

`--yes` skips the single confirmation question. The script is plain bash and can be read before running it. The applet is packed as base64 after the line `__PAYLOAD_BELOW__`.

## 3. Verify

```bash
gsettings get org.cinnamon enabled-applets | grep -o "hw-tacho@Hendrik4K"
ls ~/.local/share/cinnamon/applets/hw-tacho@Hendrik4K/applet.js
gdbus call --session --dest org.Cinnamon.LookingGlass --object-path /org/Cinnamon/LookingGlass \
  --method org.Cinnamon.LookingGlass.GetErrorStack | grep -o "Loaded applet hw-tacho@Hendrik4K[^']*"
```

Expected: the UUID is in the panel list, the file exists, and the error stack shows `Loaded applet hw-tacho@Hendrik4K in … ms`.

## 4. Tell the user

- The gauges are on the panel (right side). Right-click them → *Configure* for settings.
- Do **not** restart Cinnamon. It is not needed, and it would close the user's session state.

## Undo

```bash
bash hardware-tacho-installer.sh --uninstall --yes
```

This removes the applet from the panel and deletes its files. User settings in `~/.config/cinnamon/spices/hw-tacho@Hendrik4K` are kept.

## Rules

- No sudo, no system package changes, no Cinnamon restart.
- Only change the panel if the user asked for the applet. Use `--no-panel` if they only want the files.
- If any check fails, stop and report the exact output instead of improvising.
