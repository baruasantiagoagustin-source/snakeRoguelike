import json
import sys
import math
import random
import time
from pathlib import Path

import pygame

from firebase_backend import Cloud

def app_dir():
    return Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent

CELL = 32
COLS, ROWS = 21, 17
HUD = 52
W, H = COLS * CELL, ROWS * CELL + HUD
EAT_FOR_UPGRADE = 10
CLEAR_AT = 0.8
START_STEP_TIME = 0.20
SPEEDUP_PER_LEVEL = 0.98
MIN_STEP_TIME = 0.07
ROCK_MAX_RATIO = 0.12
PIXEL_ART = True

STAGES = [("Pequeño", 9, 7), ("Mediano", 15, 13), ("Gigante", COLS, ROWS)]

ASSETS = app_dir() / "assets"
SAVE_PATH = app_dir() / "save.json"

BG = (14, 16, 24)
BG2 = (18, 21, 31)
BORDER = (70, 80, 125)
TILE_A = (30, 38, 52)
TILE_B = (35, 44, 61)
PANEL = (28, 31, 46)
HUD_BG = (20, 23, 34)
TEXT = (232, 234, 245)
DIM = (140, 146, 170)
GOOD = (110, 230, 140)
BAD = (255, 110, 110)
GOLD = (255, 205, 60)
POISON_C = (170, 100, 220)
PORTAL_C = (70, 210, 240)
MIRROR_C = (255, 130, 200)


cloud = Cloud(app_dir())


def normalize_save(raw):
    data = {"best_score": 0, "coins": 0, "runs": 0, "best_boards": 0, "perks": {}}
    if isinstance(raw, dict):
        data.update(raw)
    if not isinstance(data.get("perks"), dict):
        data["perks"] = {}
    return data


def load_save():
    try:
        return normalize_save(json.loads(SAVE_PATH.read_text()))
    except Exception:
        return normalize_save(None)


def write_local(data):
    SAVE_PATH.write_text(json.dumps(data, indent=2))


def write_save(data):
    write_local(data)
    cloud.push(data)


PERKS = [
    {"id": "shield", "name": "Escudo inicial", "desc": "Empezás cada run con +1 escudo", "max": 3, "base": 25},
    {"id": "calm", "name": "Paso firme", "desc": "La víbora arranca 5% más lenta", "max": 4, "base": 20},
    {"id": "hunger", "name": "Buen diente", "desc": "+2 puntos por manzana desde el inicio", "max": 5, "base": 30},
    {"id": "ghost", "name": "Alma liviana", "desc": "Empezás con 2 pasadas por paredes", "max": 3, "base": 15},
    {"id": "gold", "name": "Olfato dorado", "desc": "+5% de chance de manzana dorada", "max": 4, "base": 40},
    {"id": "appetite", "name": "Apetito", "desc": "La mejora llega 1 manzana antes", "max": 3, "base": 50},
]


def perk_cost(perk, level):
    return perk["base"] * (level + 1)


def _surf():
    return pygame.Surface((CELL, CELL), pygame.SRCALPHA)


