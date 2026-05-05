import pygame
import sys
import math
import random
import heapq
from collections import deque

# ═══════════════════════════════════════════════════════════
#  НАСТРОЙКИ
# ═══════════════════════════════════════════════════════════
TILE        = 48
COLS        = 20
ROWS        = 14
MAP_W       = COLS * TILE   # 960
MAP_H       = ROWS * TILE   # 672
PANEL_W     = 220
WIDTH       = MAP_W + PANEL_W
HEIGHT      = MAP_H + 60    # +HUD снизу
FPS         = 60
MAX_WAVES   = 10
START_GOLD  = 150
START_LIVES = 20

# ── Тайлы ──
T_GRASS = 0
T_PATH  = 1
T_BASE  = 2
T_WATER = 3
T_STONE = 4

# ── Цвета (средневековая палитра) ──
C_BG         = (18, 22, 14)
C_GRASS      = (34, 58, 26)
C_GRASS2     = (40, 68, 30)
C_PATH       = (110, 90, 60)
C_PATH2      = (130, 105, 72)
C_BASE       = (90, 30, 20)
C_WATER      = (20, 50, 80)
C_WATER2     = (30, 70, 110)
C_STONE      = (70, 70, 80)
C_STONE2     = (85, 85, 96)
C_PANEL      = (22, 18, 12)
C_PANEL2     = (32, 26, 18)
C_HUD        = (14, 10, 8)
C_TEXT       = (230, 210, 170)
C_DIM        = (120, 100, 70)
C_GOLD       = (255, 200, 50)
C_RED        = (220, 60, 50)
C_GREEN      = (80, 200, 80)
C_BLUE       = (80, 150, 255)
C_ACCENT     = (255, 160, 40)
C_BORDER     = (80, 65, 40)
C_TOWER_SLOT = (50, 45, 30)
C_HOVER      = (255, 220, 100)
C_WIN        = (255, 215, 0)

# Башни
TOWER_COLS = {
    'gun':    (180, 180, 220),
    'sniper': (80,  200, 255),
    'cannon': (220, 100,  40),
    'freeze': (100, 200, 255),
}
# Враги
ENEMY_COLS = {
    'basic': (200,  60,  60),
    'fast':  (255, 180,  30),
    'tank':  (80,  120, 200),
    'boss':  (200,  40, 180),
}

pygame.init()
pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("⚔  KINGDOM DEFENSE  ⚔")
clock  = pygame.time.Clock()

font_title = pygame.font.SysFont("georgia", 38, bold=True)
font_big   = pygame.font.SysFont("georgia", 26, bold=True)
font_med   = pygame.font.SysFont("georgia", 20, bold=True)
font_small = pygame.font.SysFont("georgia", 15)
font_tiny  = pygame.font.SysFont("georgia", 12)

# ═══════════════════════════════════════════════════════════
#  ЗВУКИ (процедурные)
# ═══════════════════════════════════════════════════════════
SR = 44100

def _mk(mono, vol=0.4):
    mono = mono / (max(abs(mono.max()), abs(mono.min()), 1e-6))
    s = (mono * vol * 32767).astype('int16')
    import numpy as np
    return pygame.sndarray.make_sound(np.column_stack((s, s)))

def _build_sounds():
    import numpy as np
    sounds = {}

    # Выстрел лука
    n = int(SR*0.12); t = np.linspace(0,0.12,n,False)
    w = np.sin(2*np.pi*400*np.exp(-t*8)*t*SR) * np.exp(-t*15)
    sounds['shoot_gun'] = _mk(w, 0.25)

    # Снайпер — резкий щелчок
    n = int(SR*0.08); t = np.linspace(0,0.08,n,False)
    w = np.sin(2*np.pi*900*t)*np.exp(-t*25) + np.random.uniform(-1,1,n)*np.exp(-t*30)*0.3
    sounds['shoot_sniper'] = _mk(w, 0.3)

    # Пушка — бум
    n = int(SR*0.3); t = np.linspace(0,0.3,n,False)
    fb = 80*np.exp(-t*6)
    w  = np.sin(2*np.pi*np.cumsum(fb)/SR)*0.6
    w += np.random.uniform(-1,1,n)*np.exp(-t*4)*0.4
    sounds['shoot_cannon'] = _mk(w, 0.45)

    # Заморозка — ледяной звон
    n = int(SR*0.2); t = np.linspace(0,0.2,n,False)
    w = np.sin(2*np.pi*1200*t)*np.exp(-t*10) + np.sin(2*np.pi*1600*t)*np.exp(-t*12)*0.5
    sounds['shoot_freeze'] = _mk(w, 0.2)

    # Смерть врага
    n = int(SR*0.18); t = np.linspace(0,0.18,n,False)
    w = np.random.uniform(-1,1,n)*np.exp(-t*10)*0.7
    w += np.sin(2*np.pi*200*np.exp(-t*5)*t*SR)*0.3
    sounds['enemy_die'] = _mk(w, 0.3)

    # Утечка врага (база атакована)
    n = int(SR*0.4); t = np.linspace(0,0.4,n,False)
    f = 300 + 100*np.sin(2*np.pi*4*t)
    w = np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-t*3)
    sounds['base_hit'] = _mk(w, 0.5)

    # Постройка башни
    n = int(SR*0.15); t = np.linspace(0,0.15,n,False)
    notes=[440,550,660]
    w = sum(np.sin(2*np.pi*f*t)*np.exp(-t*8) for f in notes) / 3
    sounds['build'] = _mk(w, 0.3)

    # Новая волна
    n = int(SR*0.5); t = np.linspace(0,0.5,n,False)
    seq=[(220,0.12),(277,0.12),(330,0.18)]
    parts=[]
    for f,d in seq:
        nn=int(SR*d); tt=np.linspace(0,d,nn,False)
        parts.append(np.pad(np.sin(2*np.pi*f*tt)*np.exp(-tt*4),
                             (len(parts)*int(SR*0.13),0)))
    tot=max(len(p) for p in parts)
    ww=np.zeros(tot)
    for p in parts: ww[:len(p)]+=p
    sounds['wave'] = _mk(ww/3, 0.4)

    # Победа
    seq2=[(330,0.1),(392,0.1),(494,0.1),(659,0.2),(784,0.3)]
    parts2=[]
    for f,d in seq2:
        nn=int(SR*d); tt=np.linspace(0,d,nn,False)
        parts2.append(np.sin(2*np.pi*f*tt)*np.exp(-tt*3))
    sounds['victory'] = _mk(np.concatenate(parts2), 0.5)

    return sounds

print("Загрузка звуков...", end=' ', flush=True)
SND = _build_sounds()
print("OK")

def play(name):
    if name in SND: SND[name].play()

# ═══════════════════════════════════════════════════════════
#  КАРТЫ  (3 штуки)
# ═══════════════════════════════════════════════════════════
# Путь задаётся списком (col, row) — waypoints
# Тайловая сетка: 0=трава, 1=дорога, 2=база, 3=вода, 4=камень

def _make_grid(path_wps, water=None, stones=None):
    """Создаёт сетку по вейпоинтам."""
    grid = [[T_GRASS]*COLS for _ in range(ROWS)]
    # Вода
    for (c,r) in (water or []):
        if 0<=r<ROWS and 0<=c<COLS: grid[r][c] = T_WATER
    # Камни
    for (c,r) in (stones or []):
        if 0<=r<ROWS and 0<=c<COLS: grid[r][c] = T_STONE
    # Путь
    for i in range(len(path_wps)-1):
        c0,r0 = path_wps[i]
        c1,r1 = path_wps[i+1]
        dc = 0 if c0==c1 else (1 if c1>c0 else -1)
        dr = 0 if r0==r1 else (1 if r1>r0 else -1)
        c,r = c0,r0
        while (c,r) != (c1,r1):
            if 0<=r<ROWS and 0<=c<COLS: grid[r][c] = T_PATH
            c+=dc; r+=dr
    # База — последний тайл
    c,r = path_wps[-1]
    if 0<=r<ROWS and 0<=c<COLS: grid[r][c] = T_BASE
    return grid

