# -*- coding: utf-8 -*-
"""
Hook Claude Code -> Claude Pet.
Écrit l'état de LA session courante dans ~/.claude/pet/sessions/<id>.json ;
la mascotte agrège tous les fichiers (plusieurs sessions peuvent tourner).

Appelé par les hooks de settings.json :
    python pet_hook.py hello      (SessionStart)
    python pet_hook.py working    (UserPromptSubmit, PreToolUse)
    python pet_hook.py waiting    (Notification : permission / attente)
    python pet_hook.py done       (Stop : réponse terminée)
    python pet_hook.py sleeping   (SessionEnd)

`ensure_pet_running` et `write_state` sont aussi importés par
`pet_watcher.py` (guetteur de l'app de bureau).

Ne doit JAMAIS bloquer ni faire échouer un hook : tout est avalé, exit 0.
"""

import json
import os
import socket
import subprocess
import sys
import time

LOCK_PORT = 47653   # doit correspondre à claude_pet.py
SESS_DIR = os.path.join(os.path.expanduser("~"), ".claude", "pet", "sessions")


def ensure_pet_running():
    """Lance la mascotte si elle n'est pas déjà active (test du port verrou)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("127.0.0.1", LOCK_PORT))
    except OSError:
        s.close()
        return            # déjà lancée
    s.close()             # libère le port avant de démarrer la mascotte
    script = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "claude_pet.py")
    pyw = sys.executable
    if pyw.lower().endswith("python.exe"):
        cand = pyw[:-len("python.exe")] + "pythonw.exe"
        if os.path.exists(cand):
            pyw = cand
    flags = 0x00000008 | 0x08000000  # DETACHED_PROCESS | CREATE_NO_WINDOW
    try:
        subprocess.Popen([pyw, script], creationflags=flags, close_fds=True)
    except Exception:
        pass


def write_state(sid, state):
    """Écrit l'état d'une session donnée de façon atomique (avec retries)."""
    os.makedirs(SESS_DIR, exist_ok=True)
    path = os.path.join(SESS_DIR, sid + ".json")
    payload = json.dumps({"state": state, "ts": time.time()})
    tmp = "%s.%d.%d.tmp" % (path, os.getpid(), time.perf_counter_ns())
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(payload)
    # os.replace peut lever PermissionError sous Windows si la mascotte
    # lit le fichier au même instant -> quelques tentatives.
    for _ in range(5):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            time.sleep(0.02)
    try:
        os.remove(tmp)
    except OSError:
        pass
    with open(path, "w", encoding="utf-8") as f:  # dernier recours
        f.write(payload)


def session_id():
    """session_id fourni par Claude Code sur stdin, sinon PID parent."""
    sid = ""
    try:
        if sys.stdin is not None and not sys.stdin.isatty():
            # octets bruts + utf-8-sig : évite le décodage cp1252 de Windows
            # et retire le BOM si le hook passe par PowerShell
            raw = sys.stdin.buffer.read().decode("utf-8-sig", "replace")
            raw = raw.strip()
            if raw:
                sid = str(json.loads(raw).get("session_id", ""))
    except Exception:
        sid = ""
    if not sid:
        sid = "p%d" % os.getppid()
    sid = "".join(c for c in sid if c.isalnum() or c in "-_")
    return sid[:64] or "default"


def main():
    state = sys.argv[1] if len(sys.argv) > 1 else "working"
    if state == "hello":
        # début de session Claude Code -> réveille la mascotte si besoin
        ensure_pet_running()
    write_state(session_id(), state)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
