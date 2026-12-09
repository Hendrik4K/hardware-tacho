#!/usr/bin/env python3
"""Builds po/<uuid>.pot from applet.js (_("...")) and settings-schema.json/metadata.json.
Works like cinnamon-xlet-makepot, but needs only xgettext (no python3-polib)."""
import json, pathlib, subprocess, sys

root = pathlib.Path(__file__).resolve().parent.parent
uuid = "hw-tacho@Hendrik4K"
src = root / uuid / "files" / uuid
pot = src / "po" / f"{uuid}.pot"

subprocess.run(["xgettext", "--language=JavaScript", "--keyword=_", "--from-code=UTF-8",
                "--package-name", uuid, "--add-comments=TRANSLATORS",
                "-o", str(pot), "applet.js"], cwd=src, check=True)

strings = []
def add(s, where):
    if s and s not in [x for x, _ in strings]:
        strings.append((s, where))

meta = json.loads((src / "metadata.json").read_text())
add(meta["name"], "metadata.json->name")
add(meta["description"], "metadata.json->description")
schema = json.loads((src / "settings-schema.json").read_text())
for key, item in schema.items():
    for field in ("description", "tooltip"):
        add(item.get(field), f"settings-schema.json->{key}->{field}")
    for opt in (item.get("options") or {}):
        add(opt, f"settings-schema.json->{key}->options")

esc = lambda s: s.replace("\\", "\\\\").replace('"', '\\"')
existing = pot.read_text()
with pot.open("a") as f:
    for s, where in strings:
        if f'msgid "{esc(s)}"' in existing:
            continue
        f.write(f'\n#. {where}\nmsgid "{esc(s)}"\nmsgstr ""\n')
print(pot)
