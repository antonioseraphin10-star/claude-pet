# -*- coding: utf-8 -*-
"""
Guetteur invisible pour l'app de bureau Claude.

Ne fait QUE surveiller si le processus « claude.exe » (l'app de bureau)
tourne ou non — aucune fenêtre, aucune mascotte ici. Dès qu'il détecte
l'ouverture de l'app, il réveille Clawdy (`ensure_pet_running`) et lui fait
dire coucou. Quand l'app se ferme, il la fait s'endormir.

Prévu pour être lancé au démarrage de Windows (via
`installer_demarrage_auto.py`) : coût quasi nul, une vérification `tasklist`
toutes les 3 secondes.

    pythonw pet_watcher.py
"""

import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from pet_hook import ensure_pet_running, write_state  # noqa: E402

SESSION_ID = "desktop-app"
POLL_S = 3
CLOSE_GRACE_TICKS = 2   # ~6 s de confirmation avant de déclarer l'app fermée
CREATE_NO_WINDOW = 0x08000000


def claude_app_running():
    try:
        out = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq claude.exe", "/NH"],
            capture_output=True, text=True, timeout=5,
            creationflags=CREATE_NO_WINDOW,
        ).stdout
        return "claude.exe" in out.lower()
    except Exception:
        return False


def main():
    was_running = False
    absent_ticks = 0
    while True:
        running = claude_app_running()
        if running:
            absent_ticks = 0
            if not was_running:
                ensure_pet_running()
                write_state(SESSION_ID, "hello")
            was_running = True
        else:
            absent_ticks += 1
            if was_running and absent_ticks >= CLOSE_GRACE_TICKS:
                write_state(SESSION_ID, "sleeping")
                was_running = False
        time.sleep(POLL_S)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