# ── Карта 1: Лесная тропа ──
MAP1_WPS = [(0,4),(5,4),(5,2),(10,2),(10,6),(15,6),(15,11),(19,11)]
MAP1_WATER = [(c,r) for c in range(7,10) for r in range(8,12)]
MAP1_STONES = [(c,r) for c in [3,4,12,13] for r in [0,1]]
MAP1 = _make_grid(MAP1_WPS, MAP1_WATER, MAP1_STONES)

# ── Карта 2: Извилистый каньон ──
MAP2_WPS = [(0,1),(3,1),(3,5),(7,5),(7,2),(12,2),(12,8),(16,8),(16,12),(19,12)]
MAP2_WATER = [(c,r) for c in range(0,4) for r in range(8,14)]
MAP2_STONES = [(c,r) for c in range(14,17) for r in range(0,5)]
MAP2 = _make_grid(MAP2_WPS, MAP2_WATER, MAP2_STONES)

# ── Карта 3: Крепостной перевал ──
MAP3_WPS = [(0,6),(4,6),(4,2),(8,2),(8,10),(13,10),(13,4),(17,4),(17,12),(19,12)]
MAP3_WATER = [(c,5) for c in range(5,8)] + [(c,11) for c in range(9,13)]
MAP3_STONES = [(c,r) for c in range(0,3) for r in range(10,14)]
MAP3 = _make_grid(MAP3_WPS, MAP3_WATER, MAP3_STONES)

MAPS = [
    {"name": "🌲 Лесная тропа",    "grid": MAP1, "wps": MAP1_WPS, "desc": "Широкая река и лесные завалы"},
    {"name": "🏔 Каньон теней",    "grid": MAP2, "wps": MAP2_WPS, "desc": "Узкие проходы, много поворотов"},
    {"name": "🏰 Крепостной путь", "grid": MAP3, "wps": MAP3_WPS, "desc": "Сложный зигзаг через горы"},
]

