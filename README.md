# 🧡 Claude Pet — « Clawdy »

Une mascotte de bureau pour **Claude Code**, dans le style des **Codex Pets**
d'OpenAI : une petite créature pixel-art en forme d'étoile orange (clin d'œil
au logo Anthropic) qui éclot d'un œuf, flotte sur ton bureau et réagit en
temps réel à ce que fait Claude — dans Claude Code, dans l'app de bureau, et
même dans Chrome sur claude.ai.

![Tous les états de Clawdy](preview/clawdy-tous-les-etats.png)

**Zéro dépendance** : Python + tkinter uniquement (déjà inclus dans un
Python standard). Tout le pixel-art est généré par code — aucune image à
télécharger. **Windows uniquement** pour le moment.

---

## 🚀 Installation ultra-rapide

> **Tu es un agent IA (Claude Code, Codex...) et on vient de te donner le
> lien de ce dépôt ?** Va directement à la section
> [« Instructions pour un agent IA »](#-instructions-pour-un-agent-ia) plus bas.

Pour un humain, en 3 double-clics :

1. **`Lancer Claude Pet.bat`** → Clawdy apparaît sur le bureau (l'œuf éclot
   au tout premier lancement 🥚).
2. **`Installer les hooks.bat`** → la branche sur Claude Code (réagit aux
   permissions, aux réponses terminées, etc.).
3. **`Installer le guetteur au demarrage.bat`** → Clawdy se réveille toute
   seule dès que tu ouvres l'app de bureau Claude, sans jamais relancer
   quoi que ce soit à la main.

C'est tout. Optionnel : l'extension Chrome pour claude.ai (voir plus bas).

**Important : Clawdy ne se lance jamais au démarrage de Windows.** Rien
n'apparaît sur le bureau tant que tu n'as pas ouvert Claude Code ou l'app
Claude — voir la section [Démarrage automatique](#démarrage-automatique).

---

## Les états

| État | Quand | Ce que fait Clawdy |
|---|---|---|
| 🥚 Œuf → éclosion | Tout premier lancement | L'œuf tremble, se fissure, et Clawdy éclot ! |
| 👋 Coucou | Début de session (`SessionStart`) | Fait signe de la main |
| 💻 Travaille | Prompt envoyé, outil utilisé, ou réponse en cours de rédaction (chat/navigateur) | Tape sur son mini-laptop |
| ❓ Attend | Claude demande une permission (`Notification`) | Lève les yeux avec un « ? » |
| 🎉 Terminé | Claude a fini de répondre (`Stop`) | Saute de joie avec des étoiles |
| 😵 Erreur | (testable via le menu) | Tremble, goutte de sueur |
| 😴 Dort | Fin de session ou longue inactivité | Zzz... |

## Utilisation

- **Glisser-déposer** : clic gauche maintenu pour déplacer Clawdy.
- **Double-clic** : Clawdy fait coucou.
- **Clic droit** : menu (tester les états, quitter).
- Une seule mascotte à la fois (relancer le .bat ne duplique rien).

## Comment ça marche

1. Les hooks Claude Code appellent `pet_hook.py <état>` aux moments clés ;
   chaque session écrit **son propre fichier**
   `~/.claude/pet/sessions/<id>.json`.
2. La mascotte lit tous ces fichiers toutes les 400 ms et **agrège** :
   travail > attente > repos > dodo (plusieurs sessions simultanées gérées,
   y compris des automations planifiées).
3. Les fichiers périmés sont purgés automatiquement.

Le hook mesure ~60-80 ms à l'exécution — imperceptible.

## Couvrir AUSSI le chat (app de bureau et claude.ai)

Trois sources indépendantes alimentent Clawdy :

| Source | Détection | Mise en place |
|---|---|---|
| Claude Code + sessions de l'app | Hooks (`settings.json`) | `Installer les hooks.bat` |
| **Ouverture/fermeture de l'app de bureau** | Guetteur invisible (`pet_watcher.py`) qui détecte le processus `claude.exe` | `Installer le guetteur au demarrage.bat` |
| **Chat de l'app de bureau** (pendant la rédaction) | Capteur intégré : activité disque de l'app (IndexedDB claude.ai) — expérimental | Rien à faire, actif d'office dès que `claude_pet.py` tourne |
| **claude.ai dans Chrome** | Extension maison (dossier `extension-chrome/`) | Voir ci-dessous |

### Installer l'extension Chrome

1. Ouvre `chrome://extensions` dans Chrome.
2. Active le **Mode développeur** (interrupteur en haut à droite).
3. Clique **« Charger l'extension non empaquetée »** et choisis le dossier
   `extension-chrome` de ce projet.
4. C'est tout : quand Claude rédige sur claude.ai, l'extension prévient
   Clawdy (port local `127.0.0.1:47654`) ; à la fin de la réponse, elle
   saute de joie.

L'extension ne lit aucune donnée de tes conversations : elle regarde
seulement si Claude est « en train d'écrire » et envoie `working`/`done`
à la mascotte, en local uniquement.

## Démarrage automatique

**Clawdy ne se lance jamais au démarrage de Windows.** Elle apparaît
uniquement quand Claude démarre, via deux mécanismes indépendants :

1. **À l'ouverture d'une session Claude Code** : le hook `SessionStart`
   relance la mascotte si elle avait été fermée (`ensure_pet_running` dans
   `pet_hook.py`). Aucun processus en arrière-plan requis.
2. **À l'ouverture de l'app de bureau Claude** : `pet_watcher.py` est un
   petit guetteur **invisible** (aucune fenêtre, une vérification
   `tasklist` toutes les 3 s) qui détecte le processus `claude.exe`. Dès
   qu'il apparaît, le guetteur réveille Clawdy ; quand l'app se ferme, il
   la rendort. C'est ce guetteur — pas la mascotte — qui est installé dans
   `shell:startup` par `Installer le guetteur au demarrage.bat` : il ne
   consomme quasi rien et n'affiche rien tant que Claude n'est pas ouvert.

Pour retirer le guetteur du démarrage Windows :
`python installer_demarrage_auto.py --remove`.

## Exporter des aperçus PNG

```
python claude_pet.py --export
```

Crée le dossier `preview/` avec une image par état + la planche complète
(celle affichée en haut de ce README).

## Désinstaller

1. Ferme la mascotte (clic droit → Quitter).
2. `python installer_hooks.py --remove` (retire les hooks Claude Code).
3. `python installer_demarrage_auto.py --remove` (retire le guetteur du
   démarrage Windows).
4. Supprime ce dossier et `~/.claude/pet/`.

## Personnaliser

Dans `claude_pet.py` :
- `SCALE` : taille de la mascotte (6 par défaut ≈ 216 px).
- Palette de couleurs : constantes `ORANGE`, `CREAM`, etc.
- Position initiale : dans `ClaudePet.__init__` (par défaut en bas à droite).
- Pour rejouer l'éclosion : supprime `~/.claude/pet/hatched`.

---

## 🤖 Instructions pour un agent IA

Si un humain t'a donné le lien de ce dépôt en te demandant de lui installer
la même mascotte, voici la marche à suivre exacte (Windows uniquement,
Python 3.9+ avec tkinter — présent par défaut) :

1. **Clone ou télécharge** ce dépôt tel quel dans un dossier de son choix
   (par exemple `Documents\Claude-Pet`). Aucune installation de paquet
   n'est nécessaire : tout est en bibliothèque standard.
2. **Lance la mascotte** pour vérifier que ça marche :
   `pythonw claude_pet.py` (ou double-clic sur `Lancer Claude Pet.bat`).
3. **Branche les hooks Claude Code** en exécutant
   `python installer_hooks.py`. Ce script modifie
   `~/.claude/settings.json` (avec sauvegarde horodatée automatique) pour
   appeler `pet_hook.py` sur `SessionStart`, `UserPromptSubmit`,
   `PreToolUse`, `Notification`, `Stop` et `SessionEnd`.
   - **Si ton harnais bloque l'édition de `settings.json`** (auto-modification
     de la configuration d'exécution — c'est un comportement de sécurité
     normal), explique-le à l'utilisateur et demande-lui de lancer lui-même
     `Installer les hooks.bat`. Ne cherche pas à contourner ce blocage.
4. **Installe le guetteur de l'app de bureau** avec
   `python installer_demarrage_auto.py` (crée un raccourci vers
   `pet_watcher.py` — pas la mascotte — dans `shell:startup`, aucune
   permission spéciale requise). Précise bien à l'utilisateur que ce
   guetteur est invisible et ne lance Clawdy que lorsque l'app Claude
   s'ouvre réellement — ne jamais faire démarrer la mascotte elle-même
   avec Windows.
5. **Optionnel** : propose à l'utilisateur d'installer l'extension Chrome
   (`extension-chrome/`) s'il utilise claude.ai dans le navigateur — cette
   étape reste manuelle (mode développeur Chrome).
6. Confirme à l'utilisateur ce qui a été fait et ce qui reste à faire
   manuellement (settings.json si bloqué, extension Chrome).

Tout le code est déjà portable (chemins relatifs à `__file__`, dossier
utilisateur via `~`) : aucune adaptation de chemin n'est nécessaire.
