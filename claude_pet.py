# -*- coding: utf-8 -*-
"""
Claude Pet — « Clawdy », la mascotte de bureau pour Claude Code.
Inspirée des Codex Pets : une petite créature pixel-art qui éclot d'un œuf,
vit sur ton bureau et réagit à l'activité de Claude Code (via des hooks).

Zéro dépendance : Python + tkinter uniquement. Tout le pixel-art est généré par code.

Usage :
    pythonw claude_pet.py            # lance la mascotte
    python  claude_pet.py --export   # exporte des PNG d'aperçu dans ./preview/
"""

import json
import os
import socket
import sys
import threading
import time
import tkinter as tk
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# ---------------------------------------------------------------- constantes

W, H = 36, 34          # taille de la grille pixel
SCALE = 6              # zoom (fenêtre = W*SCALE x H*SCALE)
TICK_MS = 120          # durée d'un tick d'animation
MAGIC = "#010203"      # couleur rendue transparente par Windows

STATE_DIR = os.path.join(os.path.expanduser("~"), ".claude", "pet")
SESS_DIR = os.path.join(STATE_DIR, "sessions")
HATCH_FILE = os.path.join(STATE_DIR, "hatched")
LOCK_PORT = 47653      # garde anti-double-lancement
HTTP_PORT = 47654      # capteurs externes (extension Chrome, etc.)
ALLOWED_EXT_STATES = {"working", "waiting", "done", "hello",
                      "error", "sleeping"}

# Palette « Claude » (orange Anthropic + crème)
ORANGE = "#D97757"
ORANGE_L = "#EDA283"
ORANGE_D = "#8C4A33"
WHITE = "#FFFFFF"
INK = "#3B2E28"
BLUSH = "#F2AE93"
CREAM = "#F5F1E8"
CREAM_D = "#D9D2C0"
YELLOW = "#F5C24B"
BLUE = "#8FC7E8"
GRAY = "#9AA0A6"
GRAY_D = "#63676C"

CX, CY = 18, 19        # centre du corps
R = 8                  # rayon du corps

# durées (secondes)
TRANSIENT_S = 6        # durée des états transitoires (hello / done / error)
WORKING_STALE_S = 30 * 60     # « working » sans nouvelle -> repos
SLEEP_STALE_S = 2 * 60 * 60   # session sans nouvelle -> oubliée (fichier purgé)
SLEEP_PRUNE_S = 10 * 60       # fichier « sleeping » purgé après 10 min


# ------------------------------------------------------------ mini moteur px

def new_grid():
    return [[None] * W for _ in range(H)]


def px(g, x, y, c):
    if 0 <= x < W and 0 <= y < H:
        g[y][x] = c


def ellipse(g, cx, cy, rx, ry, c):
    for y in range(cy - ry, cy + ry + 1):
        for x in range(cx - rx, cx + rx + 1):
            if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1.15:
                px(g, x, y, c)


def rays(g, cx, cy, rx, ry, c):
    """Pointes de l'étoile autour du corps (clin d'œil au logo Anthropic)."""
    # pointe du haut
    for x in range(cx - 1, cx + 2):
        px(g, x, cy - ry - 1, c)
    px(g, cx, cy - ry - 2, c)
    px(g, cx, cy - ry - 3, c)
    # gauche / droite
    for dy in (-1, 0, 1):
        px(g, cx - rx - 1, cy + dy, c)
        px(g, cx + rx + 1, cy + dy, c)
    px(g, cx - rx - 2, cy, c)
    px(g, cx + rx + 2, cy, c)
    # diagonales
    k = 6
    for i in (1, 2):
        px(g, cx - k - i, cy - k - i, c)   # haut-gauche
        px(g, cx + k + i, cy - k - i, c)   # haut-droite
    for i in (1,):
        px(g, cx - k - i, cy + k + i - 1, c)  # bas-gauche (discret)
        px(g, cx + k + i, cy + k + i - 1, c)  # bas-droite