# ═══════════════════════════════════════════════════════════
#  PATHFINDING (A* по вейпоинтам → плавные пиксельные координаты)
# ═══════════════════════════════════════════════════════════
def wps_to_pixels(wps):
    """Конвертирует тайловые вейпоинты в пиксельные центры."""
    return [(c*TILE + TILE//2, r*TILE + TILE//2) for c,r in wps]

# ═══════════════════════════════════════════════════════════
#  GLOW
# ═══════════════════════════════════════════════════════════
def draw_glow(surf, color, cx, cy, radius, alpha=70, layers=3):
    for i in range(layers, 0, -1):
        r = max(1, radius * i // layers * layers)
        a = alpha // i
        gs = pygame.Surface((r*2+2, r*2+2), pygame.SRCALPHA)
        pygame.draw.circle(gs, (*color[:3], a), (r+1, r+1), r)
        surf.blit(gs, (cx-r-1, cy-r-1), special_flags=pygame.BLEND_RGBA_ADD)

# ═══════════════════════════════════════════════════════════
#  ЧАСТИЦЫ
# ═══════════════════════════════════════════════════════════
particles = []

class Particle:
    __slots__ = ['x','y','vx','vy','life','max_life','size','color']
    def __init__(self, x, y, color, speed=3, life=0.6, size=4):
        a  = random.uniform(0, 2*math.pi)
        sp = random.uniform(speed*0.4, speed)
        self.x, self.y = float(x), float(y)
        self.vx = math.cos(a)*sp; self.vy = math.sin(a)*sp
        self.life = random.uniform(life*0.5, life); self.max_life = self.life
        self.size = random.randint(max(1,size-1), size+2)
        self.color = color

    def update(self, dt):
        self.x+=self.vx; self.y+=self.vy; self.vy+=0.1; self.life-=dt

    def draw(self, surf):
        a = max(0, self.life/self.max_life)
        sz = max(1, int(self.size*a))
        c = tuple(int(ch*a) for ch in self.color)
        pygame.draw.circle(surf, c, (int(self.x), int(self.y)), sz)

def spawn_particles(x, y, col, n=12, speed=3, life=0.5, size=4):
    for _ in range(n): particles.append(Particle(x, y, col, speed, life, size))

def upd_particles(surf, dt):
    for p in particles[:]:
        p.update(dt); p.draw(surf)
        if p.life <= 0: particles.remove(p)

# ═══════════════════════════════════════════════════════════
#  ЭКРАН SHAKE
# ═══════════════════════════════════════════════════════════
shk_t = 0.0; shk_mag = 0.0
def do_shake(mag, dur): global shk_t, shk_mag; shk_mag=mag; shk_t=dur
def get_shake():
    if shk_t <= 0: return 0, 0
    m = shk_mag * (shk_t / 0.3)
    return random.randint(-int(m), int(m)), random.randint(-int(m), int(m))

# ═══════════════════════════════════════════════════════════
#  ПЕРЕХОДЫ
# ═══════════════════════════════════════════════════════════
tr_alpha=0; tr_dir=0; tr_cb=None

def start_tr(cb):
    global tr_alpha, tr_dir, tr_cb
    tr_alpha=0; tr_dir=1; tr_cb=cb

def upd_tr(dt):
    global tr_alpha, tr_dir, tr_cb
    if tr_dir==0: return
    tr_alpha += tr_dir * 600 * dt
    if tr_dir==1 and tr_alpha>=255:
        tr_alpha=255
        if tr_cb: tr_cb(); tr_cb=None
        tr_dir=-1
    elif tr_dir==-1 and tr_alpha<=0:
        tr_alpha=0; tr_dir=0

def draw_tr(surf):
    if tr_alpha <= 0: return
    ov = pygame.Surface((WIDTH, HEIGHT)); ov.set_alpha(int(tr_alpha))
    ov.fill((8, 6, 4)); surf.blit(ov, (0,0))

# ═══════════════════════════════════════════════════════════
#  КЛАСС: ВРАГ
# ═══════════════════════════════════════════════════════════
ENEMY_STATS = {
    'basic': dict(hp=60,  speed=1.2, reward=10, size=12, dmg=1),
    'fast':  dict(hp=35,  speed=2.4, reward=15, size=10, dmg=1),
    'tank':  dict(hp=220, speed=0.7, reward=30, size=18, dmg=2),
    'boss':  dict(hp=600, speed=0.55,reward=80, size=24, dmg=5),
}

class Enemy:
    def __init__(self, kind, path_px, wave=1):
        self.kind    = kind
        self.path    = path_px      # список (px,py)
        self.wp_idx  = 0
        self.x       = float(path_px[0][0])
        self.y       = float(path_px[0][1])
        st           = ENEMY_STATS[kind]
        scale        = 1 + (wave-1)*0.12
        self.max_hp  = int(st['hp'] * scale)
        self.hp      = self.max_hp
        self.speed   = st['speed'] * (1 + (wave-1)*0.04)
        self.reward  = st['reward']
        self.size    = st['size']
        self.dmg     = st['dmg']
        self.color   = ENEMY_COLS[kind]
        self.alive   = True
        self.reached = False     # дошёл до базы
        self.freeze_t= 0.0
        self.hit_t   = 0.0
        self.dist_traveled = 0.0

    @property
    def frozen(self): return self.freeze_t > 0

    def update(self, dt):
        self.freeze_t = max(0, self.freeze_t - dt)
        self.hit_t    = max(0, self.hit_t - dt)
        if self.frozen: return
        if self.wp_idx >= len(self.path):
            self.reached = True; self.alive = False; return
        tx, ty = self.path[self.wp_idx]
        dx, dy = tx - self.x, ty - self.y
        dist = math.hypot(dx, dy)
        move = self.speed * 60 * dt
        if dist <= move:
            self.x, self.y = float(tx), float(ty)
            self.dist_traveled += dist
            self.wp_idx += 1
        else:
            self.x += dx/dist * move
            self.y += dy/dist * move
            self.dist_traveled += move

    def take_damage(self, dmg):
        self.hp -= dmg; self.hit_t = 0.15
        if self.hp <= 0:
            self.alive = False; return True
        return False

    def freeze(self, duration):
        self.freeze_t = max(self.freeze_t, duration)

    def draw(self, surf):
        px, py = int(self.x), int(self.y)
        col = self.color
        if self.hit_t > 0:
            t = self.hit_t / 0.15
            col = (min(255, col[0]+int(200*t)), min(255, col[1]+int(200*t)), min(255, col[2]+int(200*t)))

        draw_glow(surf, col, px, py, self.size+4, 40, 2)

        if self.kind == 'basic':
            pygame.draw.circle(surf, col, (px,py), self.size)
            pygame.draw.circle(surf, (255,255,255), (px,py), self.size, 1)
            # Череп
            pygame.draw.circle(surf, (255,255,255), (px, py-3), 5)
            pygame.draw.line(surf, (200,50,50), (px-3,py+3),(px+3,py+3),2)
        elif self.kind == 'fast':
            # Ромб
            pts=[(px,py-self.size),(px+self.size,py),(px,py+self.size),(px-self.size,py)]
            pygame.draw.polygon(surf, col, pts)
            pygame.draw.polygon(surf, (255,255,100), pts, 1)
        elif self.kind == 'tank':
            pygame.draw.rect(surf, col,
                (px-self.size, py-self.size, self.size*2, self.size*2), border_radius=3)
            pygame.draw.rect(surf, (200,200,255),
                (px-self.size, py-self.size, self.size*2, self.size*2), 2, border_radius=3)
            pygame.draw.rect(surf, (150,150,200),
                (px-self.size//2, py-self.size//2, self.size, self.size))
        else:  # boss
            for k in range(8):
                a = math.pi/4*k
                ex = px + math.cos(a)*self.size
                ey = py + math.sin(a)*self.size
                pygame.draw.line(surf, col, (px,py), (int(ex),int(ey)), 3)
            pygame.draw.circle(surf, col, (px,py), self.size//2+2)
            draw_glow(surf, col, px, py, self.size+8, 70, 3)

        # HP bar
        bw = self.size*2+4; bh = 4
        bx = px - bw//2; by = py - self.size - 8
        pygame.draw.rect(surf, (40,10,10), (bx, by, bw, bh))
        fw = int(bw * self.hp / self.max_hp)
        bar_col = (80,200,80) if self.hp/self.max_hp > 0.5 else \
                  (255,180,30) if self.hp/self.max_hp > 0.25 else (220,50,50)
        pygame.draw.rect(surf, bar_col, (bx, by, fw, bh))

        # Заморозка
        if self.frozen:
            draw_glow(surf, (100,180,255), px, py, self.size+6, 50, 2)
            pygame.draw.circle(surf, (150,220,255), (px,py), self.size+2, 1)

# ═══════════════════════════════════════════════════════════
#  КЛАСС: ПУЛЯ
# ═══════════════════════════════════════════════════════════
class Bullet:
    def __init__(self, x, y, target, tower_kind, dmg, splash=0, freeze_dur=0):
        self.x, self.y = float(x), float(y)
        self.target    = target
        self.kind      = tower_kind
        self.dmg       = dmg
        self.splash    = splash
        self.freeze_dur= freeze_dur
        self.alive     = True
        self.speed     = {'gun':8,'sniper':14,'cannon':6,'freeze':7}[tower_kind]
        self.color     = TOWER_COLS[tower_kind]
        self.size      = {'gun':4,'sniper':3,'cannon':7,'freeze':5}[tower_kind]

    def update(self, dt, enemies):
        if not self.target or not self.target.alive:
            # Ищем нового ближайшего
            self.alive = False; return []
        tx, ty = self.target.x, self.target.y
        dx, dy = tx - self.x, ty - self.y
        dist = math.hypot(dx, dy)
        move = self.speed * 60 * dt
        if dist <= move + self.size:
            return self._hit(enemies)
        self.x += dx/dist * move
        self.y += dy/dist * move
        return []

    def _hit(self, enemies):
        hits = []
        if self.splash > 0:
            for e in enemies:
                if e.alive and math.hypot(e.x-self.target.x, e.y-self.target.y) <= self.splash:
                    killed = e.take_damage(self.dmg)
                    if self.freeze_dur: e.freeze(self.freeze_dur)
                    if killed: hits.append(e)
        else:
            if self.target.alive:
                killed = self.target.take_damage(self.dmg)
                if self.freeze_dur: self.target.freeze(self.freeze_dur)
                if killed: hits.append(self.target)
        spawn_particles(int(self.target.x), int(self.target.y), self.color,
                        n=8, speed=3, life=0.4, size=3)
        self.alive = False
        return hits

    def draw(self, surf):
        px, py = int(self.x), int(self.y)
        if self.kind == 'freeze':
            draw_glow(surf, self.color, px, py, self.size+3, 60, 2)
        pygame.draw.circle(surf, self.color, (px,py), self.size)
        pygame.draw.circle(surf, (255,255,255), (px,py), max(1,self.size//2))

# ═══════════════════════════════════════════════════════════
#  КЛАСС: БАШНЯ
# ═══════════════════════════════════════════════════════════
TOWER_DATA = {
    'gun':    dict(name="Лучник",   cost=80,  dmg=20, range=130, rate=1.2, splash=0,   freeze=0,   up_cost=60,  desc="Быстрая стрельба по одной цели"),
    'sniper': dict(name="Снайпер",  cost=120, dmg=55, range=220, rate=0.5, splash=0,   freeze=0,   up_cost=90,  desc="Дальний выстрел, большой урон"),
    'cannon': dict(name="Пушка",    cost=150, dmg=40, range=110, rate=0.6, splash=60,  freeze=0,   up_cost=110, desc="Урон по области вокруг цели"),
    'freeze': dict(name="Морозник", cost=100, dmg=10, range=120, rate=0.8, splash=0,   freeze=2.0, up_cost=80,  desc="Замедляет врагов на 2с"),
}

class Tower:
    def __init__(self, kind, col, row):
        self.kind    = kind
        self.col     = col
        self.row     = row
        self.x       = col*TILE + TILE//2
        self.y       = row*TILE + TILE//2
        self.color   = TOWER_COLS[kind]
        data         = TOWER_DATA[kind]
        self.level   = 1
        self.dmg     = data['dmg']
        self.range   = data['range']
        self.rate    = data['rate']
        self.splash  = data['splash']
        self.freeze  = data['freeze']
        self.cd      = 0.0
        self.angle   = 0.0
        self.target  = None
        self.anim_t  = 0.0

    @property
    def upgrade_cost(self):
        return int(TOWER_DATA[self.kind]['up_cost'] * self.level)

    def upgrade(self):
        self.level  += 1
        self.dmg    = int(self.dmg * 1.45)
        self.range  = int(self.range * 1.15)
        self.rate   *= 1.2

    def update(self, dt, enemies, bullets):
        self.cd    = max(0, self.cd - dt)
        self.anim_t += dt

        # Найти цель — враг ближайший к базе (наибольший dist_traveled)
        best = None; best_dist = -1
        for e in enemies:
            if e.alive and not e.reached:
                d = math.hypot(e.x - self.x, e.y - self.y)
                if d <= self.range and e.dist_traveled > best_dist:
                    best = e; best_dist = e.dist_traveled

        if best:
            self.target = best
            dx, dy = best.x - self.x, best.y - self.y
            self.angle = math.atan2(dy, dx)

        if best and self.cd <= 0:
            self.cd = 1.0 / self.rate
            bullets.append(Bullet(self.x, self.y, best, self.kind,
                                  self.dmg, self.splash, self.freeze))
            snd_key = f'shoot_{self.kind}'
            play(snd_key)
            self.anim_t = 0.0

    def draw(self, surf):
        px, py = self.x, self.y
        col = self.color
        sz  = TILE // 2 - 2

        # Основание башни
        base_col = (55, 50, 35)
        pygame.draw.rect(surf, base_col,
            (px-sz, py-sz, sz*2, sz*2), border_radius=4)
        pygame.draw.rect(surf, (80, 70, 50),
            (px-sz, py-sz, sz*2, sz*2), 1, border_radius=4)

        # Тело башни
        inner = sz - 4
        draw_glow(surf, col, int(px), int(py), inner+4, 35, 2)

        if self.kind == 'gun':
            pygame.draw.circle(surf, col, (int(px), int(py)), inner)
            # Ствол
            barrel_len = inner + 8
            ex = px + math.cos(self.angle)*barrel_len
            ey = py + math.sin(self.angle)*barrel_len
            pygame.draw.line(surf, col, (int(px), int(py)), (int(ex), int(ey)), 3)
            pygame.draw.line(surf, (255,255,255), (int(px), int(py)), (int(ex), int(ey)), 1)

        elif self.kind == 'sniper':
            pygame.draw.circle(surf, col, (int(px), int(py)), inner)
            barrel_len = inner + 14
            ex = px + math.cos(self.angle)*barrel_len
            ey = py + math.sin(self.angle)*barrel_len
            pygame.draw.line(surf, col, (int(px), int(py)), (int(ex), int(ey)), 2)
            # Прицел
            pygame.draw.circle(surf, (255,255,255), (int(px),int(py)), 4, 1)

        elif self.kind == 'cannon':
            # Круглый корпус
            pygame.draw.circle(surf, col, (int(px), int(py)), inner)
            # Широкий ствол
            barrel_len = inner + 7
            ex = px + math.cos(self.angle)*barrel_len
            ey = py + math.sin(self.angle)*barrel_len
            pygame.draw.line(surf, col, (int(px), int(py)), (int(ex), int(ey)), 5)
            pygame.draw.circle(surf, (255,180,80), (int(ex), int(ey)), 3)

        elif self.kind == 'freeze':
            # Кристальная форма
            for k in range(6):
                a = math.pi/3*k + self.anim_t*0.5
                ex2 = px + math.cos(a)*inner
                ey2 = py + math.sin(a)*inner
                pygame.draw.line(surf, col, (int(px),int(py)), (int(ex2),int(ey2)), 2)
            pygame.draw.circle(surf, (200,240,255), (int(px),int(py)), inner//2)

        # Уровень башни
        if self.level > 1:
            lv = font_tiny.render(f"Lv{self.level}", True, C_GOLD)
            surf.blit(lv, (int(px) - lv.get_width()//2, int(py) + sz + 1))

    def draw_range(self, surf):
        rs = pygame.Surface((self.range*2+2, self.range*2+2), pygame.SRCALPHA)
        pygame.draw.circle(rs, (*self.color, 18), (self.range+1, self.range+1), self.range)
        pygame.draw.circle(rs, (*self.color, 60), (self.range+1, self.range+1), self.range, 1)
        surf.blit(rs, (int(self.x)-self.range-1, int(self.y)-self.range-1))

# ═══════════════════════════════════════════════════════════
#  КЛАСС: WAVE MANAGER
# ═══════════════════════════════════════════════════════════
def build_wave(wave_num):
    """Возвращает список (kind, delay) для волны."""
    entries = []
    base_count = 5 + wave_num * 5

    if wave_num <= 3:
        # Только basic + иногда fast
        for i in range(base_count):
            kind = 'fast' if (i % 4 == 3) else 'basic'
            entries.append((kind, i * 1.2))
    elif wave_num <= 6:
        # basic + fast + tank
        for i in range(base_count):
            r = i % 6
            kind = 'tank' if r == 5 else ('fast' if r in (2,4) else 'basic')
            entries.append((kind, i * 1.1))
    else:
        # Все типы + boss на волнах 5, 8, 10
        for i in range(base_count):
            r = i % 7
            kind = 'tank' if r == 6 else ('fast' if r in (2,5) else 'basic')
            entries.append((kind, i * 1.0))
        if wave_num % 3 == 0 or wave_num == MAX_WAVES:
            # Добавить боссов
            n_boss = 1 + wave_num // 5
            for j in range(n_boss):
                entries.append(('boss', base_count*1.0 + j*3.0))

    entries.sort(key=lambda x: x[1])
    return entries

class WaveManager:
    def __init__(self, path_px, wave_num):
        self.path_px  = path_px
        self.wave_num = wave_num
        self.entries  = build_wave(wave_num)
        self.timer    = 0.0
        self.idx      = 0
        self.done     = False     # все спавнятся
        self.enemies  = []

    def update(self, dt):
        self.timer += dt
        spawned = []
        while self.idx < len(self.entries):
            kind, delay = self.entries[self.idx]
            if self.timer >= delay:
                e = Enemy(kind, self.path_px, self.wave_num)
                self.enemies.append(e)
                spawned.append(e)
                self.idx += 1
            else:
                break
        if self.idx >= len(self.entries):
            self.done = True
        return spawned

    @property
    def all_dead(self):
        return self.done and all(not e.alive for e in self.enemies)

# ═══════════════════════════════════════════════════════════
#  ОТРИСОВКА КАРТЫ
# ═══════════════════════════════════════════════════════════
_map_cache = {}

def render_map(grid, wave_num=1):
    key = id(grid)
    if key in _map_cache: return _map_cache[key]
    surf = pygame.Surface((MAP_W, MAP_H))
    for r in range(ROWS):
        for c in range(COLS):
            tile = grid[r][c]
            x, y = c*TILE, r*TILE
            checker = (r+c) % 2
            if tile == T_GRASS:
                col = C_GRASS if checker else C_GRASS2
                pygame.draw.rect(surf, col, (x, y, TILE, TILE))
                # Трава-детали
                if random.random() < 0.3:
                    for _ in range(2):
                        gx = x + random.randint(4, TILE-4)
                        gy = y + random.randint(4, TILE-4)
                        pygame.draw.line(surf, (50,80,35), (gx,gy+4),(gx,gy), 1)
            elif tile == T_PATH:
                col = C_PATH if checker else C_PATH2
                pygame.draw.rect(surf, col, (x, y, TILE, TILE))
                # Камушки на дороге
                if random.random() < 0.2:
                    sx = x + random.randint(6, TILE-6)
                    sy = y + random.randint(6, TILE-6)
                    pygame.draw.circle(surf, (90,75,50), (sx,sy), 2)
            elif tile == T_BASE:
                pygame.draw.rect(surf, C_BASE, (x, y, TILE, TILE))
                # Ворота
                pygame.draw.rect(surf, (60,20,15), (x+TILE//4, y+TILE//4, TILE//2, TILE//2))
                pygame.draw.rect(surf, (180,80,60), (x, y, TILE, TILE), 2)
                pygame.draw.line(surf, C_GOLD, (x+TILE//2, y+4), (x+TILE//2, y+TILE-4), 2)
            elif tile == T_WATER:
                col = C_WATER if checker else C_WATER2
                pygame.draw.rect(surf, col, (x, y, TILE, TILE))
                # Рябь
                pygame.draw.arc(surf, (40,90,140), (x+4, y+8, 16, 8), 0, math.pi, 1)
                pygame.draw.arc(surf, (40,90,140), (x+20, y+24, 14, 6), 0, math.pi, 1)
            elif tile == T_STONE:
                col = C_STONE if checker else C_STONE2
                pygame.draw.rect(surf, col, (x, y, TILE, TILE))
                pygame.draw.rect(surf, (60,60,70), (x+4, y+4, TILE-8, TILE-8), border_radius=3)
                pygame.draw.rect(surf, (100,100,115), (x+4, y+4, TILE-8, TILE-8), 1, border_radius=3)
    _map_cache[key] = surf
    return surf

# ═══════════════════════════════════════════════════════════
#  UI УТИЛИТЫ
# ═══════════════════════════════════════════════════════════
def draw_btn(surf, text, x, y, w, h, col=None, hover_col=None, fnt=None, brd=None):
    mx, my = pygame.mouse.get_pos()
    hov = x <= mx <= x+w and y <= my <= y+h
    bg  = (hover_col or (50,45,28)) if hov else (col or (35,30,18))
    pygame.draw.rect(surf, bg, (x,y,w,h), border_radius=8)
    pygame.draw.rect(surf, brd or C_BORDER, (x,y,w,h), 1, border_radius=8)
    t = (fnt or font_small).render(text, True, C_TEXT)
    surf.blit(t, (x+w//2-t.get_width()//2, y+h//2-t.get_height()//2))
    return hov

def hit(x,y,w,h):
    mx,my=pygame.mouse.get_pos()
    return x<=mx<=x+w and y<=my<=y+h

def cen(surf, text, fnt, col, cy, cx=None):
    t = fnt.render(text, True, col)
    x = (cx or WIDTH//2) - t.get_width()//2
    surf.blit(t, (x, cy))

def sep(surf, cy, x0=None, x1=None):
    pygame.draw.line(surf, C_BORDER, (x0 or 40, cy), (x1 or WIDTH-40, cy), 1)

# ═══════════════════════════════════════════════════════════
#  ПАНЕЛЬ БАШЕН (правая)
# ═══════════════════════════════════════════════════════════
PANEL_X = MAP_W
TOWER_ORDER = ['gun','sniper','cannon','freeze']

def draw_panel(surf, gold, lives, wave, selected_kind, selected_tower, hovered_tower):
    # Фон
    pygame.draw.rect(surf, C_PANEL, (PANEL_X, 0, PANEL_W, MAP_H))
    pygame.draw.line(surf, C_BORDER, (PANEL_X, 0), (PANEL_X, MAP_H), 2)

    # Заголовок
    pygame.draw.rect(surf, C_PANEL2, (PANEL_X, 0, PANEL_W, 42))
    t = font_med.render("⚔  АРСЕНАЛ", True, C_ACCENT)
    surf.blit(t, (PANEL_X + PANEL_W//2 - t.get_width()//2, 10))

    # Ресурсы
    g_ico = font_med.render(f"💰 {gold}", True, C_GOLD)
    l_ico = font_med.render(f"❤  {lives}", True, C_RED)
    surf.blit(g_ico, (PANEL_X+10, 50))
    surf.blit(l_ico, (PANEL_X+10, 74))

    w_txt = font_small.render(f"Волна {wave}/{MAX_WAVES}", True, C_DIM)
    surf.blit(w_txt, (PANEL_X + PANEL_W//2 - w_txt.get_width()//2, 98))

    sep(surf, 118, PANEL_X+10, PANEL_X+PANEL_W-10)

    # Кнопки башен
    btn_y = 128
    for kind in TOWER_ORDER:
        data   = TOWER_DATA[kind]
        col    = TOWER_COLS[kind]
        afford = gold >= data['cost']
        active = selected_kind == kind
        bg     = tuple(min(255,c//3) for c in col) if active else \
                 (C_PANEL2 if afford else (20,16,10))
        brd    = col if active else (C_BORDER if afford else (40,35,20))
        pygame.draw.rect(surf, bg, (PANEL_X+8, btn_y, PANEL_W-16, 52), border_radius=8)
        pygame.draw.rect(surf, brd, (PANEL_X+8, btn_y, PANEL_W-16, 52), 1, border_radius=8)
        if active: draw_glow(surf, col, PANEL_X+PANEL_W//2, btn_y+26, 30, 25, 2)

        nm = font_small.render(data['name'], True, col if afford else C_DIM)
        cs = font_tiny.render(f"💰{data['cost']}", True, C_GOLD if afford else (80,65,30))
        rng= font_tiny.render(f"⬤{data['range']} dmg{data['dmg']}", True, C_DIM)
        surf.blit(nm, (PANEL_X+16, btn_y+7))
        surf.blit(cs, (PANEL_X+16, btn_y+26))
        surf.blit(rng,(PANEL_X+16, btn_y+38))

        # Мини-иконка башни
        ic_x = PANEL_X + PANEL_W - 30; ic_y = btn_y + 26
        draw_glow(surf, col, ic_x, ic_y, 10, 40, 2)
        pygame.draw.circle(surf, col, (ic_x, ic_y), 9)

        btn_y += 60

    sep(surf, btn_y+4, PANEL_X+10, PANEL_X+PANEL_W-10)

    # Инфо выбранной башни на карте
    if selected_tower:
        tw = selected_tower
        tc = TOWER_COLS[tw.kind]
        info_y = btn_y + 14
        nm2 = font_small.render(f"{TOWER_DATA[tw.kind]['name']} Lv{tw.level}", True, tc)
        surf.blit(nm2, (PANEL_X+8, info_y))
        info_y += 20

        stats = [
            f"Урон: {tw.dmg}",
            f"Радиус: {tw.range}",
        ]
        if tw.freeze > 0: stats.append(f"Заморозка: {tw.freeze}с")
        if tw.splash > 0: stats.append(f"Область: {tw.splash}")
        for s in stats:
            t2 = font_tiny.render(s, True, C_DIM)
            surf.blit(t2, (PANEL_X+8, info_y)); info_y+=14

        up_cost = tw.upgrade_cost
        can_up  = gold >= up_cost and tw.level < 3
        up_txt  = f"Улучшить 💰{up_cost}" if tw.level < 3 else "Макс. уровень"
        draw_btn(surf, up_txt, PANEL_X+8, info_y+4, PANEL_W-16, 30,
                 col=(20,40,15) if can_up else (20,16,10),
                 hover_col=(30,60,20) if can_up else None,
                 brd=(60,180,60) if can_up else C_BORDER)
        info_y += 42
        draw_btn(surf, "Снести 💰+20", PANEL_X+8, info_y, PANEL_W-16, 28,
                 col=(40,10,10), hover_col=(60,15,15), brd=(180,60,60))

    # Подсказка
    tip = font_tiny.render("ЛКМ — стройте  ПКМ — инфо", True, (50,42,28))
    surf.blit(tip, (PANEL_X+6, MAP_H-18))

def get_tower_btn_kind(my):
    """Возвращает kind башни по Y-клику на панели."""
    btn_y = 128
    for kind in TOWER_ORDER:
        if btn_y <= my <= btn_y+52:
            return kind
        btn_y += 60
    return None

def get_upgrade_btn_y(selected_tower):
    """Y-позиция кнопки апгрейда."""
    btn_y = 128 + len(TOWER_ORDER)*60 + 18
    if selected_tower:
        btn_y += 20 + 14*3 + 4
        if selected_tower.freeze > 0: btn_y += 14
        if selected_tower.splash > 0: btn_y += 14
    return btn_y

# ═══════════════════════════════════════════════════════════
#  HUD (нижняя полоска)
# ═══════════════════════════════════════════════════════════
def draw_hud(surf, wave, gold, lives, wave_cd, paused, wave_active):
    pygame.draw.rect(surf, C_HUD, (0, MAP_H, WIDTH, 60))
    pygame.draw.line(surf, C_BORDER, (0, MAP_H), (WIDTH, MAP_H), 2)

    # Волна
    wt = font_med.render(f"⚔ Волна {wave}/{MAX_WAVES}", True, C_ACCENT)
    surf.blit(wt, (16, MAP_H+8))

    # Золото
    gt = font_med.render(f"💰 {gold}", True, C_GOLD)
    surf.blit(gt, (200, MAP_H+8))

    # Жизни
    lt = font_med.render(f"❤  {lives}", True, C_RED)
    surf.blit(lt, (320, MAP_H+8))

    # Кнопка следующей волны / пауза
    if not wave_active:
        txt = f"Следующая волна ▶  (-{max(0,int(wave_cd)):.0f}с)" if wave_cd > 0 else "▶ СТАРТ ВОЛНЫ"
        draw_btn(surf, txt, MAP_W//2-110, MAP_H+14, 220, 32,
                 col=(18,45,18), hover_col=(25,60,22), brd=(60,160,60), fnt=font_small)
    else:
        lbl = font_small.render("Волна идёт..." if not paused else "— ПАУЗА —", True,
                                C_DIM if not paused else C_ACCENT)
        surf.blit(lbl, (MAP_W//2-lbl.get_width()//2, MAP_H+20))

    # P — пауза
    ph = font_tiny.render("[P] пауза  [ESC] меню", True, (45,38,22))
    surf.blit(ph, (WIDTH-180, MAP_H+44))

    # Полоска прогресса волны
    if wave_active:
        # (рисуем в панели сверху)
        pass

# ═══════════════════════════════════════════════════════════
#  ВСПЛЫВАЮЩИЕ ТЕКСТЫ
# ═══════════════════════════════════════════════════════════
float_texts = []
def add_float(x, y, text, color=C_GOLD):
    float_texts.append([float(x), float(y), text, color, 1.2])

def upd_floats(surf, dt):
    for ft in float_texts[:]:
        ft[4] -= dt*1.4; ft[1] -= dt*28
        if ft[4] <= 0: float_texts.remove(ft); continue
        a = max(0.0, min(1.0, ft[4]))
        c = tuple(max(0, min(255, int(v*a))) for v in ft[3])
        t = font_small.render(ft[2], True, c)
        surf.blit(t, (int(ft[0])-t.get_width()//2, int(ft[1])))

# ═══════════════════════════════════════════════════════════
#  ЭКРАНЫ
# ═══════════════════════════════════════════════════════════
menu_t = 0.0

def draw_menu(surf, dt_val):
    global menu_t; menu_t += dt_val
    surf.fill(C_BG)

    # Фоновые частицы — мерцающие звёзды
    random.seed(42)
    for i in range(60):
        x = random.randint(0, WIDTH); y = random.randint(0, HEIGHT//2+100)
        a = 0.4 + 0.6*abs(math.sin(menu_t*1.2 + i*0.4))
        r = random.randint(1,2)
        c = (int(255*a), int(200*a), int(100*a))
        pygame.draw.circle(surf, c, (x,y), r)
    random.seed()

    # Замок-силуэт (простой)
    base_y = HEIGHT - 120
    pygame.draw.rect(surf, (30,25,18), (WIDTH//2-180, base_y-80, 360, 80+120))
    for cx in [WIDTH//2-160, WIDTH//2-80, WIDTH//2, WIDTH//2+80, WIDTH//2+160]:
        pygame.draw.rect(surf, (30,25,18), (cx-20, base_y-120, 40, 40))
        for bx in range(cx-18, cx+18, 12):
            pygame.draw.rect(surf, C_BG, (bx, base_y-120, 8, 16))
    # Ворота
    pygame.draw.rect(surf, (12,8,4), (WIDTH//2-25, base_y-50, 50, 50))
    pygame.draw.arc(surf, (12,8,4), (WIDTH//2-25, base_y-70, 50, 40), 0, math.pi, -1)
    # Факелы
    for tx in [WIDTH//2-50, WIDTH//2+50]:
        pygame.draw.line(surf, (100,80,50), (tx, base_y-55), (tx, base_y-35), 2)
        flicker = 0.8 + 0.2*math.sin(menu_t*8+tx)
        draw_glow(surf, (255,150,40), tx, base_y-56, int(10*flicker), int(80*flicker), 2)
        pygame.draw.circle(surf, (255,180,60), (tx, base_y-56), int(4*flicker))

    # Заголовок
    pulse = 0.9 + 0.1*math.sin(menu_t*2)
    t1 = font_title.render("⚔  KINGDOM", True, (int(200*pulse), int(160*pulse), int(60*pulse)))
    t2 = font_title.render("DEFENSE  🏰", True, (int(180*pulse), int(220*pulse), int(100*pulse)))
    surf.blit(t1, (WIDTH//2-t1.get_width()//2, 40))
    surf.blit(t2, (WIDTH//2-t2.get_width()//2, 86))

    sep(surf, 140)

    sub = font_small.render("Защити королевство от орд врагов!", True, C_DIM)
    surf.blit(sub, (WIDTH//2-sub.get_width()//2, 150))

    sep(surf, 176)

    draw_btn(surf, "▶  ИГРАТЬ", WIDTH//2-110, 192, 220, 52,
             col=(18,50,18), hover_col=(25,68,22), brd=(70,180,70), fnt=font_big)

    draw_btn(surf, "ВЫЙТИ", WIDTH//2-60, 260, 120, 36, fnt=font_small)

    ver = font_tiny.render("v1.0  •  pygame  •  AAA Edition", True, (38,32,20))
    surf.blit(ver, (WIDTH//2-ver.get_width()//2, HEIGHT-20))


def draw_map_select(surf, hovered_map):
    surf.fill(C_BG)
    cen(surf, "ВЫБЕРИ КАРТУ", font_big, C_ACCENT, 30)
    sep(surf, 68)

    for i, m in enumerate(MAPS):
        x = 40; y = 88 + i*140
        w = WIDTH-80; h = 120
        hov = hovered_map == i
        bg  = (28,24,14) if hov else (20,17,10)
        brd = C_ACCENT if hov else C_BORDER
        pygame.draw.rect(surf, bg, (x,y,w,h), border_radius=12)
        pygame.draw.rect(surf, brd, (x,y,w,h), 2, border_radius=12)
        if hov: draw_glow(surf, (200,160,50), x+w//2, y+h//2, w//3, 15, 2)

        # Мини-превью карты
        prev_w, prev_h = 140, 88
        psurf = pygame.Surface((prev_w, prev_h))
        psurf.fill(C_GRASS)
        mini_grid = m['grid']
        tc_w = prev_w / COLS; tc_h = prev_h / ROWS
        for r in range(ROWS):
            for c in range(COLS):
                tile = mini_grid[r][c]
                px2 = int(c*tc_w); py2 = int(r*tc_h)
                pw2 = max(1, int(tc_w)+1); ph2 = max(1, int(tc_h)+1)
                col = {T_GRASS:C_GRASS2, T_PATH:C_PATH,
                       T_BASE:C_BASE, T_WATER:C_WATER, T_STONE:C_STONE}[tile]
                pygame.draw.rect(psurf, col, (px2,py2,pw2,ph2))
        pygame.draw.rect(psurf, C_BORDER, (0,0,prev_w,prev_h), 1)
        surf.blit(psurf, (x+8, y+16))

        # Текст
        nm = font_med.render(m['name'], True, C_ACCENT if hov else C_TEXT)
        ds = font_small.render(m['desc'], True, C_DIM)
        surf.blit(nm, (x+158, y+24))
        surf.blit(ds, (x+158, y+54))
        draw_btn(surf, "Выбрать →", x+158, y+80, 130, 28,
                 col=(18,50,18), hover_col=(25,68,22), brd=(70,180,70))

    sep(surf, HEIGHT-46)
    draw_btn(surf, "← Назад", 40, HEIGHT-38, 100, 28)


def draw_gameover(surf, score):
    ov = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    ov.fill((6,4,2,200)); surf.blit(ov,(0,0))
    cen(surf, "КОРОЛЕВСТВО ПАЛО", font_title, C_RED, HEIGHT//2-100)
    cen(surf, f"Убито врагов: {score}", font_big, C_TEXT, HEIGHT//2-44)
    draw_btn(surf, "ЕЩЁ РАЗ", WIDTH//2-160, HEIGHT//2+30, 140, 46, fnt=font_med)
    draw_btn(surf, "МЕНЮ",    WIDTH//2+20,  HEIGHT//2+30, 140, 46, fnt=font_med)


def draw_victory(surf, score, wave_t):
    surf.fill(C_BG)
    # Конфетти
    for i in range(40):
        x = (i*47+int(wave_t*80)) % WIDTH
        y = (i*73+int(wave_t*55)) % (HEIGHT-60)
        c = [(255,215,0),(200,255,100),(100,200,255),(255,120,180)][i%4]
        a = abs(math.sin(wave_t*2+i*0.5))
        pygame.draw.rect(surf, tuple(int(v*a) for v in c),
                         (x, y, 6, 6), border_radius=2)

    draw_glow(surf, (255,215,0), WIDTH//2, HEIGHT//2-80, 100, 100, 4)
    cen(surf, "🏆  ПОБЕДА!  🏆", font_title, C_WIN, HEIGHT//2-120)
    sep(surf, HEIGHT//2-68)
    cen(surf, "Королевство спасено!", font_big, C_TEXT, HEIGHT//2-50)
    cen(surf, f"Всего убито: {score}", font_med, C_GOLD, HEIGHT//2-8)
    sep(surf, HEIGHT//2+40)
    draw_btn(surf, "Сыграть снова", WIDTH//2-160, HEIGHT//2+60, 150, 46, fnt=font_med,
             col=(18,50,18), hover_col=(25,68,22), brd=(70,180,70))
    draw_btn(surf, "Меню",         WIDTH//2+20,  HEIGHT//2+60, 150, 46, fnt=font_med)


def draw_pause_overlay(surf):
    ov = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    ov.fill((4,3,2,160)); surf.blit(ov,(0,0))
    cen(surf, "— ПАУЗА —", font_big, C_TEXT, HEIGHT//2-60)
    sep(surf, HEIGHT//2-24, WIDTH//2-120, WIDTH//2+120)
    cen(surf, "[P] — продолжить", font_small, C_DIM, HEIGHT//2-4)
    draw_btn(surf, "Продолжить", WIDTH//2-160, HEIGHT//2+30, 140, 40)
    draw_btn(surf, "В меню",     WIDTH//2+20,  HEIGHT//2+30, 140, 40)

# ═══════════════════════════════════════════════════════════
#  ИГРОВОЕ СОСТОЯНИЕ
# ═══════════════════════════════════════════════════════════
scene          = "menu"
cur_map_idx    = 0
hovered_map    = -1
grid           = None
path_px        = []
towers         = []
enemies        = []
bullets_list   = []
wave_mgr       = None
wave_num       = 0
gold           = START_GOLD
lives          = START_LIVES
kills          = 0
wave_active    = False
wave_cd        = 0.0      # обратный отсчёт до авто-старта (0 = ручной)
paused         = False
selected_kind  = None     # Башня для постройки
selected_tower = None     # Башня на карте (ПКМ)
game_over      = False
victory        = False
victory_t      = 0.0
hovered_cell   = (-1,-1)  # Тайл под курсором
dt             = 0.0

def start_game(map_idx):
    global grid, path_px, towers, enemies, bullets_list, wave_mgr
    global wave_num, gold, lives, kills, wave_active, wave_cd
    global paused, selected_kind, selected_tower, game_over, victory, victory_t
    global float_texts
    m       = MAPS[map_idx]
    grid    = m['grid']
    path_px = wps_to_pixels(m['wps'])
    towers  = []; enemies = []; bullets_list = []
    wave_num= 0; gold=START_GOLD; lives=START_LIVES; kills=0
    wave_active=False; wave_cd=0.0; paused=False
    selected_kind=None; selected_tower=None
    game_over=False; victory=False; victory_t=0.0
    float_texts.clear(); particles.clear()
    _map_cache.clear()
    render_map(grid)

# ═══════════════════════════════════════════════════════════
#  ГЛАВНЫЙ ЦИКЛ
# ═══════════════════════════════════════════════════════════
game_surf = pygame.Surface((WIDTH, HEIGHT))

while True:
    raw_dt = clock.tick(FPS) / 1000.0
    dt     = min(raw_dt, 0.05)
    if shk_t > 0: shk_t -= raw_dt
    upd_tr(raw_dt)

    # ══════════════════════ МЕНЮ ══════════════════════
    if scene == "menu":
        draw_menu(game_surf, dt)
        draw_tr(game_surf)
        screen.blit(game_surf, (0,0))
        pygame.display.flip()

        for ev in pygame.event.get():
            if ev.type == pygame.QUIT: pygame.quit(); sys.exit()
            if ev.type == pygame.MOUSEBUTTONDOWN:
                if hit(WIDTH//2-110,192,220,52):
                    def _to_sel(): global scene; scene="map_select"
                    start_tr(_to_sel)
                if hit(WIDTH//2-60,260,120,36):
                    pygame.quit(); sys.exit()
            if ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_RETURN:
                    def _to_sel2(): global scene; scene="map_select"
                    start_tr(_to_sel2)
        continue

    # ══════════════════════ ВЫБОР КАРТЫ ══════════════════════
    if scene == "map_select":
        mx2, my2 = pygame.mouse.get_pos()
        hovered_map = -1
        for i in range(len(MAPS)):
            y = 88 + i*140
            if 40 <= mx2 <= WIDTH-40 and y <= my2 <= y+120:
                hovered_map = i

        draw_map_select(game_surf, hovered_map)
        draw_tr(game_surf)
        screen.blit(game_surf, (0,0))
        pygame.display.flip()

        for ev in pygame.event.get():
            if ev.type == pygame.QUIT: pygame.quit(); sys.exit()
            if ev.type == pygame.MOUSEBUTTONDOWN:
                for i in range(len(MAPS)):
                    y = 88 + i*140
                    if hit(40,y,WIDTH-80,120):
                        idx = i
                        def _start_game(ii=idx):
                            global scene, cur_map_idx
                            cur_map_idx = ii
                            start_game(ii)
                            scene = "game"
                        start_tr(_start_game)
                if hit(40, HEIGHT-38, 100, 28):
                    def _back(): global scene; scene="menu"
                    start_tr(_back)
            if ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_ESCAPE:
                    def _back2(): global scene; scene="menu"
                    start_tr(_back2)
        continue

    # ══════════════════════ ИГРА ══════════════════════
    keys = pygame.key.get_pressed()
    mx, my = pygame.mouse.get_pos()

    # Тайл под курсором
    if mx < MAP_W and my < MAP_H:
        hovered_cell = (mx//TILE, my//TILE)
    else:
        hovered_cell = (-1,-1)

    for ev in pygame.event.get():
        if ev.type == pygame.QUIT: pygame.quit(); sys.exit()

        if ev.type == pygame.KEYDOWN:
            if ev.key == pygame.K_p and not game_over and not victory:
                paused = not paused
            if ev.key == pygame.K_ESCAPE:
                if paused:
                    def _gm(): global scene; scene="menu"
                    start_tr(_gm)
                elif not game_over:
                    paused = True

        if ev.type == pygame.MOUSEBUTTONDOWN:
            if game_over:
                if hit(WIDTH//2-160, HEIGHT//2+30, 140, 46):
                    start_game(cur_map_idx)
                if hit(WIDTH//2+20, HEIGHT//2+30, 140, 46):
                    def _gm2(): global scene; scene="menu"
                    start_tr(_gm2)
                continue

            if victory:
                if hit(WIDTH//2-160, HEIGHT//2+60, 150, 46):
                    start_game(cur_map_idx)
                if hit(WIDTH//2+20, HEIGHT//2+60, 150, 46):
                    def _vm(): global scene; scene="menu"
                    start_tr(_vm)
                continue

            if paused:
                if hit(WIDTH//2-160, HEIGHT//2+30, 140, 40):
                    paused = False
                if hit(WIDTH//2+20, HEIGHT//2+30, 140, 40):
                    def _pm(): global scene; scene="menu"
                    start_tr(_pm)
                continue

            # ── Клик по панели ──
            if mx >= PANEL_X:
                kind = get_tower_btn_kind(my)
                if kind:
                    if selected_kind == kind:
                        selected_kind = None
                    else:
                        selected_kind = kind
                        selected_tower = None

                # Апгрейд
                if selected_tower and my < MAP_H:
                    up_y = get_upgrade_btn_y(selected_tower)
                    if hit(PANEL_X+8, up_y, PANEL_W-16, 30):
                        if gold >= selected_tower.upgrade_cost and selected_tower.level < 3:
                            gold -= selected_tower.upgrade_cost
                            selected_tower.upgrade()
                            play('build')
                            add_float(int(selected_tower.x), int(selected_tower.y)-30,
                                      f"Lv{selected_tower.level}↑", (100,255,100))
                    # Снести
                    if hit(PANEL_X+8, up_y+42, PANEL_W-16, 28):
                        towers.remove(selected_tower)
                        gold += 20
                        add_float(int(selected_tower.x), int(selected_tower.y)-20, "+20💰")
                        selected_tower = None

            # ── Клик по карте ──
            elif my < MAP_H:
                col2, row2 = hovered_cell
                if 0 <= row2 < ROWS and 0 <= col2 < COLS:
                    tile = grid[row2][col2]

                    if ev.button == 3:  # ПКМ — выбор башни
                        selected_kind  = None
                        selected_tower = None
                        for tw in towers:
                            if tw.col == col2 and tw.row == row2:
                                selected_tower = tw; break

                    elif ev.button == 1:  # ЛКМ
                        if selected_kind:
                            cost = TOWER_DATA[selected_kind]['cost']
                            # Можно строить только на траве
                            if tile == T_GRASS and gold >= cost:
                                # Проверить, нет ли башни
                                occupied = any(tw.col==col2 and tw.row==row2 for tw in towers)
                                if not occupied:
                                    towers.append(Tower(selected_kind, col2, row2))
                                    gold -= cost
                                    play('build')
                                    add_float(col2*TILE+TILE//2, row2*TILE-10,
                                              f"-{cost}💰", (220,80,80))
                        else:
                            # Снять выделение
                            selected_tower = None

            # ── Старт волны ──
            if not wave_active and my >= MAP_H and my < MAP_H+60:
                if hit(MAP_W//2-110, MAP_H+14, 220, 32) and not wave_active:
                    if wave_num < MAX_WAVES:
                        wave_num += 1
                        wave_mgr = WaveManager(path_px, wave_num)
                        wave_active = True
                        play('wave')

    # ── ЛОГИКА ──
    if not paused and not game_over and not victory:
        # Волна
        if wave_active and wave_mgr:
            new_e = wave_mgr.update(dt)
            enemies.extend(new_e)

            # Обновить врагов
            for e in enemies[:]:
                e.update(dt)
                if e.reached:
                    lives -= e.dmg
                    do_shake(4, 0.25); play('base_hit')
                    add_float(MAP_W//2, MAP_H//2, f"-{e.dmg}❤", C_RED)
                    enemies.remove(e)
                    if lives <= 0:
                        game_over = True
                elif not e.alive:
                    gold   += e.reward
                    kills  += 1
                    spawn_particles(int(e.x), int(e.y), e.color, n=15, speed=4, life=0.5, size=4)
                    play('enemy_die')
                    add_float(int(e.x), int(e.y)-20, f"+{e.reward}💰")
                    enemies.remove(e)

            # Проверить конец волны
            if wave_mgr.all_dead:
                wave_active = False
                wave_mgr    = None
                if wave_num >= MAX_WAVES:
                    victory   = True
                    victory_t = 0.0
                    play('victory')

        # Башни
        for tw in towers:
            tw.update(dt, enemies, bullets_list)

        # Пули
        for b in bullets_list[:]:
            killed = b.update(dt, enemies)
            if not b.alive:
                bullets_list.remove(b)

        if victory: victory_t += dt

    # ── ОТРИСОВКА ──
    game_surf.fill(C_BG)

    if scene == "game":
        # Карта
        map_surf = render_map(grid)
        game_surf.blit(map_surf, (0, 0))

        # Радиус башни при наведении / выборе
        if hovered_cell != (-1,-1) and selected_kind:
            hc, hr = hovered_cell
            if 0 <= hr < ROWS and 0 <= hc < COLS:
                # Превью башни
                rng = TOWER_DATA[selected_kind]['range']
                col2 = TOWER_COLS[selected_kind]
                rs = pygame.Surface((rng*2+2, rng*2+2), pygame.SRCALPHA)
                pygame.draw.circle(rs, (*col2, 25), (rng+1, rng+1), rng)
                pygame.draw.circle(rs, (*col2, 80), (rng+1, rng+1), rng, 1)
                px2 = hc*TILE+TILE//2; py2 = hr*TILE+TILE//2
                game_surf.blit(rs, (px2-rng-1, py2-rng-1))
                # Подсветка тайла
                tile = grid[hr][hc]
                can_build = tile == T_GRASS and gold >= TOWER_DATA[selected_kind]['cost']
                can_build = can_build and not any(tw.col==hc and tw.row==hr for tw in towers)
                hov_col = (80,200,80,60) if can_build else (200,60,60,60)
                hs = pygame.Surface((TILE, TILE), pygame.SRCALPHA)
                hs.fill(hov_col)
                game_surf.blit(hs, (hc*TILE, hr*TILE))

        # Радиус выбранной башни
        if selected_tower:
            selected_tower.draw_range(game_surf)

        # Башни
        for tw in towers:
            tw.draw(game_surf)

        # Пули
        for b in bullets_list:
            b.draw(game_surf)

        # Враги
        for e in enemies:
            e.draw(game_surf)

        # Частицы
        upd_particles(game_surf, dt if not paused else 0)
        upd_floats(game_surf, dt if not paused else 0)

        # Панель
        draw_panel(game_surf, gold, lives, wave_num,
                   selected_kind, selected_tower, hovered_cell)

        # HUD
        draw_hud(game_surf, wave_num, gold, lives, wave_cd, paused, wave_active)

        # Game over / victory
        if game_over:
            draw_gameover(game_surf, kills)
        elif victory:
            draw_victory(game_surf, kills, victory_t)
        elif paused:
            draw_pause_overlay(game_surf)

    draw_tr(game_surf)
    ox, oy = get_shake()
    screen.fill(C_BG)
    screen.blit(game_surf, (ox, oy))
    pygame.display.flip()