# -*- coding: utf-8 -*-
"""
Installe (ou retire) le démarrage automatique de Claude Pet avec Windows,
en créant un raccourci dans le dossier Démarrage de l'utilisateur courant.

    python installer_demarrage_auto.py            # installer
    python installer_demarrage_auto.py --remove    # désinstaller

Windows uniquement. Passe par PowerShell (WScript.Shell) pour créer le
raccourci .lnk, sans dépendance Python supplémentaire (pas de pywin32).
"""

import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "claude_pet.py")
SHORTCUT_NAME = "Claude Pet.lnk"


def startup_dir():
    appdata = os.environ.get("APPDATA")
    if not appdata:
        raise SystemExit("Variable d'environnement APPDATA introuvable "
                         "(ce script est Windows uniquement).")
    return os.path.join(appdata, "Microsoft", "Windows",
                        "Start Menu", "Programs", "Startup")


def pythonw_path():
    exe = sys.executable
    if exe.lower().endswith("python.exe"):
        cand = exe[:-len("python.exe")] + "pythonw.exe"
        if os.path.exists(cand):
            return cand
    return exe


def main():
    remove = "--remove" in sys.argv
    link_path = os.path.join(startup_dir(), SHORTCUT_NAME)

    if remove:
        if os.path.exists(link_path):
            os.remove(link_path)
            print("Raccourci de démarrage automatique retiré :", link_path)
        else:
            print("Aucun raccourci à retirer.")
        return

    ps = (
        "$ws = New-Object -ComObject WScript.Shell;"
        "$sc = $ws.CreateShortcut([Environment]::ExpandEnvironmentVariables('{link}'));"
        "$sc.TargetPath = [Environment]::ExpandEnvironmentVariables('{pyw}');"
        "$sc.Arguments = '\"{script}\"';"
        "$sc.WorkingDirectory = [Environment]::ExpandEnvironmentVariables('{here}');"
        "$sc.WindowStyle = 7;"
        "$sc.Description = 'Mascotte Claude Pet - Clawdy';"
        "$sc.Save()"
    ).format(link=link_path, pyw=pythonw_path(), script=SCRIPT, here=HERE)

    result = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
        capture_output=True, text=True,
    )
    if result.returncode != 0 or not os.path.exists(link_path):
        print("Échec de la création du raccourci :", result.stderr.strip())
        print("Alternative manuelle : Win+R -> shell:startup -> crée un "
             "raccourci vers pythonw.exe avec pour argument le chemin de "
             "claude_pet.py.")
        raise SystemExit(1)

    print("Démarrage automatique installé :", link_path)
    print("Clawdy se lancera à chaque ouverture de session Windows.")


if __name__ == "__main__":
    main()