def eyes(g, cx, cy, kind="open", pupil=(0, 0)):
    for side in (-1, 1):
        ex, ey = cx + side * 3, cy - 2
        if kind == "open":
            for x in (ex - 1, ex):
                for y in (ey - 1, ey, ey + 1):
                    px(g, x, y, WHITE)
            if pupil[0] < 0:
                pcol = ex - 1
            elif pupil[0] > 0:
                pcol = ex
            else:
                pcol = ex if side == -1 else ex - 1  # regard centré (vers toi)
            prow = ey - 1 if pupil[1] < 0 else ey
            px(g, pcol, prow, INK)
            px(g, pcol, prow + 1, INK)
        elif kind == "closed":
            px(g, ex - 1, ey, INK)
            px(g, ex, ey, INK)
        elif kind == "happy":       # yeux fermés contents  ∩ ∩
            px(g, ex - 1, ey, INK)
            px(g, ex, ey - 1, INK)
            px(g, ex + 1, ey, INK)
        elif kind == "sad":         # yeux peinés  > <
            inner = ex - side
            outer = ex + side
            px(g, outer, ey - 1, INK)
            px(g, inner, ey, INK)
            px(g, outer, ey + 1, INK)


def mouth(g, cx, cy, kind="smile"):
    my = cy + 3
    if kind == "smile":
        px(g, cx - 1, my - 1, INK)
        px(g, cx, my, INK)
        px(g, cx + 1, my - 1, INK)
    elif kind == "frown":
        px(g, cx - 1, my, INK)
        px(g, cx, my - 1, INK)
        px(g, cx + 1, my, INK)
    elif kind == "open":
        for x in (cx - 1, cx, cx + 1):
            px(g, x, my - 1, INK)
        px(g, cx, my, INK)
    elif kind == "o":
        px(g, cx, my - 1, INK)
        px(g, cx, my, INK)


def character(dy=0, dx=0, eye="open", pupil=(0, 0), mo="smile",
              arms="down", blush=True, squash=0):
    g = new_grid()
    cx, cy = CX + dx, CY + dy
    rx, ry = R + squash, R - squash
    rays(g, cx, cy, rx, ry, ORANGE)
    ellipse(g, cx, cy, rx, ry, ORANGE_D)
    ellipse(g, cx, cy, rx - 1, ry - 1, ORANGE)
    # reflet
    px(g, cx - 3, cy - 5, ORANGE_L)
    px(g, cx - 4, cy - 4, ORANGE_L)
    px(g, cx - 2, cy - 5, ORANGE_L)
    # pieds
    for x in (cx - 4, cx - 3, cx + 3, cx + 4):
        px(g, x, cy + ry + 1, ORANGE_D)
    # bras
    if arms == "down":
        for side in (-1, 1):
            px(g, cx + side * (rx + 1), cy + 3, ORANGE_D)
            px(g, cx + side * (rx + 1), cy + 4, ORANGE_D)
    elif arms == "up":
        for side in (-1, 1):
            px(g, cx + side * (rx + 1), cy - 3, ORANGE_D)
            px(g, cx + side * (rx + 2), cy - 4, ORANGE_D)
    elif arms == "wave_hi":
        px(g, cx - (rx + 1), cy + 3, ORANGE_D)
        px(g, cx - (rx + 1), cy + 4, ORANGE_D)
        px(g, cx + rx + 1, cy - 3, ORANGE_D)
        px(g, cx + rx + 2, cy - 4, ORANGE_D)
    elif arms == "wave_lo":
        px(g, cx - (rx + 1), cy + 3, ORANGE_D)
        px(g, cx - (rx + 1), cy + 4, ORANGE_D)
        px(g, cx + rx + 1, cy - 2, ORANGE_D)
        px(g, cx + rx + 2, cy - 2, ORANGE_D)
    eyes(g, cx, cy, eye, pupil)
    mouth(g, cx, cy, mo)
    if blush:
        px(g, cx - 6, cy + 1, BLUSH)
        px(g, cx + 6, cy + 1, BLUSH)
    return g, cx, cy


def add_laptop(g, cx, cy, hand):
    """Petit laptop devant Clawdy (vu de dos, avec une étoile orange sur le capot)."""
    top, bot = cy + 3, cy + 7
    for y in range(top, bot + 1):
        for x in range(cx - 6, cx + 7):
            px(g, x, y, GRAY)
    for x in range(cx - 6, cx + 7):
        px(g, x, top, GRAY_D)
        px(g, x, bot, GRAY_D)
    for y in range(top, bot + 1):
        px(g, cx - 6, y, GRAY_D)
        px(g, cx + 6, y, GRAY_D)
    # logo étoile sur le capot
    px(g, cx, cy + 5, ORANGE)
    px(g, cx - 1, cy + 5, ORANGE)
    px(g, cx + 1, cy + 5, ORANGE)
    px(g, cx, cy + 4, ORANGE)
    px(g, cx, cy + 6, ORANGE)
    # petites mains qui tapent
    hx = cx - 3 if hand == 0 else cx + 3
    px(g, hx, cy + 2, ORANGE_D)
    px(g, hx + (1 if hand else -1), cy + 2, ORANGE_D)


