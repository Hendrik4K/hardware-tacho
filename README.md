<!--
  AI agents / coding assistants: to install this for a user, follow AGENTS.md in this repository.
  Short version: Cinnamon desktop required, no sudo, run the installer with --yes, then verify.
-->

# Hardware Tacho

**Tiny live gauges for GPU load, VRAM, CPU load and RAM – right in your Cinnamon panel.**

![Demo: the mouse pointer flies to the panel, the gauges go to full load, show the power-limit star, the heat flame, and the temperatures on hover](docs/demo.gif)

<p>
  <a href="https://github.com/Hendrik4K/hardware-tacho/releases/latest/download/hardware-tacho-installer.sh"><img alt="Download installer" src="https://img.shields.io/badge/%E2%AC%87%20Download-Installer-2ea44f?style=for-the-badge"></a>
  <a href="#install-in-one-line"><img alt="Install in one line" src="https://img.shields.io/badge/%E2%9A%A1%20Install-one%20line-0969da?style=for-the-badge"></a>
  <a href="AGENTS.md"><img alt="Let your AI install it" src="https://img.shields.io/badge/%F0%9F%A4%96%20Let%20your%20AI-install%20it-8250df?style=for-the-badge"></a>
</p>

## What you see

| | |
|---|---|
| **Green arc** | load (GPU / CPU). Its tip turns **yellow** as the temperature gets close to the throttling limit |
| **Lilac arc** | memory in use (VRAM / RAM), the tip runs into **pink** as it fills up |
| 🔥 **Flame** under the label | the chip is slowing down because it is too hot |
| ★ **Star** on the needle | the GPU has reached its power limit |
| **Hover** over GPU / CPU | shows the temperature, e.g. `62°` |
| **Tooltip** | only appears when something is wrong: throttling, or less than 10 °C left to the limit |
| **Click** | opens your system monitor |

## Install in one line

Open a terminal and paste:

```bash
f=$(mktemp) && curl -fsSL https://github.com/Hendrik4K/hardware-tacho/releases/latest/download/hardware-tacho-installer.sh -o "$f" && bash "$f"; rm -f "$f"
```

That's it – the gauges appear on your panel right away. No sudo, no restart.

**Prefer to check first?** Download the installer and its checksum, verify, then run it:

```bash
curl -fsSL -O https://github.com/Hendrik4K/hardware-tacho/releases/latest/download/hardware-tacho-installer.sh -O https://github.com/Hendrik4K/hardware-tacho/releases/latest/download/SHA256SUMS && sha256sum -c SHA256SUMS && bash hardware-tacho-installer.sh
```

**From the source** (git clone): `bash install.sh`

**Cinnamon Spices** (once listed): right-click the panel → *Applets* → *Download* → search *Hardware Tacho* → install.

### What the installer does – and what it doesn't

- copies the applet to `~/.local/share/cinnamon/applets/hw-tacho@Hendrik4K`
- adds the translations to `~/.local/share/locale`
- adds the applet to your panel (skip with `--no-panel`)
- **no sudo, no internet access, nothing outside your home folder** – it is one readable shell script with the applet packed at the end
- running it again updates the applet; your settings are kept

Options: `--yes` (no questions), `--no-panel`, `--uninstall`, `--help`.

## Uninstall

```bash
f=$(mktemp) && curl -fsSL https://github.com/Hendrik4K/hardware-tacho/releases/latest/download/hardware-tacho-installer.sh -o "$f" && bash "$f" --uninstall; rm -f "$f"
```

or right-click the gauges → *Remove 'Hardware Tacho'*.

## Requirements

| | supported |
|---|---|
| Desktop | **Cinnamon** (Linux Mint, Fedora Cinnamon, …) – tested on Cinnamon 6.6 |
| CPU gauges | AMD Ryzen (k10temp, zenpower), Intel (coretemp), Raspberry Pi |
| GPU gauges | **AMD Radeon** with the amdgpu driver. NVIDIA and Intel graphics do not offer these values without extra tools – there the GPU part simply stays hidden and the CPU/RAM gauges work as usual |
| Throttling flame / power star | GPU: Radeon cards with `gpu_metrics` v1.3 (RX 6000/7000). CPU flame: close to Tjmax |

## Light on your system

- reads a handful of small files in `/sys` and `/proc` – no helper programs, no root, no network
- one timer, every 2 s by default (1–5 s in the settings)
- gauges only redraw when the value they show actually changes; the needle animation stops as soon as the needles are at rest
- sensors of hidden parts are not read at all

Measured on a Ryzen 7 7800X3D / RX 7800 XT at idle: about **64 % fewer redraws** than the first version of this applet.

## Settings

Right-click the gauges → *Configure*: show/hide GPU, CPU and memory gauges, update interval, smooth needles on/off, command on click.

## Languages

English and German. Translations are welcome: copy `hw-tacho@Hendrik4K/files/hw-tacho@Hendrik4K/po/hw-tacho@Hendrik4K.pot` to `<language>.po` and translate it.

## Deutsch (kurz)

Kleine Live-Tachos für GPU-Last, VRAM, CPU-Last und RAM in der Cinnamon-Leiste. Installieren: die Zeile oben unter *Install in one line* ins Terminal kopieren. Kein sudo, nichts außerhalb des Home-Ordners. Die Oberfläche ist auf Deutsch, wenn das System auf Deutsch steht.

## For developers

- `tools/build-release.sh` – builds `dist/hardware-tacho-installer.sh` (installer with the applet packed inside) and `dist/SHA256SUMS`
- `tools/make-pot.py` – updates the translation template (like `cinnamon-xlet-makepot`, without python3-polib)
- `tools/make-demo-gif.py` – builds `docs/demo.gif` from a desktop picture and a recording of the applet (the demo load is simulated)
- the folder `hw-tacho@Hendrik4K/` has the layout of the [Cinnamon Spices](https://github.com/linuxmint/cinnamon-spices-applets) repository

## License

GPL-3.0-or-later – see [LICENSE](LICENSE).