def fb_head():
    s = _surf()
    pygame.draw.rect(s, (120, 255, 150), (2, 2, CELL - 4, CELL - 4), border_radius=11)
    for dy in (-7, 7):
        pygame.draw.circle(s, (255, 255, 255), (CELL * 3 // 4, CELL // 2 + dy), 5)
        pygame.draw.circle(s, (20, 20, 30), (CELL * 3 // 4 + 1, CELL // 2 + dy), 2)
    return s


def fb_body():
    s = _surf()
    pygame.draw.rect(s, (55, 180, 95), (2, 2, CELL - 4, CELL - 4), border_radius=10)
    pygame.draw.rect(s, (85, 215, 125), (7, 7, CELL - 14, CELL - 14), border_radius=7)
    return s


def fb_apple():
    s = _surf()
    c = CELL // 2
    pygame.draw.circle(s, (230, 60, 65), (c, c + 2), c - 5)
    pygame.draw.circle(s, (255, 150, 150), (c - 4, c - 3), 3)
    pygame.draw.ellipse(s, (80, 200, 90), (c, 3, 9, 6))
    return s


def fb_gold():
    s = _surf()
    c = CELL // 2
    pygame.draw.circle(s, (255, 240, 150), (c, c), c - 3)
    pygame.draw.circle(s, GOLD, (c, c), c - 6)
    pygame.draw.circle(s, (255, 255, 255), (c - 4, c - 4), 3)
    return s


def fb_poison():
    s = _surf()
    c = CELL // 2
    pygame.draw.circle(s, (110, 60, 160), (c, c + 2), c - 5)
    pygame.draw.circle(s, POISON_C, (c, c + 2), c - 8)
    pygame.draw.line(s, (30, 10, 50), (c - 5, c - 3), (c + 5, c + 7), 3)
    pygame.draw.line(s, (30, 10, 50), (c + 5, c - 3), (c - 5, c + 7), 3)
    return s


def fb_rock():
    s = _surf()
    pygame.draw.rect(s, (80, 84, 98), (2, 4, CELL - 4, CELL - 6), border_radius=9)
    pygame.draw.rect(s, (115, 120, 138), (4, 4, CELL - 8, CELL - 12), border_radius=8)
    pygame.draw.circle(s, (150, 155, 172), (11, 11), 3)
    return s


def fb_portal():
    s = _surf()
    c = CELL // 2
    pygame.draw.circle(s, PORTAL_C, (c, c), c - 2)
    pygame.draw.circle(s, (15, 25, 55), (c, c), c - 6)
    pygame.draw.circle(s, (170, 110, 255), (c, c), c - 10)
    return s


def fb_tile(color):
    s = _surf()
    s.fill(color)
    return s


def load_sprites():
    specs = {
        "head": fb_head, "body": fb_body, "apple": fb_apple, "gold": fb_gold,
        "poison": fb_poison, "rock": fb_rock, "portal": fb_portal,
        "tile_a": lambda: fb_tile(TILE_A), "tile_b": lambda: fb_tile(TILE_B),
    }
    scale = pygame.transform.scale if PIXEL_ART else pygame.transform.smoothscale
    sprites, found, missing = {}, [], []
    for name, fallback in specs.items():
        path = ASSETS / f"{name}.png"
        if path.exists():
            try:
                sprites[name] = scale(pygame.image.load(str(path)).convert_alpha(), (CELL, CELL))
                found.append(name)
                continue
            except pygame.error as e:
                print(f"[assets] no pude leer {path.name}: {e}")
        sprites[name] = fallback()
        missing.append(name)
    print(f"[assets] cargados: {', '.join(found) or 'ninguno'}")
    print(f"[assets] usando dibujo propio: {', '.join(missing) or 'ninguno'}")
    return sprites


class Sfx:
    def __init__(self):
        self.sounds = {}
        try:
            pygame.mixer.init()
        except pygame.error:
            print("[sfx] sin audio disponible")
            return
        for name in ("eat", "die", "upgrade", "hurt"):
            for ext in (".ogg", ".wav", ".mp3"):
                p = ASSETS / "sfx" / f"{name}{ext}"
                if p.exists():
                    try:
                        self.sounds[name] = pygame.mixer.Sound(str(p))
                        break
                    except pygame.error:
                        pass
        print(f"[sfx] cargados: {', '.join(self.sounds) or 'ninguno'}")

    def play(self, name):
        s = self.sounds.get(name)
        if s:
            s.play()


class Particles:
    def __init__(self):
        self.items = []

    def burst(self, x, y, color, n=14):
        for _ in range(n):
            a = random.uniform(0, math.tau)
            sp = random.uniform(40, 150)
            life = random.uniform(0.3, 0.6)
            self.items.append([x, y, math.cos(a) * sp, math.sin(a) * sp, life, life, color])

    def update(self, dt):
        for p in self.items:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[4] -= dt
        self.items = [p for p in self.items if p[4] > 0]

    def draw(self, screen):
        for x, y, _, _, life, maxl, color in self.items:
            pygame.draw.circle(screen, color, (int(x), int(y)), max(1, int(5 * life / maxl)))


def u_chile(r):
    r.score_mult += 1
    r.step_time *= 0.85


def u_stone(r):
    r.shield += 1
    r.add_obstacles(3)


def u_ghost(r):
    r.wall_pass += 3
    r.apple_value = max(5, r.apple_value - 5)


def u_long(r):
    r.growth += 1
    r.apple_value += 10


def u_feast(r):
    r.twin = True
    r.poison_mode = True


def u_mirror(r):
    r.mirror = True
    r.score_mult += 2


def u_portal(r):
    r.make_portals()
    r.apple_value += 5


def u_slow(r):
    r.step_time *= 1.12
    r.add_obstacles(2)


def u_collapse(r):
    r.obstacles.clear()
    r.pending += 3


UPGRADES = [
    {"name": "Chile picante", "good": "Puntos x2", "bad": "La víbora va 15% más rápida", "fn": u_chile},
    {"name": "Piel de piedra", "good": "+1 escudo (aguanta un choque)", "bad": "Aparecen 3 rocas más", "fn": u_stone},
    {"name": "Fantasma", "good": "Atravesás 3 paredes", "bad": "Manzanas dan 5 puntos menos", "fn": u_ghost},
    {"name": "Cola larga", "good": "+10 puntos por manzana", "bad": "Crecés 1 segmento extra por manzana", "fn": u_long},
    {"name": "Banquete", "good": "Dos manzanas a la vez", "bad": "Aparecen manzanas venenosas (-3 de cola, -15 pts)",
     "fn": u_feast, "ok": lambda r: not r.twin},
    {"name": "Espejo", "good": "Puntos +2x", "bad": "Controles invertidos",
     "fn": u_mirror, "ok": lambda r: not r.mirror},
    {"name": "Portales", "good": "+5 puntos por manzana", "bad": "Dos portales te teletransportan (a veces mal)",
     "fn": u_portal, "ok": lambda r: not r.portals},
    {"name": "Paso lento", "good": "La víbora va 12% más lenta", "bad": "Aparecen 2 rocas más", "fn": u_slow},
    {"name": "Derrumbe", "good": "Desaparecen TODAS las rocas del tablero actual",
     "bad": "Crecés +3 segmentos", "fn": u_collapse, "weight": 0.15, "rare": True, "no_rocks": True,
     "ok": lambda r: bool(r.obstacles)},
]


def roll_options(run):
    pool = [u for u in UPGRADES if u.get("ok", lambda r: True)(run)]
    picks = []
    for _ in range(min(3, len(pool))):
        u = random.choices(pool, weights=[x.get("weight", 1.0) for x in pool])[0]
        picks.append(u)
        pool.remove(u)
    return picks


class Run:
    def __init__(self, perks):
        self.stage = 0
        self.boards_cleared = 0
        self.upgrade_due = False
        self.rocks_owed = 0
        self.events = []
        self.score = 0
        self.eaten = 0
        self.level = 1
        self.step_time = START_STEP_TIME * (1.05 ** perks.get("calm", 0))
        self.apple_value = 10 + 2 * perks.get("hunger", 0)
        self.wall_pass = 2 * perks.get("ghost", 0)
        self.shield = perks.get("shield", 0)
        self.gold_chance = 0.10 + 0.05 * perks.get("gold", 0)
        self.eat_for_upgrade = max(3, EAT_FOR_UPGRADE - perks.get("appetite", 0))
        self.score_mult = 1
        self.growth = 1
        self.twin = False
        self.poison_mode = False
        self.mirror = False
        self.poison_cd = 2.0
        self.portals = []
        self.setup_board()

    def setup_board(self):
        self.stage_name, self.cols, self.rows = STAGES[self.stage]
        self.ox = (COLS - self.cols) // 2 * CELL
        self.oy = (ROWS - self.rows) // 2 * CELL
        cx, cy = self.cols // 2, self.rows // 2
        self.snake = [(cx, cy), (cx - 1, cy), (cx - 2, cy)]
        self.dir = (1, 0)
        self.queue = []
        self.pending = 0
        self.obstacles = set()
        self.items = []
        had_portals = bool(self.portals)
        self.portals = []
        self.place_rocks(self.rocks_owed)
        if had_portals:
            self.make_portals()
        self.refill()

    def next_board(self):
        self.score += 100 * (self.stage + 1) * self.score_mult
        self.boards_cleared += 1
        self.stage = min(self.stage + 1, len(STAGES) - 1)
        self.setup_board()

    def px(self, c):
        return self.ox + c[0] * CELL, HUD + self.oy + c[1] * CELL

    def cells(self):
        return self.cols * self.rows

    def occupied(self):
        return len(set(self.snake) | self.obstacles | set(self.portals))

    def target(self):
        return math.ceil(CLEAR_AT * self.cells())

    def is_cleared(self):
        return self.occupied() >= self.target()

    def taken(self):
        t = set(self.snake) | self.obstacles | set(self.portals)
        t |= {i["pos"] for i in self.items}
        return t

    def free_cells(self):
        taken = self.taken()
        return [(x, y) for x in range(self.cols) for y in range(self.rows) if (x, y) not in taken]

    def free_cell(self):
        f = self.free_cells()
        return random.choice(f) if f else None

    def place_rocks(self, n):
        if self.stage == 0:
            return
        cap = int(self.cells() * ROCK_MAX_RATIO)
        hx, hy = self.snake[0]
        for _ in range(n):
            if len(self.obstacles) >= cap:
                break
            cand = [c for c in self.free_cells() if abs(c[0] - hx) + abs(c[1] - hy) >= 4]
            if not cand:
                break
            self.obstacles.add(random.choice(cand))

    def add_obstacles(self, n):
        self.rocks_owed += n
        self.place_rocks(n)

    def make_portals(self):
        a = self.free_cell()
        if a is None:
            return
        self.portals = [a]
        b = self.free_cell()
        if b is None:
            self.portals = []
            return
        self.portals.append(b)

    def spawn(self, kind, ttl=None):
        c = self.free_cell()
        if c is None:
            return False
        self.items.append({"pos": c, "kind": kind, "ttl": ttl})
        return True

    def refill(self):
        want = 2 if self.twin else 1
        have = sum(1 for i in self.items if i["kind"] in ("apple", "gold"))
        while have < want:
            ok = self.spawn("gold", 7.0) if random.random() < self.gold_chance else self.spawn("apple")
            if not ok:
                break
            have += 1

    def update(self, dt):
        for i in self.items:
            if i["ttl"] is not None:
                i["ttl"] -= dt
        self.items = [i for i in self.items if i["ttl"] is None or i["ttl"] > 0]
        self.refill()
        if self.poison_mode and not any(i["kind"] == "poison" for i in self.items):
            self.poison_cd -= dt
            if self.poison_cd <= 0:
                self.spawn("poison", 9.0)
                self.poison_cd = 3.0

    def turn(self, d):
        if self.mirror:
            d = (-d[0], -d[1])
        last = self.queue[-1] if self.queue else self.dir
        if d != last and d != (-last[0], -last[1]) and len(self.queue) < 2:
            self.queue.append(d)

    def level_up(self, add_rocks=True):
        self.level += 1
        self.step_time = max(MIN_STEP_TIME, self.step_time * SPEEDUP_PER_LEVEL)
        if add_rocks:
            self.add_obstacles(2)

    def step(self):
        """Devuelve 'dead', 'upgrade', 'cleared' o None."""
        if self.queue:
            self.dir = self.queue.pop(0)
        hx, hy = self.snake[0]
        nx, ny = hx + self.dir[0], hy + self.dir[1]

        if not (0 <= nx < self.cols and 0 <= ny < self.rows):
            if self.wall_pass > 0:
                self.wall_pass -= 1
                nx, ny = nx % self.cols, ny % self.rows
            else:
                return "dead"
        new = (nx, ny)

        if new in self.portals:
            new = self.portals[1 - self.portals.index(new)]

        if new in self.obstacles or new in self.snake[:-1]:
            if self.shield > 0:
                self.shield -= 1
                self.obstacles.discard(new)
                self.events.append(("hurt", new, BAD))
                return None
            return "dead"

        item = next((i for i in self.items if i["pos"] == new), None)
        self.snake.insert(0, new)
        ate = False
        if item:
            self.items.remove(item)
            if item["kind"] == "poison":
                self.score = max(0, self.score - 15)
                cut = min(3, len(self.snake) - 3)
                if cut > 0:
                    del self.snake[-cut:]
                self.events.append(("poison", new, POISON_C))
            else:
                mult = 3 if item["kind"] == "gold" else 1
                self.score += self.apple_value * self.score_mult * mult
                self.eaten += 1
                self.pending += self.growth - 1
                ate = True
                self.events.append(("eat", new, GOLD if mult == 3 else (240, 80, 80)))

        if not ate:
            if self.pending > 0:
                self.pending -= 1
            else:
                self.snake.pop()

        upgrade = ate and self.eaten % self.eat_for_upgrade == 0
        if self.is_cleared():
            self.upgrade_due = upgrade
            return "cleared"
        return "upgrade" if upgrade else None


def wrap(text, font, maxw):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if font.size(t)[0] <= maxw:
            cur = t
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


def draw_world(screen, S, heads, run, t):
    screen.fill(BG)
    pygame.draw.rect(screen, BG2, (0, HUD, W, H - HUD))
    pygame.draw.rect(screen, BORDER, (run.ox - 5, HUD + run.oy - 5, run.cols * CELL + 10, run.rows * CELL + 10),
                     border_radius=8)
    for x in range(run.cols):
        for y in range(run.rows):
            screen.blit(S["tile_a" if (x + y) % 2 == 0 else "tile_b"], run.px((x, y)))
    for o in run.obstacles:
        screen.blit(S["rock"], run.px(o))
    for p in run.portals:
        size = int(CELL * (1 + 0.08 * math.sin(t * 6)))
        img = pygame.transform.scale(S["portal"], (size, size))
        px, py = run.px(p)
        screen.blit(img, (px + (CELL - size) // 2, py + (CELL - size) // 2))
    for it in run.items:
        if it["ttl"] is not None and it["ttl"] < 2 and int(it["ttl"] * 6) % 2:
            continue
        bob = int(2 * math.sin(t * 5 + it["pos"][0]))
        px, py = run.px(it["pos"])
        screen.blit(S[it["kind"]], (px, py + bob))
    for i in range(len(run.snake) - 1, -1, -1):
        screen.blit(heads[run.dir] if i == 0 else S["body"], run.px(run.snake[i]))


def draw_hud(screen, fonts, run, save):
    pygame.draw.rect(screen, HUD_BG, (0, 0, W, HUD))
    pygame.draw.line(screen, (45, 50, 72), (0, HUD - 1), (W, HUD - 1))
    line1 = (f"Puntos {run.score}    Nivel {run.level}    Escudo {run.shield}    "
             f"Fantasma {run.wall_pass}    Mejor {save['best_score']}    Monedas {save['coins']}")
    screen.blit(fonts["m"].render(line1, True, TEXT), (10, 6))
    chips = []
    if run.score_mult > 1:
        chips.append((f"PUNTOS x{run.score_mult}", GOLD))
    if run.mirror:
        chips.append(("ESPEJO", MIRROR_C))
    if run.poison_mode:
        chips.append(("VENENO", POISON_C))
    if run.twin:
        chips.append(("DOBLE", GOOD))
    if run.portals:
        chips.append(("PORTALES", PORTAL_C))
    x = 10
    for text, color in chips:
        img = fonts["s"].render(text, True, color)
        r = pygame.Rect(x, 29, img.get_width() + 12, 18)
        pygame.draw.rect(screen, color, r, 1, border_radius=8)
        screen.blit(img, (x + 6, 31))
        x += r.width + 6
    if not chips:
        screen.blit(fonts["s"].render(f"Manzanas {run.eaten}  (mejora cada {run.eat_for_upgrade})", True, DIM), (10, 31))
    info = fonts["s2"].render(f"{run.stage_name} {run.stage + 1}/{len(STAGES)}   Casillas {run.occupied()}/{run.target()}",
                              True, GOLD)
    screen.blit(info, (W - info.get_width() - 10, 28))


def shade(screen, alpha=165):
    s = pygame.Surface((W, H), pygame.SRCALPHA)
    s.fill((0, 0, 0, alpha))
    screen.blit(s, (0, 0))


def draw_upgrade(screen, fonts, options):
    shade(screen)
    title = fonts["l"].render("Elegí una mejora", True, TEXT)
    screen.blit(title, (W // 2 - title.get_width() // 2, 70))
    cw, ch, gap = 196, 270, 14
    x0 = (W - (len(options) * cw + (len(options) - 1) * gap)) // 2
    y0 = HUD + 110
    mouse = pygame.mouse.get_pos()
    rects = []
    for i, u in enumerate(options):
        r = pygame.Rect(x0 + i * (cw + gap), y0, cw, ch)
        hover = r.collidepoint(mouse)
        pygame.draw.rect(screen, PANEL, r, border_radius=12)
        rare = u.get("rare", False)
        border = GOLD if rare else ((140, 150, 220) if hover else (62, 68, 98))
        pygame.draw.rect(screen, border, r, 3 if rare else 2, border_radius=12)
        name = fonts["h"].render(u["name"], True, GOLD if rare else TEXT)
        screen.blit(name, (r.centerx - name.get_width() // 2, r.y + 14))
        if rare:
            tag = fonts["s"].render("LEGENDARIA", True, GOLD)
            screen.blit(tag, (r.centerx - tag.get_width() // 2, r.y + 40))
        y = r.y + 60
        for line in wrap("+ " + u["good"], fonts["s2"], cw - 24):
            screen.blit(fonts["s2"].render(line, True, GOOD), (r.x + 12, y))
            y += 21
        y += 12
        for line in wrap("- " + u["bad"], fonts["s2"], cw - 24):
            screen.blit(fonts["s2"].render(line, True, BAD), (r.x + 12, y))
            y += 21
        key = fonts["m"].render(f"[{i + 1}]", True, DIM)
        screen.blit(key, (r.centerx - key.get_width() // 2, r.bottom - 32))
        rects.append(r)
    return rects


def draw_clear(screen, fonts, run):
    shade(screen, 120)
    nxt = STAGES[min(run.stage + 1, len(STAGES) - 1)][0]
    msg = f"Siguiente tablero: {nxt}" if run.stage < len(STAGES) - 1 else "Seguís en el Gigante"
    bonus = 100 * (run.stage + 1) * run.score_mult
    for i, (text, font, color) in enumerate([
        ("Tablero completo!", fonts["l"], GOLD),
        (f"+{bonus} puntos   (+20 monedas al terminar)", fonts["h"], TEXT),
        (msg, fonts["m"], DIM),
    ]):
        s = font.render(text, True, color)
        screen.blit(s, (W // 2 - s.get_width() // 2, H // 2 - 50 + i * 50))


def draw_gameover(screen, fonts, run, save, new_best):
    shade(screen)
    r = pygame.Rect(0, 0, 440, 290)
    r.center = (W // 2, H // 2)
    pygame.draw.rect(screen, PANEL, r, border_radius=14)
    pygame.draw.rect(screen, (62, 68, 98), r, 2, border_radius=14)
    t = fonts["l"].render("Game over", True, TEXT)
    screen.blit(t, (r.centerx - t.get_width() // 2, r.y + 22))
    earned = run.eaten + 20 * run.boards_cleared
    lines = [(f"Puntos: {run.score}" + ("   NUEVO RECORD!" if new_best else ""), GOLD if new_best else TEXT),
             (f"Manzanas: {run.eaten}    Nivel: {run.level}", TEXT),
             (f"Tableros completados: {run.boards_cleared}", TEXT),
             (f"Ganaste {earned} monedas (total {save['coins']})", GOOD),
             ("Apretá R para ir a la tienda", DIM)]
    for i, (text, color) in enumerate(lines):
        s = fonts["m"].render(text, True, color)
        screen.blit(s, (r.centerx - s.get_width() // 2, r.y + 90 + i * 34))


NO_RECT = pygame.Rect(-10, -10, 0, 0)
BTN = (50, 60, 100)
BTN_GO = (45, 120, 70)


def text_button(screen, fonts, rect, label, color, hover, font="m"):
    c = tuple(min(255, v + 30) for v in color) if hover else color
    pygame.draw.rect(screen, c, rect, border_radius=10)
    s = fonts[font].render(label, True, TEXT)
    screen.blit(s, (rect.centerx - s.get_width() // 2, rect.centery - s.get_height() // 2))


def draw_shop(screen, fonts, save, cloud):
    screen.fill(BG)
    screen.blit(fonts["l"].render("Tienda", True, TEXT), (36, 18))
    coins = fonts["h"].render(f"Monedas: {save['coins']}", True, GOLD)
    screen.blit(coins, (W - 36 - coins.get_width(), 20))
    if cloud.logged_in:
        who, color = f"{cloud.username}  -  {cloud.sync_label()}", GOOD
    else:
        who, color = "Sin cuenta (el progreso queda solo en esta PC)", DIM
    w = fonts["s2"].render(who, True, color)
    screen.blit(w, (W - 36 - w.get_width(), 46))
    sub = (f"Mejor: {save['best_score']}    Runs: {save['runs']}    "
           f"Récord de tableros: {save['best_boards']}")
    screen.blit(fonts["s2"].render(sub, True, DIM), (38, 68))
    mouse = pygame.mouse.get_pos()
    rects, y = [], 96
    for i, p in enumerate(PERKS):
        lvl = save["perks"].get(p["id"], 0)
        maxed = lvl >= p["max"]
        cost = perk_cost(p, lvl)
        afford = (not maxed) and save["coins"] >= cost
        r = pygame.Rect(36, y, W - 72, 56)
        hover = r.collidepoint(mouse)
        pygame.draw.rect(screen, PANEL, r, border_radius=10)
        pygame.draw.rect(screen, (140, 150, 220) if (hover and afford) else (62, 68, 98), r, 2, border_radius=10)
        screen.blit(fonts["h"].render(f"[{i + 1}] {p['name']}   {lvl}/{p['max']}", True, TEXT), (r.x + 14, r.y + 8))
        screen.blit(fonts["s2"].render(p["desc"], True, DIM), (r.x + 14, r.y + 33))
        price = "MAX" if maxed else f"{cost} monedas"
        color = GOOD if afford else (DIM if maxed else BAD)
        pr = fonts["m"].render(price, True, color)
        screen.blit(pr, (r.right - pr.get_width() - 16, r.centery - pr.get_height() // 2))
        rects.append(r)
        y += 62
    start = pygame.Rect(W // 2 - 140, y + 10, 280, 46)
    text_button(screen, fonts, start, "Empezar run  (ENTER)", BTN_GO, start.collidepoint(mouse), "h")
    rank = acct = NO_RECT
    if cloud.configured:
        rank = pygame.Rect(36, 540, 220, 34)
        acct = pygame.Rect(W - 36 - 260, 540, 260, 34)
        text_button(screen, fonts, rank, "Ranking  (L)", BTN, rank.collidepoint(mouse))
        label = "Cerrar sesión  (O)" if cloud.logged_in else "Iniciar sesión  (O)"
        text_button(screen, fonts, acct, label, BTN, acct.collidepoint(mouse))
    return rects, start, rank, acct


def draw_login(screen, fonts, form, cloud):
    screen.fill(BG)
    t = fonts["l"].render("Snake Roguelike", True, TEXT)
    screen.blit(t, (W // 2 - t.get_width() // 2, 48))
    reg = form["mode"] == "register"
    sub = fonts["m"].render("Creá tu cuenta para guardar el progreso en la nube" if reg else "Entrá a tu cuenta",
                            True, DIM)
    screen.blit(sub, (W // 2 - sub.get_width() // 2, 112))
    mouse = pygame.mouse.get_pos()
    rects = {}
    for i, (key, label) in enumerate((("user", "Usuario"), ("pw", "Contraseña"))):
        r = pygame.Rect(W // 2 - 170, 190 + i * 84, 340, 44)
        screen.blit(fonts["s2"].render(label, True, DIM), (r.x, r.y - 20))
        pygame.draw.rect(screen, PANEL, r, border_radius=8)
        pygame.draw.rect(screen, (140, 150, 220) if form["focus"] == i else (62, 68, 98), r, 2, border_radius=8)
        text = form[key] if key == "user" else "*" * len(form[key])
        if form["focus"] == i and int(time.time() * 2) % 2 == 0:
            text += "|"
        screen.blit(fonts["h"].render(text, True, TEXT), (r.x + 12, r.centery - 10))
        rects[key] = r
    rects["submit"] = pygame.Rect(W // 2 - 170, 368, 340, 46)
    text_button(screen, fonts, rects["submit"], "Crear cuenta" if reg else "Entrar", BTN_GO,
                rects["submit"].collidepoint(mouse), "h")
    rects["toggle"] = pygame.Rect(W // 2 - 170, 424, 340, 30)
    tg = fonts["s2"].render("Ya tengo cuenta" if reg else "No tengo cuenta: crear una", True, PORTAL_C)
    screen.blit(tg, (rects["toggle"].centerx - tg.get_width() // 2, rects["toggle"].y + 6))
    rects["offline"] = pygame.Rect(W // 2 - 170, 470, 340, 40)
    text_button(screen, fonts, rects["offline"], "Jugar sin cuenta", BTN, rects["offline"].collidepoint(mouse))
    hint = fonts["s"].render("Usuario: 3 a 16 letras, números o _     Contraseña: mínimo 6 caracteres", True, DIM)
    screen.blit(hint, (W // 2 - hint.get_width() // 2, 522))
    if cloud.status:
        msg = fonts["m"].render(cloud.status, True, BAD if cloud.status_error else TEXT)
        screen.blit(msg, (W // 2 - msg.get_width() // 2, 550))
    return rects


def draw_ranking(screen, fonts, rows, msg, me):
    screen.fill(BG)
    screen.blit(fonts["l"].render("Ranking", True, TEXT), (36, 18))
    hint = fonts["s2"].render("ESC o click para volver", True, DIM)
    screen.blit(hint, (W - 36 - hint.get_width(), 34))
    for label, right in (("Puntos", 36 + 400), ("Tableros", W - 36 - 16)):
        s = fonts["s2"].render(label, True, DIM)
        screen.blit(s, (right - s.get_width(), 84))
    y = 108
    for i, (name, score, boards) in enumerate(rows):
        r = pygame.Rect(36, y, W - 72, 38)
        mine = name == me
        pygame.draw.rect(screen, (40, 52, 80) if mine else PANEL, r, border_radius=8)
        if mine:
            pygame.draw.rect(screen, GOLD, r, 2, border_radius=8)
        color = GOLD if i == 0 else TEXT
        screen.blit(fonts["m"].render(f"{i + 1}", True, color), (r.x + 14, r.y + 10))
        screen.blit(fonts["m"].render(name, True, color), (r.x + 54, r.y + 10))
        sc = fonts["m"].render(str(score), True, color)
        screen.blit(sc, (r.x + 400 - sc.get_width(), r.y + 10))
        bd = fonts["m"].render(str(boards), True, color)
        screen.blit(bd, (r.right - 16 - bd.get_width(), r.y + 10))
        y += 44
    if msg:
        s = fonts["m"].render(msg, True, DIM)
        screen.blit(s, (W // 2 - s.get_width() // 2, 140 if not rows else y + 10))


KEYS = {
    pygame.K_UP: (0, -1), pygame.K_w: (0, -1),
    pygame.K_DOWN: (0, 1), pygame.K_s: (0, 1),
    pygame.K_LEFT: (-1, 0), pygame.K_a: (-1, 0),
    pygame.K_RIGHT: (1, 0), pygame.K_d: (1, 0),
}
HEAD_ANGLE = {(1, 0): 0, (0, -1): 90, (-1, 0): 180, (0, 1): 270}


def main():
    ASSETS.mkdir(exist_ok=True)
    (ASSETS / "sfx").mkdir(exist_ok=True)
    pygame.init()
    screen = pygame.display.set_mode((W, H))
    pygame.display.set_caption("Snake Roguelike")
    clock = pygame.time.Clock()
    fonts = {
        "s": pygame.font.SysFont(None, 18), "s2": pygame.font.SysFont(None, 22),
        "m": pygame.font.SysFont(None, 26), "h": pygame.font.SysFont(None, 28),
        "l": pygame.font.SysFont(None, 52),
    }
    S = load_sprites()
    heads = {d: pygame.transform.rotate(S["head"], a) for d, a in HEAD_ANGLE.items()}
    sfx = Sfx()
    particles = Particles()

    save = load_save()
    run = None
    state = "shop"
    options, card_rects, shop_rects = [], [], []
    start_btn = rank_btn = acct_btn = NO_RECT
    login_rects = {k: NO_RECT for k in ("user", "pw", "submit", "toggle", "offline")}
    form = {"user": "", "pw": "", "focus": 0, "mode": "login"}
    ranking_rows, ranking_msg = [], ""
    new_best = False
    acc, t, clear_t = 0.0, 0.0, 0.0

    if cloud.configured:
        state = "login"
        if cloud.has_session():
            cloud.auto_login()

    def buy(i):
        p = PERKS[i]
        lvl = save["perks"].get(p["id"], 0)
        cost = perk_cost(p, lvl)
        if lvl < p["max"] and save["coins"] >= cost:
            save["coins"] -= cost
            save["perks"][p["id"]] = lvl + 1
            write_save(save)

    def start_run():
        nonlocal run, state, acc
        run = Run(save["perks"])
        state, acc = "play", 0.0

    def pick(idx):
        nonlocal state
        options[idx]["fn"](run)
        run.level_up(add_rocks=not options[idx].get("no_rocks"))
        sfx.play("upgrade")
        state = "play"

    def apply_cloud(remote):
        if remote is None:
            write_save(save)
        else:
            save.clear()
            save.update(normalize_save(remote))
            write_local(save)

    def submit():
        user, pw = form["user"].strip(), form["pw"]
        if form["mode"] == "login":
            cloud.sign_in(user, pw)
        else:
            cloud.sign_up(user, pw, save)

    def open_ranking():
        nonlocal state, ranking_rows, ranking_msg
        state, ranking_rows, ranking_msg = "ranking", [], "Cargando..."
        cloud.fetch_ranking()

    def account_action():
        nonlocal state
        if cloud.logged_in:
            cloud.sign_out()
            save.clear()
            save.update(normalize_save(None))
            write_local(save)
        cloud.status, form["pw"] = "", ""
        state = "login"

    while True:
        dt = clock.tick(60) / 1000
        t += dt
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                cloud.flush()
                pygame.quit()
                return
            if e.type == pygame.KEYDOWN:
                if state == "login":
                    key = ("user", "pw")[form["focus"]]
                    if e.key == pygame.K_TAB:
                        form["focus"] = 1 - form["focus"]
                    elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                        submit()
                    elif e.key == pygame.K_BACKSPACE:
                        form[key] = form[key][:-1]
                    elif e.unicode and e.unicode.isprintable():
                        if key == "user":
                            if e.unicode.isascii() and (e.unicode.isalnum() or e.unicode == "_") and len(form[key]) < 16:
                                form[key] += e.unicode
                        elif len(form[key]) < 32:
                            form[key] += e.unicode
                elif state == "ranking":
                    if e.key == pygame.K_ESCAPE:
                        state = "shop"
                elif state == "play" and e.key in KEYS:
                    run.turn(KEYS[e.key])
                elif state == "upgrade" and pygame.K_1 <= e.key <= pygame.K_3:
                    if e.key - pygame.K_1 < len(options):
                        pick(e.key - pygame.K_1)
                elif state == "dead" and e.key == pygame.K_r:
                    state = "shop"
                elif state == "shop":
                    if pygame.K_1 <= e.key < pygame.K_1 + len(PERKS):
                        buy(e.key - pygame.K_1)
                    elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                        start_run()
                    elif e.key == pygame.K_l and cloud.configured:
                        open_ranking()
                    elif e.key == pygame.K_o and cloud.configured:
                        account_action()
            elif e.type == pygame.MOUSEBUTTONDOWN:
                if state == "login":
                    if login_rects["user"].collidepoint(e.pos):
                        form["focus"] = 0
                    elif login_rects["pw"].collidepoint(e.pos):
                        form["focus"] = 1
                    elif login_rects["submit"].collidepoint(e.pos):
                        submit()
                    elif login_rects["toggle"].collidepoint(e.pos):
                        form["mode"] = "register" if form["mode"] == "login" else "login"
                        cloud.status = ""
                    elif login_rects["offline"].collidepoint(e.pos):
                        state = "shop"
                elif state == "ranking":
                    state = "shop"
                elif state == "upgrade":
                    for i, r in enumerate(card_rects):
                        if r.collidepoint(e.pos):
                            pick(i)
                            break
                elif state == "shop":
                    if start_btn.collidepoint(e.pos):
                        start_run()
                    elif rank_btn.collidepoint(e.pos):
                        open_ranking()
                    elif acct_btn.collidepoint(e.pos):
                        account_action()
                    else:
                        for i, r in enumerate(shop_rects):
                            if r.collidepoint(e.pos):
                                buy(i)
                                break

        for kind, ok, payload in cloud.poll():
            if kind == "auth" and ok:
                apply_cloud(payload)
                form["pw"] = ""
                state = "shop"
            elif kind == "ranking":
                ranking_rows = payload if ok else []
                ranking_msg = (payload if not ok else ("" if payload else "Todavía no hay puntajes"))

        if state == "play":
            run.update(dt)
            acc = min(acc + dt, 0.5)
            while acc >= run.step_time and state == "play":
                acc -= run.step_time
                result = run.step()
                if result == "dead":
                    new_best = run.score > save["best_score"]
                    save["runs"] += 1
                    save["coins"] += run.eaten + 20 * run.boards_cleared
                    save["best_score"] = max(save["best_score"], run.score)
                    save["best_boards"] = max(save["best_boards"], run.boards_cleared)
                    write_save(save)
                    sfx.play("die")
                    state = "dead"
                elif result == "upgrade":
                    options = roll_options(run)
                    state = "upgrade"
                elif result == "cleared":
                    sfx.play("upgrade")
                    state, clear_t = "clear", 2.0
        elif state == "clear":
            clear_t -= dt
            if clear_t <= 0:
                run.next_board()
                acc = 0.0
                if run.upgrade_due:
                    run.upgrade_due = False
                    options = roll_options(run)
                    state = "upgrade"
                else:
                    state = "play"

        if run:
            for ev in run.events:
                px, py = run.px(ev[1])
                particles.burst(px + CELL / 2, py + CELL / 2, ev[2], 8 if ev[0] == "hurt" else 14)
                sfx.play("eat" if ev[0] == "eat" else "hurt")
            run.events.clear()
        particles.update(dt)

        if state == "login":
            login_rects = draw_login(screen, fonts, form, cloud)
        elif state == "ranking":
            draw_ranking(screen, fonts, ranking_rows, ranking_msg, cloud.username)
        elif state == "shop":
            shop_rects, start_btn, rank_btn, acct_btn = draw_shop(screen, fonts, save, cloud)
        else:
            draw_world(screen, S, heads, run, t)
            particles.draw(screen)
            draw_hud(screen, fonts, run, save)
            if state == "upgrade":
                card_rects = draw_upgrade(screen, fonts, options)
            elif state == "clear":
                draw_clear(screen, fonts, run)
            elif state == "dead":
                draw_gameover(screen, fonts, run, save, new_best)
        pygame.display.flip()


if __name__ == "__main__":
    main()