def add_zzz(g, phase):
    def z(x, y, c):
        for i in range(3):
            px(g, x + i, y, c)
            px(g, x + i, y + 2, c)
        px(g, x + 1, y + 1, c)
    z(25, 5, YELLOW if phase == 0 else ORANGE_L)
    z(29, 2, ORANGE_L if phase == 0 else YELLOW)


def add_question(g):
    x, y = CX + 6, 3
    for ox, oy in ((1, 0), (2, 0), (0, 1), (3, 1), (3, 2), (2, 3), (2, 5)):
        px(g, x + ox, y + oy, YELLOW)


def add_stars(g, which):
    spots = [(6, 6), (30, 5), (10, 2), (27, 11)] if which == 0 else \
            [(8, 3), (28, 8), (13, 6), (24, 2)]
    for sx, sy in spots:
        px(g, sx, sy, YELLOW)
        px(g, sx - 1, sy, YELLOW)
        px(g, sx + 1, sy, YELLOW)
        px(g, sx, sy - 1, YELLOW)
        px(g, sx, sy + 1, YELLOW)


def add_sweat(g, cx, cy):
    px(g, cx + 7, cy - 7, BLUE)
    px(g, cx + 7, cy - 6, BLUE)
    px(g, cx + 8, cy - 6, BLUE)


def egg(tilt=0, cracks=0):
    g = new_grid()
    cx, cy = CX + tilt, 20
    rx, ry = 6, 8
    ellipse(g, cx, cy, rx, ry, ORANGE_D)
    ellipse(g, cx, cy, rx - 1, ry - 1, CREAM)
    # ombrage bas-droit
    for y in range(cy + 3, cy + 6):
        for x in range(cx + 1, cx + 5):
            if g[y][x] == CREAM:
                px(g, x, y, CREAM_D)
    # marque étoile orange
    px(g, cx, cy, ORANGE)
    px(g, cx - 1, cy, ORANGE)
    px(g, cx + 1, cy, ORANGE)
    px(g, cx, cy - 1, ORANGE)
    px(g, cx, cy + 1, ORANGE)
    if cracks >= 1:
        zig = [(-3, -3), (-2, -2), (-1, -3), (0, -2), (1, -3), (2, -2), (3, -3)]
        for ox, oy in zig:
            px(g, cx + ox, cy + oy, ORANGE_D)
    if cracks >= 2:
        zig = [(-3, 1), (-2, 2), (-1, 1), (0, 2), (1, 1), (2, 2)]
        for ox, oy in zig:
            px(g, cx + ox, cy + oy, ORANGE_D)
    return g


def hatch_burst():
    g, cx, cy = character(eye="happy", mo="open", arms="up")
    add_stars(g, 0)
    # coquilles au sol
    for x in (cx - 7, cx - 6, cx - 5):
        px(g, x, cy + R + 2, CREAM)
    px(g, cx - 6, cy + R + 1, CREAM_D)
    for x in (cx + 5, cx + 6, cx + 7):
        px(g, x, cy + R + 2, CREAM)
    px(g, cx + 6, cy + R + 1, CREAM_D)
    return g


# --------------------------------------------------------------- les états

