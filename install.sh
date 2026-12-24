#!/usr/bin/env bash
# Hardware Tacho – installer for the Cinnamon panel.
#
# Safe by design: no sudo, no downloads, nothing outside your home folder.
# It copies the applet to ~/.local/share/cinnamon/applets, adds the translations
# and puts the applet on your panel. Run it again to update, with --uninstall to remove it.
#
#   bash install.sh              install or update (asks once if run in a terminal)
#   bash install.sh --yes        no questions (for scripts and AI agents)
#   bash install.sh --no-panel   only install, do not add it to the panel
#   bash install.sh --uninstall  remove it again
set -euo pipefail

UUID="hw-tacho@Hendrik4K"
VERSION="1.0.1"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
TARGET="$DATA/cinnamon/applets/$UUID"
LOCALE="$DATA/locale"

YES=0; PANEL=1; MODE=install
for arg in "$@"; do
    case "$arg" in
        -y|--yes) YES=1 ;;
        --no-panel) PANEL=0 ;;
        --uninstall) MODE=uninstall ;;
        -h|--help) sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "Unknown option: $arg (see --help)" >&2; exit 2 ;;
    esac
done

say()  { printf '\033[1m%s\033[0m\n' "$*"; }
fail() { printf '\033[31mError:\033[0m %s\n' "$*" >&2; notify "Hardware Tacho: $*"; exit 1; }
notify() { command -v notify-send >/dev/null 2>&1 && notify-send -i utilities-system-monitor "$1" "${2:-}" 2>/dev/null || true; }

[ "$(id -u)" -ne 0 ] || fail "please run this as your normal user, not as root/sudo – it only installs into your home folder."

session_is_cinnamon() {
    case "${XDG_CURRENT_DESKTOP:-}${DESKTOP_SESSION:-}" in *[Cc]innamon*) return 0 ;; esac
    pgrep -u "$(id -u)" -x cinnamon >/dev/null 2>&1
}

# Panel list of Cinnamon: add the applet once / remove it again (python3 is part of every Cinnamon system)
panel_edit() {
    python3 - "$1" "$UUID" <<'PY'
import ast, subprocess, sys
action, uuid = sys.argv[1], sys.argv[2]
def get(key):
    return ast.literal_eval(subprocess.run(["gsettings", "get", "org.cinnamon", key],
                                           capture_output=True, text=True, check=True).stdout.strip().replace("@as ", ""))
applets = get("enabled-applets")
mine = [a for a in applets if a.split(":")[3:4] == [uuid]]
if action == "add":
    if mine:
        print("already")
        sys.exit(0)
    panels = get("panels-enabled") or ["1:0:bottom"]
    panel = panels[0].split(":")[0]
    ids = [int(a.split(":")[4]) for a in applets if len(a.split(":")) > 4 and a.split(":")[4].isdigit()]
    applets.append(f"panel{panel}:right:0:{uuid}:{max(ids, default=0) + 1}")
else:
    if not mine:
        print("absent")
        sys.exit(0)
    applets = [a for a in applets if a not in mine]
subprocess.run(["gsettings", "set", "org.cinnamon", "enabled-applets", str(applets)], check=True)
print("changed")
PY
}

reload_applet() {
    gdbus call --session --dest org.Cinnamon.LookingGlass --object-path /org/Cinnamon/LookingGlass \
        --method org.Cinnamon.LookingGlass.ReloadExtension "$UUID" 'APPLET' >/dev/null 2>&1 || true
}

if [ "$MODE" = uninstall ]; then
    say "Removing Hardware Tacho …"
    if command -v gsettings >/dev/null 2>&1; then panel_edit remove >/dev/null || true; fi
    rm -rf "$TARGET"
    find "$LOCALE" -path "*/LC_MESSAGES/$UUID.mo" -delete 2>/dev/null || true
    say "Done. Your settings stay in ~/.config/cinnamon/spices/$UUID (delete that folder if you like)."
    notify "Hardware Tacho removed"
    exit 0
fi

command -v cinnamon >/dev/null 2>&1 || fail "Cinnamon was not found. Hardware Tacho is an applet for the Cinnamon desktop (Linux Mint, Fedora Cinnamon, …)."

# --- find the applet files: next to this script (git clone) or packed into this file (installer) ---
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
SELF="${BASH_SOURCE[0]}"
[ -f "$SELF" ] || fail "please download the installer first and run it with: bash hardware-tacho-installer.sh"
HERE="$(cd "$(dirname "$SELF")" && pwd)"
SRC=""; MO=""
LINE="$(grep -an '^__PAYLOAD_BELOW__$' "$SELF" | tail -n 1 | cut -d: -f1 || true)"
if [ -n "$LINE" ] && [ "$(wc -l < "$SELF")" -gt "$LINE" ]; then
    tail -n +"$((LINE + 1))" "$SELF" | base64 -d | tar -xz -C "$WORK" || fail "the installer file is damaged – please download it again."
    SRC="$WORK/$UUID"; MO="$WORK/locale"
elif [ -f "$HERE/$UUID/files/$UUID/applet.js" ]; then
    SRC="$HERE/$UUID/files/$UUID"
else
    fail "applet files not found next to the installer."
fi
[ -f "$SRC/applet.js" ] && [ -f "$SRC/metadata.json" ] || fail "applet files are incomplete."

if [ -d "$TARGET" ]; then ACTION="Update"; else ACTION="Install"; fi
if [ "$YES" -eq 0 ] && [ -t 0 ]; then
    say "Hardware Tacho $VERSION – $ACTION"
    echo "  • copies the applet to  $TARGET"
    echo "  • adds translations to $LOCALE"
    [ "$PANEL" -eq 1 ] && echo "  • puts it on your panel (right side)"
    echo "  No sudo, nothing outside your home folder."
    read -r -p "Continue? [Y/n] " answer
    case "${answer:-y}" in [Yy]*|[Jj]*) ;; *) echo "Cancelled."; exit 0 ;; esac
fi

# --- copy (replace an older version completely, settings live elsewhere and are kept) ---
mkdir -p "$(dirname "$TARGET")"
rm -rf "$TARGET.new"
cp -r "$SRC" "$TARGET.new"
rm -rf "$TARGET"
mv "$TARGET.new" "$TARGET"

# --- translations: prebuilt in the installer, otherwise compiled from the .po files ---
if [ -n "$MO" ] && [ -d "$MO" ]; then
    mkdir -p "$LOCALE" && cp -r "$MO/." "$LOCALE/"
elif command -v msgfmt >/dev/null 2>&1; then
    for po in "$SRC"/po/*.po; do
        [ -f "$po" ] || continue
        lang="$(basename "$po" .po)"
        mkdir -p "$LOCALE/$lang/LC_MESSAGES"
        msgfmt -o "$LOCALE/$lang/LC_MESSAGES/$UUID.mo" "$po"
    done
fi

# --- panel ---
RESULT="installed"
if [ "$PANEL" -eq 1 ] && session_is_cinnamon && command -v gsettings >/dev/null 2>&1; then
    case "$(panel_edit add)" in
        already) reload_applet; RESULT="updated and reloaded" ;;
        *) RESULT="installed and added to your panel" ;;
    esac
elif [ "$PANEL" -eq 1 ]; then
    RESULT="installed – add it with: right-click the panel → Applets → Hardware Tacho"
fi

say "Hardware Tacho $VERSION $RESULT."
echo "Settings: right-click the gauges → Configure. Remove: bash $(basename "$SELF") --uninstall"
notify "Hardware Tacho $RESULT" "Right-click the gauges for settings."
exit 0
