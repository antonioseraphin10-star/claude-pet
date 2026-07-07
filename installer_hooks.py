# -*- coding: utf-8 -*-
"""
Installe (ou retire) les hooks Claude Pet dans ~/.claude/settings.json.

    python installer_hooks.py            # installer
    python installer_hooks.py --remove   # désinstaller

- Fait une sauvegarde horodatée avant toute modification.
- Idempotent : relancer l'installation ne duplique rien.
- Ne touche à AUCUN autre hook (deuxième cerveau Obsidian, etc.).
"""

import json
import os
import shutil
import sys
import time

SETTINGS = os.path.join(os.path.expanduser("~"), ".claude", "settings.json")
PET_HOOK = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "pet_hook.py").replace("\\", "/")

# (événement Claude Code, état envoyé à la mascotte, matcher éventuel)
EVENTS = [
    ("SessionStart", "hello", None),
    ("UserPromptSubmit", "working", None),
    ("PreToolUse", "working", "*"),
    ("Notification", "waiting", None),
    ("Stop", "done", None),
    ("SessionEnd", "sleeping", None),
]


def is_pet_group(group):
    return any("pet_hook.py" in h.get("command", "")
               for h in group.get("hooks", []))


def main():
    remove = "--remove" in sys.argv

    if os.path.exists(SETTINGS):
        with open(SETTINGS, "r", encoding="utf-8") as f:
            settings = json.load(f)
        backup = SETTINGS + time.strftime(".bak-%Y%m%d-%H%M%S")
        shutil.copy2(SETTINGS, backup)
        print("Sauvegarde :", backup)
    else:
        settings = {}

    hooks = settings.setdefault("hooks", {})
    changed = 0

    for event, state, matcher in EVENTS:
        groups = hooks.setdefault(event, [])
        before = len(groups)
        groups[:] = [g for g in groups if not is_pet_group(g)]
        changed += before - len(groups)
        if not remove:
            group = {"hooks": [{
                "type": "command",
                "command": 'python "%s" %s' % (PET_HOOK, state),
            }]}
            if matcher:
                group["matcher"] = matcher
            groups.append(group)
            changed += 1
        if not groups:
            del hooks[event]

    with open(SETTINGS, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2, ensure_ascii=False)
        f.write("\n")

    if remove:
        print("Hooks Claude Pet retirés de", SETTINGS)
    else:
        print("Hooks Claude Pet installés dans", SETTINGS)
        print("Ils seront actifs pour les PROCHAINES sessions Claude Code.")


if __name__ == "__main__":
    main()