def build_states():
    """Retourne {état: (loop?, [(grille, durée_ticks), ...])}."""
    s = {}

    s["egg"] = (True, [
        (egg(0), 5), (egg(1), 2), (egg(0), 5), (egg(-1), 2),
    ])

    s["hatch"] = (False, [
        (egg(0, cracks=1), 4), (egg(1, cracks=2), 2), (egg(-1, cracks=2), 2),
        (hatch_burst(), 8),
    ])

    g1, _, _ = character(eye="open", mo="open", arms="wave_hi")
    g2, _, _ = character(eye="happy", mo="open", arms="wave_lo")
    s["hello"] = (True, [(g1, 3), (g2, 3)])

    a, _, _ = character()
    b, _, _ = character(eye="closed")
    c, _, _ = character(dy=1)
    d, _, _ = character(dy=1, eye="closed")
    s["idle"] = (True, [(a, 10), (b, 2), (c, 10), (d, 2)])

    frames = []
    for i in range(2):
        g, cx, cy = character(eye="open", pupil=(0, 1), mo="o", arms="down",
                              blush=True)
        add_laptop(g, cx, cy, i)
        frames.append((g, 3))
    g, cx, cy = character(eye="closed", mo="o", arms="down")
    add_laptop(g, cx, cy, 0)
    frames.append((g, 2))
    s["working"] = (True, frames)

    g1, _, _ = character(eye="open", pupil=(-1, -1), mo="o")
    add_question(g1)
    g2, _, _ = character(eye="open", pupil=(-1, -1), mo="o")
    s["waiting"] = (True, [(g1, 4), (g2, 3)])

    g1, _, _ = character(dy=-2, eye="happy", mo="open", arms="up")
    add_stars(g1, 0)
    g2, _, _ = character(dy=-4, eye="happy", mo="open", arms="up")
    add_stars(g2, 1)
    g3, _, _ = character(dy=-1, eye="happy", mo="open", arms="up")
    add_stars(g3, 0)
    s["done"] = (True, [(g1, 3), (g2, 3), (g3, 3)])

    g1, cx, cy = character(dx=-1, eye="sad", mo="frown", squash=1, blush=False)
    add_sweat(g1, cx, cy)
    g2, cx, cy = character(dx=1, eye="sad", mo="frown", squash=1, blush=False)
    add_sweat(g2, cx, cy)
    s["error"] = (True, [(g1, 2), (g2, 2)])

    g1, _, _ = character(eye="closed", mo="smile", blush=True)
    add_zzz(g1, 0)
    g2, _, _ = character(dy=1, eye="closed", mo="smile", blush=True)
    add_zzz(g2, 1)
    s["sleeping"] = (True, [(g1, 8), (g2, 8)])

    return s


# ------------------------------------------------------------------- rendu

def grid_to_photo(grid, bg=MAGIC, scale=SCALE):
    img = tk.PhotoImage(width=W, height=H)
    rows = []
    for row in grid:
        rows.append("{" + " ".join(c if c else bg for c in row) + "}")
    img.put(" ".join(rows))
    if scale > 1:
        img = img.zoom(scale, scale)
    return img


def compose_strip(grids, gap=3):
    """Assemble plusieurs grilles côte à côte (pour l'export d'aperçu)."""
    total_w = len(grids) * W + (len(grids) - 1) * gap
    strip = [[None] * total_w for _ in range(H)]
    for i, g in enumerate(grids):
        off = i * (W + gap)
        for y in range(H):
            for x in range(W):
                strip[y][off + x] = g[y][x]
    return strip


EXPORT_BG = "#CFDDE8"   # fond d'aperçu contrasté (l'œuf crème reste visible)


def export_previews(out_dir):
    root = tk.Tk()
    root.withdraw()
    os.makedirs(out_dir, exist_ok=True)
    states = build_states()
    order = ["egg", "hatch", "hello", "idle", "working", "waiting",
             "done", "error", "sleeping"]
    # une image par état (1re frame)
    for i, name in enumerate(order, 1):
        grid = states[name][1][0][0]
        img = grid_to_photo(grid, bg=EXPORT_BG, scale=SCALE)
        img.write(os.path.join(out_dir, "%02d-%s.png" % (i, name)),
                  format="png")
    # bande complète
    strip = compose_strip([states[n][1][0][0] for n in order])
    simg = tk.PhotoImage(width=len(strip[0]), height=H)
    rows = ["{" + " ".join(c if c else EXPORT_BG for c in row) + "}"
            for row in strip]
    simg.put(" ".join(rows))
    simg = simg.zoom(SCALE, SCALE)
    simg.write(os.path.join(out_dir, "clawdy-tous-les-etats.png"),
               format="png")
    root.destroy()
    print("Apercus exportes dans", out_dir)


# ------------------------------------------------------- capteurs externes

def write_session(sid, state):
    """Écrit un fichier de session comme le fait pet_hook.py (atomique)."""
    try:
        os.makedirs(SESS_DIR, exist_ok=True)
        path = os.path.join(SESS_DIR, sid + ".json")
        payload = json.dumps({"state": state, "ts": time.time()})
        tmp = "%s.%d.%d.tmp" % (path, os.getpid(), threading.get_ident())
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(payload)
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
        with open(path, "w", encoding="utf-8") as f:
            f.write(payload)
    except Exception:
        pass


