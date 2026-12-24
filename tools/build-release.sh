#!/usr/bin/env bash
# Builds dist/hardware-tacho-installer.sh: install.sh with the applet and the compiled
# translations packed inside (one file, works offline), plus dist/SHA256SUMS.
set -euo pipefail
cd "$(dirname "$0")/.."
UUID="hw-tacho@Hendrik4K"
SRC="$UUID/files/$UUID"
python3 tools/make-pot.py >/dev/null
for po in "$SRC"/po/*.po; do msgmerge -q -U --backup=none "$po" "$SRC/po/$UUID.pot"; done
STAGE="$(mktemp -d)"; trap 'rm -rf "$STAGE"' EXIT
cp -r "$SRC" "$STAGE/$UUID"
for po in "$SRC"/po/*.po; do
    lang="$(basename "$po" .po)"
    mkdir -p "$STAGE/locale/$lang/LC_MESSAGES"
    msgfmt -c -o "$STAGE/locale/$lang/LC_MESSAGES/$UUID.mo" "$po"
done
mkdir -p dist
OUT="dist/hardware-tacho-installer.sh"
{ cat install.sh; echo "__PAYLOAD_BELOW__"; tar -C "$STAGE" --owner=0 --group=0 --sort=name -cz "$UUID" locale | base64 -w 76; } > "$OUT"
chmod +x "$OUT" install.sh
(cd dist && sha256sum hardware-tacho-installer.sh > SHA256SUMS)
cat dist/SHA256SUMS