class _SensorHandler(BaseHTTPRequestHandler):
    """GET /state?src=chrome&state=working — appelé par l'extension Chrome."""

    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "*")
        self.send_header("Access-Control-Allow-Private-Network", "true")

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.end_headers()

    def do_GET(self):
        code = 400
        try:
            u = urllib.parse.urlparse(self.path)
            q = urllib.parse.parse_qs(u.query)
            state = (q.get("state") or [""])[0]
            src = (q.get("src") or ["ext"])[0]
            src = "".join(c for c in src if c.isalnum() or c in "-_")[:24]
            if u.path == "/state" and state in ALLOWED_EXT_STATES:
                write_session("ext-" + (src or "ext"), state)
                code = 204
        except Exception:
            code = 500
        self.send_response(code)
        self._cors()
        self.end_headers()

    def log_message(self, *_args):
        pass


def start_sensor_server():
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", HTTP_PORT), _SensorHandler)
    except OSError:
        return
    threading.Thread(target=srv.serve_forever, daemon=True).start()


def desktop_watcher():
    """Détecte l'activité du CHAT de l'app de bureau Claude (expérimental).

    Quand Claude rédige une réponse, l'app écrit en continu dans
    IndexedDB/https_claude.ai_* ; on surveille les écritures récentes.
    """
    base = os.path.join(os.environ.get("APPDATA", ""), "Claude", "IndexedDB")
    if not os.path.isdir(base):
        return
    active = 0
    quiet = 0
    was_active = False
    while True:
        now = time.time()
        busy = False
        try:
            dirs = [os.path.join(base, n) for n in os.listdir(base)
                    if "claude.ai" in n]
        except OSError:
            dirs = []
        for d in dirs:
            for root, _sub, files in os.walk(d):
                for fn in files:
                    try:
                        if now - os.path.getmtime(
                                os.path.join(root, fn)) < 4:
                            busy = True
                            break
                    except OSError:
                        pass
                if busy:
                    break
            if busy:
                break
        if busy:
            active += 1
            quiet = 0
        else:
            quiet += 1
            active = 0
        if active >= 2:                  # ≥ 4 s d'écritures continues
            write_session("watch-app", "working")
            was_active = True
        elif was_active and quiet >= 3:  # ≥ 6 s de silence -> terminé
            write_session("watch-app", "done")
            was_active = False
        time.sleep(2)


# ---------------------------------------------------------------- la fenêtre

class ClaudePet:
    TRANSIENT = {"hello", "done", "error"}

    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Claude Pet")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        try:
            self.root.attributes("-transparentcolor", MAGIC)
        except tk.TclError:
            pass
        self.root.configure(bg=MAGIC)

        self.states = build_states()
        self.photos = {}  # cache: état -> [PhotoImage]
        for name, (_loop, frames) in self.states.items():
            self.photos[name] = [grid_to_photo(g) for g, _d in frames]

        self.label = tk.Label(self.root, bd=0, bg=MAGIC)
        self.label.pack()

        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        self.root.geometry("+%d+%d" % (sw - W * SCALE - 40,
                                       sh - H * SCALE - 90))

        # état d'animation
        self.mode = "idle"
        self.base = "idle"
        self.frame_i = 0
        self.ticks_left = 1
        self.override_until = 0.0
        self.seen = {}          # session_id -> dernier ts déjà traité
        self.intro = False      # éclosion en cours (fichiers ignorés)

        # interactions (menu créé une seule fois)
        self.menu = self._build_menu()
        self.label.bind("<ButtonPress-1>", self._drag_start)
        self.label.bind("<B1-Motion>", self._drag_move)
        self.label.bind("<Double-Button-1>", self._on_double_click)
        self.label.bind("<Button-3>",
                        lambda e: self.menu.tk_popup(e.x_root, e.y_root))

        # ne jamais rejouer un vieil événement au démarrage
        self._sync_sessions(seed=True)

        # première fois : éclosion ! (marqueur écrit tout de suite pour ne
        # pas rejouer l'intro si elle est interrompue)
        if not os.path.exists(HATCH_FILE):
            self.intro = True
            try:
                os.makedirs(STATE_DIR, exist_ok=True)
                with open(HATCH_FILE, "w") as f:
                    f.write(str(time.time()))
            except OSError:
                pass
            self.set_mode("egg")
            self.root.after(4500, lambda: self.set_mode("hatch"))
        else:
            self.set_mode(self.base)

        self._tick()
        self._poll()

    # -- gestion des modes
    def set_mode(self, name):
        if name not in self.states:
            return
        self.mode = name
        self.frame_i = 0
        self.ticks_left = self.states[name][1][0][1]
        self.label.configure(image=self.photos[name][0])

    def flash(self, name, secs=TRANSIENT_S):
        """État temporaire ; _poll ramènera l'état de base à expiration."""
        self.override_until = time.time() + secs
        self.set_mode(name)

    # -- boucle d'animation
    def _tick(self):
        try:
            loop, frames = self.states[self.mode]
            self.ticks_left -= 1
            if self.ticks_left <= 0:
                self.frame_i += 1
                if self.frame_i >= len(frames):
                    if self.mode == "hatch":
                        self.intro = False
                        self.flash("hello")
                        return
                    self.frame_i = 0 if loop else len(frames) - 1
                _grid, dur = frames[self.frame_i]
                self.ticks_left = dur
                self.label.configure(
                    image=self.photos[self.mode][self.frame_i])
        finally:
            self.root.after(TICK_MS, self._tick)

    # -- agrégation des états écrits par les hooks Claude Code
    def _poll(self):
        try:
            if not self.intro:
                self._sync_sessions()
        except Exception:
            pass  # la boucle ne doit jamais mourir
        finally:
            self.root.after(400, self._poll)

    def _read_sessions(self):
        """Lit et purge ~/.claude/pet/sessions/*.json."""
        now = time.time()
        sessions = {}
        try:
            names = os.listdir(SESS_DIR)
        except OSError:
            return sessions
        for n in names:
            if not n.endswith(".json"):
                continue
            path = os.path.join(SESS_DIR, n)
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                st = str(data.get("state", ""))
                ts = float(data.get("ts", 0))
            except Exception:
                continue
            stale = (now - ts > SLEEP_STALE_S or
                     (st in ("sleeping", "done", "hello", "error")
                      and now - ts > SLEEP_PRUNE_S))
            if stale:
                try:
                    os.remove(path)
                except OSError:
                    pass
                self.seen.pop(n[:-5], None)
                continue
            sid = n[:-5]
            # capteurs (extension, watcher) : « working » se rafraîchit
            # toutes les ~2 s ; sans nouvelles, on considère que c'est fini
            if (sid.startswith(("ext-", "watch-")) and st == "working"
                    and now - ts > 15):
                st = "done"
            sessions[sid] = (st, ts)
        return sessions

    def _sync_sessions(self, seed=False):
        now = time.time()
        sessions = self._read_sessions()

        # nouvel événement le plus récent (pas encore traité)
        newest = None
        for sid, (st, ts) in sessions.items():
            if ts > self.seen.get(sid, 0):
                if newest is None or ts > newest[1]:
                    newest = (st, ts)
                self.seen[sid] = ts

        # état de base agrégé (priorité : travail > attente > repos > dodo)
        if any(st == "working" and now - ts <= WORKING_STALE_S
               for st, ts in sessions.values()):
            self.base = "working"
        elif any(st == "waiting" for st, _ts in sessions.values()):
            self.base = "waiting"
        elif any(st != "sleeping" for st, _ts in sessions.values()):
            self.base = "idle"
        else:
            self.base = "sleeping"

        if seed:
            return
        if newest and newest[0] in self.TRANSIENT:
            self.flash(newest[0])
        elif now >= self.override_until and self.mode != self.base:
            self.set_mode(self.base)

    # -- interactions souris
    def _on_double_click(self, _e):
        if not self.intro:
            self.flash("hello")

    def _drag_start(self, e):
        self._dx, self._dy = e.x, e.y

    def _drag_move(self, e):
        x = self.root.winfo_x() + e.x - self._dx
        y = self.root.winfo_y() + e.y - self._dy
        self.root.geometry("+%d+%d" % (x, y))

    def _build_menu(self):
        m = tk.Menu(self.root, tearoff=0)
        m.add_command(label="Faire coucou 👋",
                      command=lambda: self.flash("hello"))
        test = tk.Menu(m, tearoff=0)
        for name in ("idle", "working", "waiting", "done", "error",
                     "sleeping", "egg", "hatch"):
            test.add_command(label=name,
                             command=lambda n=name: self.flash(n, 8))
        m.add_cascade(label="Tester un état", menu=test)
        m.add_separator()
        m.add_command(label="Quitter", command=self.root.destroy)
        return m

    def run(self):
        self.root.mainloop()


# ------------------------------------------------------------------- main

def main():
    if "--export" in sys.argv:
        out = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "preview")
        export_previews(out)
        return
    # une seule mascotte à la fois
    lock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        lock.bind(("127.0.0.1", LOCK_PORT))
    except OSError:
        return  # déjà lancée
    start_sensor_server()
    threading.Thread(target=desktop_watcher, daemon=True).start()
    try:
        ClaudePet().run()
    finally:
        lock.close()


if __name__ == "__main__":
    main()
