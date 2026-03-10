#!/usr/bin/env python3
"""
main_ui.py — Pygame graphical interface for ProjectStory.

Layout:
  ┌─────────────────────────────┬──────────────────┐
  │  Narrative / Text Log       │  Player Stats    │
  │  (scrollable)               │                  │
  │                             │  ──────────────  │
  │                             │  Enemy Stats     │
  ├─────────────────────────────│  (during combat) │
  │  Action Bar                 │                  │
  └─────────────────────────────┴──────────────────┘

Run:  story_envi/Scripts/python main_ui.py
"""

import os, sys, threading, queue, textwrap, math, time, random
import pygame
from pygame.locals import *

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

# ── Inter-thread queues ───────────────────────────────────────────────────────
OUT_Q: "queue.Queue[tuple]" = queue.Queue()   # game → UI
IN_Q:  "queue.Queue[str]"   = queue.Queue()   # UI  → game
GAME_RUNNING    = True   # set to False on window close so game thread can exit
IMAGES_ENABLED  = True   # toggled by the banner button; read by the game thread

# ── Window ────────────────────────────────────────────────────────────────────
W, H = 1280, 800
FPS  = 60
TITLE = "ProjectStory"

# ── Colour palette ────────────────────────────────────────────────────────────
BG         = ( 10,  10,  22)
PANEL      = ( 20,  20,  40)
PANEL_DARK = ( 12,  12,  28)
BORDER     = ( 55,  45,  80)
BORDER_BRT = ( 90,  75, 130)
GOLD       = (200, 168,  75)
GOLD_D     = (140, 110,  40)
TEXT       = (218, 208, 188)
TEXT_DIM   = (130, 120, 108)
TEXT_BRT   = (255, 245, 220)
HP_HI      = ( 60, 200,  80)
HP_MID     = (220, 190,  40)
HP_LO      = (220,  50,  50)
BTN        = ( 35,  30,  58)
BTN_HOV    = ( 65,  55, 100)
BTN_PRE    = (100,  80, 148)
BTN_TXT    = (235, 225, 205)
STATUS_C   = ( 90, 170, 255)
XP_C       = ( 80, 140, 220)
CRIT_C     = (255, 180,  30)
SEP_C      = ( 50,  45,  70)
RED_C      = (200,  55,  55)
NARR_C     = (240, 230, 210)
STORY_C    = (210, 185, 100)

# ── Layout ────────────────────────────────────────────────────────────────────
PAD    = 10
SIDE_W = 370
ACT_H  = 205
BNR_H  = 62                              # top banner bar height
TEXT_W = W - SIDE_W - PAD * 3
TEXT_H = H - ACT_H - PAD * 3 - BNR_H   # ~527 px

R_TEXT = pygame.Rect(PAD,              BNR_H + PAD,           TEXT_W, TEXT_H)
R_ACT  = pygame.Rect(PAD,             H - ACT_H - PAD,       TEXT_W, ACT_H)
R_SIDE = pygame.Rect(W - SIDE_W - PAD, BNR_H + PAD,          SIDE_W, H - BNR_H - PAD * 2)


# ── Utilities ─────────────────────────────────────────────────────────────────

def hp_color(cur: int, max_: int) -> tuple:
    if max_ <= 0:
        return HP_LO
    r = cur / max_
    if r > 0.6:
        return HP_HI
    if r > 0.3:
        return HP_MID
    return HP_LO


def draw_bar(surf, rect, cur: int, max_: int, fg: tuple, bg=(28, 24, 44)):
    pygame.draw.rect(surf, bg, rect, border_radius=3)
    if max_ > 0 and cur > 0:
        fw = max(1, int(rect.width * cur / max_))
        pygame.draw.rect(surf, fg, pygame.Rect(rect.x, rect.y, fw, rect.height), border_radius=3)
    pygame.draw.rect(surf, BORDER, rect, 1, border_radius=3)


def clamp_color(c, alpha=1.0) -> tuple:
    return tuple(max(0, min(255, int(v * alpha))) for v in c)


# ── Session usage tracker ─────────────────────────────────────────────────────

class UsageTracker:
    """Thread-safe accumulator for API token and image usage."""

    # gpt-4o-mini pricing (USD per token, Nov 2024)
    _PRICE_IN    = 0.150 / 1_000_000   # $0.150 per 1M input tokens
    _PRICE_OUT   = 0.600 / 1_000_000   # $0.600 per 1M output tokens
    # gpt-image-1 low-quality 1024×1024
    _PRICE_IMG   = 0.011               # $0.011 per image
    _USD_TO_EUR  = 0.92                # approximate conversion

    def __init__(self):
        import threading as _thr
        self._lock      = _thr.Lock()
        self.tokens_in  = 0
        self.tokens_out = 0
        self.images     = 0

    def add_text(self, n_in: int, n_out: int):
        with self._lock:
            self.tokens_in  += n_in
            self.tokens_out += n_out

    def add_image(self):
        with self._lock:
            self.images += 1

    @property
    def text_cost_usd(self) -> float:
        return self.tokens_in * self._PRICE_IN + self.tokens_out * self._PRICE_OUT

    @property
    def image_cost_usd(self) -> float:
        return self.images * self._PRICE_IMG

    @property
    def total_eur(self) -> float:
        return (self.text_cost_usd + self.image_cost_usd) * self._USD_TO_EUR

    @property
    def text_eur(self) -> float:
        return self.text_cost_usd * self._USD_TO_EUR

    @property
    def image_eur(self) -> float:
        return self.image_cost_usd * self._USD_TO_EUR


def _fmt_eur(x: float) -> str:
    if x < 0.0001:
        return "€0.0000"
    if x < 0.01:
        return f"€{x:.4f}"
    return f"€{x:.3f}"


USAGE = UsageTracker()


def draw_tooltip(surf: pygame.Surface, text: str, anchor_rect: pygame.Rect, font) -> None:
    """Draw a floating tooltip centered above (or below) anchor_rect."""
    MAX_W = 320
    PAD_X, PAD_Y = 12, 9

    # Word-wrap
    lines = []
    for para in text.split("\n"):
        words = para.split()
        cur   = []
        for w in words:
            if font.size(" ".join(cur + [w]))[0] <= MAX_W - PAD_X * 2:
                cur.append(w)
            else:
                if cur:
                    lines.append(font.render(" ".join(cur), True, TEXT))
                cur = [w]
        if cur:
            lines.append(font.render(" ".join(cur), True, TEXT))

    if not lines:
        return

    lh   = font.get_height() + 3
    tw   = max(s.get_width() for s in lines) + PAD_X * 2
    th   = len(lines) * lh + PAD_Y * 2

    # Position: centered above the anchor, flipped below if it would clip the top
    tx = anchor_rect.centerx - tw // 2
    ty = anchor_rect.top - th - 8
    if ty < BNR_H + 4:
        ty = anchor_rect.bottom + 8
    # Clamp horizontally
    tx = max(PAD, min(W - tw - PAD, tx))

    # Shadow
    shadow_r = pygame.Rect(tx + 3, ty + 3, tw, th)
    shadow_s = pygame.Surface((tw, th), pygame.SRCALPHA)
    shadow_s.fill((0, 0, 0, 80))
    surf.blit(shadow_s, (shadow_r.x, shadow_r.y))

    # Panel
    tip_rect = pygame.Rect(tx, ty, tw, th)
    pygame.draw.rect(surf, PANEL_DARK, tip_rect, border_radius=5)
    pygame.draw.rect(surf, GOLD,       tip_rect, 1, border_radius=5)

    # Text
    for i, line_surf in enumerate(lines):
        surf.blit(line_surf, (tx + PAD_X, ty + PAD_Y + i * lh))


# ══════════════════════════════════════════════════════════════════════════════
# UI COMPONENTS
# ══════════════════════════════════════════════════════════════════════════════

class Button:
    def __init__(self, rect, label: str, value=None, color=None, text_color=None, tooltip: str = ""):
        self.rect    = pygame.Rect(rect)
        self.label   = label
        self.value   = value if value is not None else label
        self._col    = color or BTN
        self._tcol   = text_color or BTN_TXT
        self.tooltip = tooltip
        self.hovered = False
        self.pressed = False

    def draw(self, surf, font):
        col = BTN_PRE if self.pressed else (BTN_HOV if self.hovered else self._col)
        pygame.draw.rect(surf, col, self.rect, border_radius=5)
        bdr = GOLD if self.hovered else (BORDER_BRT if self.pressed else BORDER)
        pygame.draw.rect(surf, bdr, self.rect, 1, border_radius=5)
        lbl = font.render(self.label, True, self._tcol)
        surf.blit(lbl, lbl.get_rect(center=self.rect.center))

    def update(self, mouse_pos, mouse_down):
        self.hovered = self.rect.collidepoint(mouse_pos)
        self.pressed = self.hovered and mouse_down

    def clicked(self, event) -> bool:
        return (event.type == MOUSEBUTTONUP and event.button == 1
                and self.rect.collidepoint(event.pos))


class TextInput:
    def __init__(self, rect, placeholder=""):
        self.rect        = pygame.Rect(rect)
        self.placeholder = placeholder
        self.text        = ""
        self._cursor_vis = True
        self._cursor_t   = 0

    def handle_event(self, event):
        if event.type == KEYDOWN:
            if event.key == K_BACKSPACE:
                self.text = self.text[:-1]
            elif event.key == K_RETURN:
                return self.text
            elif event.unicode and len(self.text) < 30:
                self.text += event.unicode
        return None

    def update(self, dt):
        self._cursor_t += dt
        if self._cursor_t > 530:
            self._cursor_vis = not self._cursor_vis
            self._cursor_t = 0

    def draw(self, surf, font):
        pygame.draw.rect(surf, PANEL_DARK, self.rect, border_radius=4)
        pygame.draw.rect(surf, GOLD, self.rect, 1, border_radius=4)
        disp  = self.text or self.placeholder
        col   = TEXT if self.text else TEXT_DIM
        cursor = "|" if self._cursor_vis else " "
        s = font.render(disp + cursor, True, col)
        surf.blit(s, (self.rect.x + 8, self.rect.y + (self.rect.h - s.get_height()) // 2))


class TextLog:
    """Scrollable narrative text panel."""

    def __init__(self, rect: pygame.Rect, line_height: int = 23):
        self.rect   = rect
        self.line_h = line_height
        # lines: list of ("line", surface) | ("blank",) | ("sep",)
        self._lines: list = []
        self._scroll     = 0      # current scroll offset in px

    def _total_height(self) -> int:
        h = 0
        for entry in self._lines:
            if entry[0] == "line":
                h += self.line_h
            elif entry[0] == "blank":
                h += self.line_h // 2
            elif entry[0] == "sep":
                h += 14
        return h

    def add_text(self, text: str, font, color=TEXT, wrap_width: int = None):
        w = wrap_width or (self.rect.width - 22)
        for para in text.split("\n"):
            if not para.strip():
                self._lines.append(("blank",))
                continue
            words = para.split()
            cur   = []
            for word in words:
                test = " ".join(cur + [word])
                if font.size(test)[0] <= w:
                    cur.append(word)
                else:
                    if cur:
                        self._lines.append(("line", font.render(" ".join(cur), True, color)))
                    cur = [word]
            if cur:
                self._lines.append(("line", font.render(" ".join(cur), True, color)))
        self._lines.append(("blank",))
        self._scroll_to_bottom()

    def add_separator(self):
        self._lines.append(("sep",))
        self._scroll_to_bottom()

    def _scroll_to_bottom(self):
        excess = self._total_height() - self.rect.height + 20
        self._scroll = max(0, excess)

    def scroll_by(self, delta: int):
        max_s  = max(0, self._total_height() - self.rect.height + 20)
        self._scroll = max(0, min(max_s, self._scroll + delta))

    def draw(self, surf):
        surf.set_clip(self.rect)
        pygame.draw.rect(surf, PANEL, self.rect, border_radius=6)
        pygame.draw.rect(surf, BORDER, self.rect, 1, border_radius=6)

        y = self.rect.y + 10 - self._scroll
        for entry in self._lines:
            kind = entry[0]
            if kind == "line":
                if self.rect.y <= y <= self.rect.bottom:
                    surf.blit(entry[1], (self.rect.x + 11, y))
                y += self.line_h
            elif kind == "blank":
                y += self.line_h // 2
            elif kind == "sep":
                mid = y + 5
                if self.rect.y <= mid <= self.rect.bottom:
                    pygame.draw.line(surf, SEP_C,
                                     (self.rect.x + 14, mid),
                                     (self.rect.right - 14, mid), 1)
                y += 14

        # Scroll indicator
        th = self._total_height()
        if th > self.rect.height:
            bar_h   = max(30, int(self.rect.height * self.rect.height / th))
            bar_y   = int(self.rect.y + self._scroll / th * self.rect.height)
            pygame.draw.rect(surf, BORDER,
                             pygame.Rect(self.rect.right - 5, bar_y, 3, bar_h), border_radius=2)

        surf.set_clip(None)


class StatsPanel:
    """Right-side panel showing player and enemy stats."""

    def __init__(self, rect: pygame.Rect):
        self.rect    = rect
        self.player  = None
        self.enemy   = None
        self.setting = ""
        self._image: pygame.Surface | None = None
        self._image_rect = None

    def set_image(self, surface: pygame.Surface | None):
        self._image = surface

    def draw(self, surf, fonts):
        pygame.draw.rect(surf, PANEL, self.rect, border_radius=6)
        pygame.draw.rect(surf, BORDER, self.rect, 1, border_radius=6)

        fn_h  = fonts["heading"]
        fn    = fonts["body"]
        fn_sm = fonts["small"]

        x  = self.rect.x + 12
        y  = self.rect.y + 10
        rw = self.rect.width - 24

        # Setting
        if self.setting:
            s = fn_sm.render(f"World: {self.setting}", True, TEXT_DIM)
            surf.blit(s, (x, y))
            y += s.get_height() + 6
            pygame.draw.line(surf, SEP_C, (x, y), (x + rw, y))
            y += 10

        # ── Player ────────────────────────────────────────────────────────────
        if self.player:
            p = self.player
            title = fn_h.render(p.name, True, GOLD)
            surf.blit(title, (x, y))
            y += title.get_height() + 2

            cls_s = fn_sm.render(f"{p.class_name}  ·  Level {p.level}", True, TEXT_DIM)
            surf.blit(cls_s, (x, y))
            y += cls_s.get_height() + 8

            # HP
            hp_s = fn_sm.render(f"HP   {p.current_hp} / {p.max_hp}", True, TEXT)
            surf.blit(hp_s, (x, y))
            y += hp_s.get_height() + 3
            draw_bar(surf, pygame.Rect(x, y, rw, 13), p.current_hp, p.max_hp,
                     hp_color(p.current_hp, p.max_hp))
            y += 17

            # XP
            xp_cap = (p.xp_to_next_level + p.xp) if p.xp_to_next_level > 0 else max(p.xp, 1)
            xp_s   = fn_sm.render(
                f"XP   {p.xp}" + (f" / {xp_cap}" if p.xp_to_next_level > 0 else " (MAX)"),
                True, TEXT_DIM)
            surf.blit(xp_s, (x, y))
            y += xp_s.get_height() + 3
            draw_bar(surf, pygame.Rect(x, y, rw, 7), p.xp, xp_cap, XP_C)
            y += 12

            # AC / attack
            ac_s = fn_sm.render(
                f"AC {p.ac}   Atk +{p.attack_bonus}   Dmg {p.damage_dice}+{p.damage_bonus}",
                True, TEXT)
            surf.blit(ac_s, (x, y))
            y += ac_s.get_height() + 6

            # Six stats grid  (3 columns × 2 rows)
            stats = [("STR", p.STR), ("DEX", p.DEX), ("CON", p.CON),
                     ("INT", p.INT), ("WIS", p.WIS), ("CHA", p.CHA)]
            col_w = rw // 3
            for i, (sn, sv) in enumerate(stats):
                mod  = (sv - 10) // 2
                sign = "+" if mod >= 0 else ""
                s = fn_sm.render(f"{sn} {sv:2d}({sign}{mod})", True, TEXT_DIM)
                cx = x + (i % 3) * col_w
                cy = y + (i // 3) * (s.get_height() + 3)
                surf.blit(s, (cx, cy))
            y += (fn_sm.get_height() + 3) * 2 + 4

            # Consumables
            consumables = [it for it in p.inventory if it.uses is not None]
            if consumables:
                y += 2
                inv_h = fn_sm.render("Inventory:", True, GOLD)
                surf.blit(inv_h, (x, y))
                y += inv_h.get_height() + 2
                for it in consumables[:4]:
                    s = fn_sm.render(f"  {it.name}  (x{it.uses})", True, TEXT_DIM)
                    surf.blit(s, (x, y))
                    y += s.get_height() + 2

            # Spell slots
            if p.class_name == "Mage" and p.spell_slots:
                total = sum(p.spell_slots.values())
                sp_s  = fn_sm.render(f"Spell slots: {total}", True, STATUS_C)
                surf.blit(sp_s, (x, y))
                y += sp_s.get_height() + 4

        # Separator
        pygame.draw.line(surf, SEP_C, (x, y), (x + rw, y))
        y += 10

        # ── Enemy ─────────────────────────────────────────────────────────────
        if self.enemy:
            e = self.enemy

            # Boss image (thumbnail)
            if self._image:
                ih   = min(140, self.rect.bottom - y - 120)
                iw   = int(ih * self._image.get_width() / self._image.get_height())
                iw   = min(iw, rw)
                scaled = pygame.transform.smoothscale(self._image, (iw, ih))
                ix   = x + (rw - iw) // 2
                surf.blit(scaled, (ix, y))
                y += ih + 8

            rank  = "BOSS" if e.is_boss else "ENEMY"
            col   = RED_C if e.is_boss else TEXT_BRT
            et    = fn_h.render(e.short_name, True, col)
            surf.blit(et, (x, y))
            y += et.get_height() + 2

            rs = fn_sm.render(f"{rank}  ·  Level {e.level}", True, TEXT_DIM)
            surf.blit(rs, (x, y))
            y += rs.get_height() + 8

            hp_s = fn_sm.render(f"HP   {e.current_hp} / {e.max_hp}", True, TEXT)
            surf.blit(hp_s, (x, y))
            y += hp_s.get_height() + 3
            draw_bar(surf, pygame.Rect(x, y, rw, 13), e.current_hp, e.max_hp, RED_C)
            y += 17

            ac_s = fn_sm.render(
                f"AC {e.ac}   Atk +{e.attack_bonus}   Dmg {e.damage_dice}+{e.damage_bonus}",
                True, TEXT)
            surf.blit(ac_s, (x, y))
            y += ac_s.get_height() + 4

            if e.description:
                for dl in textwrap.wrap(e.description, 38)[:3]:
                    ds = fn_sm.render(dl, True, TEXT_DIM)
                    surf.blit(ds, (x, y))
                    y += ds.get_height() + 2


class Spinner:
    def __init__(self):
        self.angle  = 0.0
        self.active = False
        self.label  = "Loading..."

    def update(self, dt):
        if self.active:
            self.angle = (self.angle + 4) % 360

    def draw(self, surf, cx, cy, font):
        if not self.active:
            return
        r = 16
        for i in range(8):
            a   = math.radians(self.angle + i * 45)
            alpha = max(0, 255 - i * 30)
            col = clamp_color(STATUS_C, alpha / 255)
            px  = int(cx + r * math.cos(a))
            py  = int(cy + r * math.sin(a))
            pygame.draw.circle(surf, col, (px, py), 4)
        lbl = font.render(self.label, True, STATUS_C)
        surf.blit(lbl, lbl.get_rect(center=(cx, cy + 32)))


class ActionBar:
    """
    Bottom panel with interchangeable modes:
      "loading"    — spinner only
      "choices"    — clickable buttons (max 3 per row)
      "text_input" — text field + submit
      "confirm"    — single Continue button
    """

    def __init__(self, rect: pygame.Rect):
        self.rect         = rect
        self.mode         = "loading"
        self.prompt       = ""
        self.buttons: list[Button] = []
        self._text_input: TextInput | None = None
        self._submit_btn:  Button | None = None
        self._confirm_btn: Button | None = None

    # ── Setters ───────────────────────────────────────────────────────────────

    def set_loading(self, label: str = "Generating..."):
        self.mode   = "loading"
        self.prompt = label

    def set_choices(self, prompt: str, choices: list):
        """choices: list of (label, value) or (label, value, tooltip) tuples."""
        self.mode   = "choices"
        self.prompt = prompt
        self.buttons = []

        n    = len(choices)
        cols = min(3, n)
        rows = math.ceil(n / cols)
        bw   = (self.rect.width - 20 - (cols - 1) * 8) // cols
        bh   = min(50, (self.rect.height - 55 - (rows - 1) * 8) // rows)
        sy   = self.rect.y + 46

        for idx, item in enumerate(choices):
            label, value = item[0], item[1]
            tip = item[2] if len(item) > 2 else ""
            col = idx % cols
            row = idx // cols
            bx  = self.rect.x + 10 + col * (bw + 8)
            by  = sy + row * (bh + 8)
            self.buttons.append(Button((bx, by, bw, bh), label, value, tooltip=tip))

    def set_text_input(self, prompt: str):
        self.mode   = "text_input"
        self.prompt = prompt
        iw = self.rect.width - 140
        ix = self.rect.x + 10
        iy = self.rect.y + 52
        self._text_input = TextInput((ix, iy, iw, 42), placeholder="Type here and press Enter...")
        sx = ix + iw + 10
        self._submit_btn = Button((sx, iy, 120, 42), "Confirm →")

    def set_confirm(self, label: str = "Continue →"):
        self.mode   = "confirm"
        self.prompt = ""
        bw, bh = 240, 52
        bx = self.rect.x + (self.rect.width - bw) // 2
        by = self.rect.y + (self.rect.height - bh) // 2 + 12
        self._confirm_btn = Button((bx, by, bw, bh), label, color=BTN_HOV)

    # ── Event handling ────────────────────────────────────────────────────────

    def handle_event(self, event, fonts=None):
        """Return chosen value string, or None if nothing selected yet."""
        if self.mode == "choices":
            for btn in self.buttons:
                if btn.clicked(event):
                    return btn.value
            # Keyboard shortcuts: 1–9
            if event.type == KEYDOWN and K_1 <= event.key <= K_9:
                idx = event.key - K_1
                if idx < len(self.buttons):
                    return self.buttons[idx].value

        elif self.mode == "text_input":
            if self._text_input:
                result = self._text_input.handle_event(event)
                if result is not None:
                    return result or "Adventurer"
            if self._submit_btn and self._submit_btn.clicked(event):
                txt = self._text_input.text if self._text_input else ""
                return txt or "Adventurer"

        elif self.mode == "confirm":
            if self._confirm_btn and self._confirm_btn.clicked(event):
                return "confirm"
            if event.type == KEYDOWN and event.key in (K_RETURN, K_SPACE):
                return "confirm"

        return None

    def update(self, mouse_pos, mouse_down, dt):
        if self.mode == "choices":
            for btn in self.buttons:
                btn.update(mouse_pos, mouse_down)
        elif self.mode == "text_input":
            if self._text_input:
                self._text_input.update(dt)
            if self._submit_btn:
                self._submit_btn.update(mouse_pos, mouse_down)
        elif self.mode == "confirm":
            if self._confirm_btn:
                self._confirm_btn.update(mouse_pos, mouse_down)

    def get_hovered_tooltip(self):
        """Return (tooltip_text, button_rect) for the first hovered button with a tooltip, or (None, None)."""
        if self.mode == "choices":
            for btn in self.buttons:
                if btn.hovered and btn.tooltip:
                    return btn.tooltip, btn.rect
        return None, None

    def draw(self, surf, fonts, spinner: Spinner):
        pygame.draw.rect(surf, PANEL, self.rect, border_radius=6)
        pygame.draw.rect(surf, BORDER, self.rect, 1, border_radius=6)

        fn    = fonts["body"]
        fn_sm = fonts["small"]

        if self.mode == "loading":
            spinner.draw(surf,
                         self.rect.centerx,
                         self.rect.y + self.rect.height // 2 - 10,
                         fn)
            return

        # Prompt text
        if self.prompt:
            ps = fn.render(self.prompt, True, GOLD)
            surf.blit(ps, (self.rect.x + 12, self.rect.y + 12))

        if self.mode == "choices":
            for btn in self.buttons:
                btn.draw(surf, fn_sm)

        elif self.mode == "text_input":
            if self._text_input:
                self._text_input.draw(surf, fn)
            if self._submit_btn:
                self._submit_btn.draw(surf, fn_sm)

        elif self.mode == "confirm":
            if self._confirm_btn:
                # Resize button width to fit text, with padding
                text_w = fn.size(self._confirm_btn.label)[0]
                new_w  = max(240, text_w + 48)
                bh     = self._confirm_btn.rect.height
                bx     = self.rect.x + (self.rect.width - new_w) // 2
                by     = self._confirm_btn.rect.y
                self._confirm_btn.rect = pygame.Rect(bx, by, new_w, bh)
                self._confirm_btn.draw(surf, fn)


# ══════════════════════════════════════════════════════════════════════════════
# GAME I/O HELPERS  (called from game thread)
# ══════════════════════════════════════════════════════════════════════════════

def _ui_text(text: str, style: str = "normal"):
    OUT_Q.put(("text", text, style))


def _ui_separator():
    OUT_Q.put(("separator",))


def _ui_set_player(player):
    OUT_Q.put(("player", player))


def _ui_set_enemy(enemy):
    OUT_Q.put(("enemy", enemy))


def _ui_set_setting(setting: str):
    OUT_Q.put(("setting", setting))


def _ui_show_image(path: str):
    OUT_Q.put(("image", path))


def _ui_input_request(mode: str, prompt: str = "", choices: list = None) -> str:
    """Send input request to UI, block game thread until user responds."""
    global GAME_RUNNING
    OUT_Q.put(("input_request", {
        "mode":    mode,
        "prompt":  prompt,
        "choices": choices or [],
    }))
    while GAME_RUNNING:
        try:
            return IN_Q.get(timeout=0.5)
        except queue.Empty:
            continue
    return ""


# ══════════════════════════════════════════════════════════════════════════════
# UI-AWARE NARRATOR
# ══════════════════════════════════════════════════════════════════════════════

class UIAwareNarrator:
    """Mirrors narrator.Narrator but routes all output through OUT_Q."""

    def __init__(self, openai_handler, setting: str, prompt_handler):
        self.openai_handler = openai_handler
        self.setting        = setting
        base = prompt_handler.get_preprompt("preprompt_narrator.txt")
        self.system_prompt  = base.replace("[[SETTING]]", setting)
        self._log: list[str] = []

    def _narrate(self, fact_block: str, max_tokens: int = 120, temperature: float = 0.85) -> str:
        OUT_Q.put(("input_request", {"mode": "loading", "prompt": "Narrating...", "choices": []}))
        messages = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user",   "content": fact_block},
        ]
        text = self.openai_handler.generate_AI_response(
            messages, max_tokens=max_tokens, temperature=temperature
        )
        self._log.append(text)
        _ui_text(text, "narrative")
        return text

    def describe_room(self, room, player, zone: int):
        from models import Room
        enemy_line = (
            f"An enemy is present: {room.enemy.name}."
            if room.enemy else "The area appears safe."
        )
        fact = (
            f"GAME STATE:\nZone {zone} | Setting: {self.setting}\n"
            f"Player: {player.name} ({player.class_name}) HP {player.current_hp}/{player.max_hp}\n"
            f"{enemy_line}\n"
            f"Task: Describe the location in 2-3 sentences. Establish atmosphere "
            f"and hint at danger if an enemy is present."
        )
        self._narrate(fact, max_tokens=120)

    def narrate_combat_start(self, enemy, player):
        rank = "a fearsome boss" if enemy.is_boss else "an enemy"
        fact = (
            f"GAME STATE:\n"
            f"Player: {player.name} ({player.class_name}) HP {player.current_hp}/{player.max_hp} | AC {player.ac}\n"
            f"Enemy encountered: {enemy.name} — {rank} | HP {enemy.current_hp}/{enemy.max_hp} | AC {enemy.ac}\n"
            f"Task: Describe the enemy's appearance and the tension as combat begins. 2-3 sentences."
        )
        self._narrate(fact, max_tokens=100)

    def narrate_attack(self, result: dict):
        if result["is_fumble"]:
            outcome = "FUMBLE — automatic miss, attack goes wide"
        elif result["is_crit"]:
            outcome = f"CRITICAL HIT — dealt {result['damage']} damage (double dice)"
        elif result["is_hit"]:
            outcome = f"HIT — dealt {result['damage']} damage"
        else:
            outcome = f"MISS — rolled {result['total_roll']} vs AC {result['defender_ac']}"

        hp_after = result["defender_hp_after"]
        max_hp   = result["defender_max_hp"]
        if hp_after <= 0:
            status = "dead"
        elif hp_after < max_hp // 3:
            status = f"HP {hp_after}/{max_hp} — critically wounded"
        elif hp_after < max_hp * 2 // 3:
            status = f"HP {hp_after}/{max_hp} — wounded"
        else:
            status = f"HP {hp_after}/{max_hp} — lightly hurt"

        fact = (
            f"GAME STATE:\n"
            f"Attacker: {result['attacker_name']} | Defender: {result['defender_name']} | AC {result['defender_ac']}\n"
            f"Roll: {result['roll']} + {result['attack_bonus']} = {result['total_roll']} | {outcome}\n"
            f"Defender status: {status}\n"
            f"Task: Narrate this exchange in 2 sentences. Do not alter numbers or outcome."
        )
        self._narrate(fact, max_tokens=90)

    def narrate_spell(self, player, enemy, damage: int):
        status = "dead" if enemy.current_hp <= 0 else f"HP {enemy.current_hp}/{enemy.max_hp}"
        fact = (
            f"GAME STATE:\n"
            f"{player.name} cast a spell — auto-hit, bypassed AC, dealt {damage} damage\n"
            f"Target: {enemy.name} | Status after: {status}\n"
            f"Task: Narrate the spell and its impact in 2 sentences."
        )
        self._narrate(fact, max_tokens=80)

    def narrate_flee(self, success: bool, player, enemy):
        outcome = "SUCCESS — escaped" if success else "FAILED — could not escape"
        fact = (
            f"GAME STATE:\n"
            f"{player.name} attempted to flee from {enemy.name} — {outcome}\n"
            f"Task: Narrate the escape attempt in 1-2 sentences."
        )
        self._narrate(fact, max_tokens=70)

    def narrate_enemy_death(self, enemy, player):
        fact = (
            f"GAME STATE:\n"
            f"{player.name} has defeated {enemy.name}\n"
            f"Reward: {enemy.xp_reward} XP awarded\n"
            f"Task: Describe the enemy's defeat in 2 sentences."
        )
        self._narrate(fact, max_tokens=80)

    def narrate_player_death(self, enemy, player):
        fact = (
            f"GAME STATE:\n"
            f"{player.name} the {player.class_name} has been slain by {enemy.name}\n"
            f"HP reached 0. The adventure ends here.\n"
            f"Task: Write a dramatic, conclusive death scene in 2-3 sentences."
        )
        self._narrate(fact, max_tokens=120)

    def narrate_level_up(self, player, old_level: int):
        fact = (
            f"GAME STATE:\n"
            f"{player.name} levelled up: Level {old_level} → Level {player.level}\n"
            f"New HP: {player.current_hp}/{player.max_hp}\n"
            f"Task: Write a short triumphant level-up moment in 1-2 sentences."
        )
        self._narrate(fact, max_tokens=70)

    def narrate_boss_defeated(self, enemy, main_story: str, player):
        fact = (
            f"GAME STATE:\n"
            f"{player.name} has defeated the final boss: {enemy.name}\n"
            f"Story context: {main_story}\n"
            f"Task: Write a victorious, conclusive ending in 3 sentences."
        )
        self._narrate(fact, max_tokens=150)

    def save_log(self, logs_dir: str):
        import time as _time
        os.makedirs(logs_dir, exist_ok=True)
        ts   = _time.strftime("%d.%m.%Y-%Hh%Mm%Ss")
        path = os.path.join(logs_dir, f"game_narrative_{ts}.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write(f"Setting: {self.setting}\n\n")
            f.write("\n\n---\n\n".join(self._log))


# ══════════════════════════════════════════════════════════════════════════════
# GAME THREAD
# ══════════════════════════════════════════════════════════════════════════════

def _roll_loot_ui(player, enemy):
    from combat import _apply_permanent_item
    dropped = []
    for item, chance in enemy.loot_table:
        if random.randint(1, 100) <= chance:
            dropped.append(item)
            if item.uses is not None:
                player.inventory.append(item)
            else:
                _apply_permanent_item(player, item)
    if dropped:
        for item in dropped:
            if item.uses is not None:
                _ui_text(f"  Loot: {item.name} added to inventory  ({item.description})", "status")
            else:
                _ui_text(f"  Loot: {item.name} equipped!  ({item.description})", "status")
    else:
        _ui_text("  No loot dropped.", "status")


def _ui_combat_loop(player, enemy, narrator: UIAwareNarrator) -> str:
    """UI-aware combat. Returns 'victory' | 'fled' | 'dead'."""
    from combat import (_roll_initiative, _attempt_flee,
                        _check_level_up, _apply_level_up, _resolve_attack)
    from dice import parse_damage_dice

    narrator.narrate_combat_start(enemy, player)

    first, second = _roll_initiative(player, enemy)
    who_first = "You" if first == "player" else enemy.short_name
    _ui_text(f"Initiative: {who_first} go{'es' if first == 'enemy' else ''} first!", "status")

    first_round = True

    while player.is_alive and enemy.is_alive:
        _ui_text(
            f"{player.name}: HP {player.current_hp}/{player.max_hp}"
            f"   |   {enemy.short_name}: HP {enemy.current_hp}/{enemy.max_hp}",
            "status")
        OUT_Q.put(("player", player))
        OUT_Q.put(("enemy",  enemy))

        for turn in (first, second):
            if not player.is_alive or not enemy.is_alive:
                break

            if turn == "player":
                choices = [("⚔  Attack", "attack")]

                if player.class_name == "Mage":
                    slots = sum(player.spell_slots.values())
                    if slots > 0:
                        choices.append((f"✦  Cast Spell  ({slots} slot{'s' if slots > 1 else ''})", "spell"))

                consumables = [it for it in player.inventory if it.uses is not None]
                if consumables:
                    choices.append((f"🧪  Use {consumables[0].name}", "item"))

                choices.append(("↩  Flee", "flee"))

                action = _ui_input_request("choices", "What do you do?", choices)

                if action == "attack":
                    extra = (
                        "1d6"
                        if player.class_name == "Rogue" and first_round and first == "player"
                        else None
                    )
                    result = _resolve_attack(
                        player.name, player.attack_bonus, player.damage_dice, player.damage_bonus,
                        enemy.short_name, enemy.ac, enemy,
                        extra_damage_dice=extra,
                    )
                    narrator.narrate_attack(result)

                elif action == "spell":
                    available = {k: v for k, v in player.spell_slots.items() if v > 0}
                    slot = max(available)
                    player.spell_slots[slot] -= 1
                    spell_dmg = max(1, parse_damage_dice(player.damage_dice) + player.INT_mod * 2)
                    enemy.current_hp = max(0, enemy.current_hp - spell_dmg)
                    narrator.narrate_spell(player, enemy, spell_dmg)

                elif action == "item":
                    consumables = [(i, it) for i, it in enumerate(player.inventory)
                                   if it.uses is not None]
                    idx, item = consumables[0]
                    if item.effect_stat == "hp":
                        heal = item.effect_value
                        player.current_hp = min(player.max_hp, player.current_hp + heal)
                        _ui_text(f"  Used {item.name}: restored {heal} HP  →  {player.current_hp}/{player.max_hp}", "status")
                    item.uses -= 1
                    if item.uses <= 0:
                        player.inventory.pop(idx)

                elif action == "flee":
                    success = _attempt_flee(player)
                    narrator.narrate_flee(success, player, enemy)
                    if success:
                        return "fled"

            else:  # enemy turn
                result = _resolve_attack(
                    enemy.short_name, enemy.attack_bonus, enemy.damage_dice, enemy.damage_bonus,
                    player.name, player.ac, player,
                )
                narrator.narrate_attack(result)

        first_round = False

    # ── Outcome ────────────────────────────────────────────────────────────────
    if player.is_alive:
        narrator.narrate_enemy_death(enemy, player)
        player.xp += enemy.xp_reward
        xp_left = player.xp_to_next_level
        _ui_text(
            f"+{enemy.xp_reward} XP  (Total: {player.xp}"
            + (f" | {xp_left} to next level" if xp_left > 0 else " | MAX LEVEL")
            + ")", "status")
        _roll_loot_ui(player, enemy)
        if _check_level_up(player):
            old = _apply_level_up(player)
            narrator.narrate_level_up(player, old)
            _ui_text(f"  LEVEL UP! Now Level {player.level}  |  HP {player.current_hp}/{player.max_hp}", "levelup")
        OUT_Q.put(("player", player))
        return "victory"

    narrator.narrate_player_death(enemy, player)
    return "dead"


def game_thread():
    global GAME_RUNNING
    try:
        _game_main()
    except Exception as e:
        _ui_text(f"\nError: {e}\n(Check your OPENAI_API_KEY and internet connection)", "error")
        _ui_input_request("confirm", "Close")
    finally:
        OUT_Q.put(("quit",))


def _game_main():
    from StoryTeller import OpenAiHandler, PromptHandler, Creation_Handler
    from character import CLASS_CONFIGS
    from world import generate_zone
    from models import Player
    from dice import roll_stat, stat_modifier

    # ── API wrappers that feed USAGE ─────────────────────────────────────────
    class TrackedOpenAiHandler(OpenAiHandler):
        def generate_AI_response(self, chat_history, max_tokens=1000, temperature=1.01,
                                  top_p=1, frequency_penalty=0, presence_penalty=0):
            response = self.OpenAiClient.chat.completions.create(
                model="gpt-4o-mini",
                messages=chat_history,
                temperature=temperature,
                max_tokens=max_tokens,
                top_p=top_p,
                frequency_penalty=frequency_penalty,
                presence_penalty=presence_penalty,
            )
            if response.usage:
                USAGE.add_text(response.usage.prompt_tokens,
                               response.usage.completion_tokens)
            return response.choices[0].message.content

    class TrackedCreationHandler(Creation_Handler):
        def generate_photo(self, motive, setting, mood, art_style):
            path = super().generate_photo(motive, setting, mood, art_style)
            USAGE.add_image()
            return path

    # ── Connect ────────────────────────────────────────────────────────────────
    OUT_Q.put(("input_request", {"mode": "loading", "prompt": "Connecting to OpenAI...", "choices": []}))
    openai_handler   = TrackedOpenAiHandler()
    prompt_handler   = PromptHandler()
    creation_handler = TrackedCreationHandler(prompt_handler, openai_handler)

    # ── Setting selection ──────────────────────────────────────────────────────
    OUT_Q.put(("input_request", {"mode": "loading", "prompt": "Conjuring possible worlds...", "choices": []}))
    settings = []
    for _ in range(3):
        prompt_handler.reset_chat_history(prompt_handler.preprompt_invent_setting)
        s = openai_handler.generate_AI_response(
            prompt_handler.chat_history, max_tokens=10, temperature=1.6)
        settings.append(s.strip())
    predefined = [
        "The Magical Castle", "Underwater World", "Medieval Fantasy",
        "Historic Medieval", "Modern City Life", "Pirates",
        "Prehistoric Tribe", "Old Rome", "Sci-Fi on Mars", "1980s Italian Mafia"
    ]
    settings.append(random.choice(predefined))
    random.shuffle(settings)

    chosen_setting = _ui_input_request(
        "choices",
        "Choose your world — where will your adventure unfold?",
        [(s, s) for s in settings],
    )
    _ui_set_setting(chosen_setting)
    _ui_separator()

    # ── Main story ─────────────────────────────────────────────────────────────
    OUT_Q.put(("input_request", {"mode": "loading", "prompt": "Weaving the story...", "choices": []}))
    main_story = creation_handler.generate_main_story(chosen_setting)
    _ui_text(main_story, "story")
    _ui_separator()

    # ── Character creation ─────────────────────────────────────────────────────
    char_name = _ui_input_request("text_input", "Enter your character's name:")
    if not char_name.strip():
        char_name = "Adventurer"

    class_choices = [
        (cn, cn, cfg['description'])
        for cn, cfg in CLASS_CONFIGS.items()
    ]
    class_name = _ui_input_request("choices", "Choose your class:", class_choices)

    OUT_Q.put(("input_request", {"mode": "loading", "prompt": "Rolling stats...", "choices": []}))
    time.sleep(0.4)
    stat_names = ("STR", "DEX", "CON", "INT", "WIS", "CHA")
    stats = {s: roll_stat() for s in stat_names}

    cfg        = CLASS_CONFIGS[class_name]
    con_mod    = stat_modifier(stats["CON"])
    max_hp     = max(cfg["hit_die"] // 2, cfg["hit_die"] + con_mod)
    ac         = 10 + stat_modifier(stats["DEX"])
    prim_mod   = stat_modifier(stats[cfg["primary_stat"]])

    player = Player(
        name=char_name, class_name=class_name,
        STR=stats["STR"], DEX=stats["DEX"], CON=stats["CON"],
        INT=stats["INT"], WIS=stats["WIS"], CHA=stats["CHA"],
        max_hp=max_hp, current_hp=max_hp, ac=ac,
        attack_bonus=prim_mod,
        damage_dice=cfg["damage_dice"],
        damage_bonus=prim_mod,
        spell_slots=dict(cfg["spell_slots"]),
    )

    stat_lines = "\n".join(
        f"  {sn}: {sv:2d}  ({'+' if (m := (sv-10)//2) >= 0 else ''}{m})"
        for sn, sv in stats.items()
    )
    _ui_text(
        f"Stats rolled for {char_name} the {class_name}:\n"
        f"{stat_lines}\n"
        f"  HP: {player.current_hp}/{player.max_hp}  |  AC: {ac}  |  Atk: +{prim_mod}",
        "story")
    _ui_set_player(player)
    _ui_input_request("confirm", "Begin the Adventure →")
    _ui_separator()

    # ── Narrator ───────────────────────────────────────────────────────────────
    narrator = UIAwareNarrator(openai_handler, chosen_setting, prompt_handler)

    # ── World generation ───────────────────────────────────────────────────────
    _ui_text("Preparing the world…", "status")
    all_zones = []
    for z in range(1, 4):
        OUT_Q.put(("input_request", {"mode": "loading", "prompt": f"Populating zone {z} of 3…", "choices": []}))
        zone_rooms = generate_zone(z, player, chosen_setting, creation_handler)
        all_zones.append(zone_rooms)

    _ui_text("The world is ready. Your adventure begins.", "story")
    _ui_input_request("confirm", "Enter the World →")
    _ui_separator()

    # ── Game loop ──────────────────────────────────────────────────────────────
    for zone_number, zone_rooms in enumerate(all_zones, start=1):
        label = "⚔  FINAL ZONE" if zone_number == 3 else f"Zone {zone_number}"
        _ui_text(f"{'─' * 36}\n  {label}\n{'─' * 36}", "heading")
        _ui_separator()

        for room in zone_rooms:
            OUT_Q.put(("input_request", {"mode": "loading", "prompt": "Entering the room…", "choices": []}))
            narrator.describe_room(room, player, zone_number)

            if room.enemy:
                # Generate portrait for every enemy when images are enabled
                if IMAGES_ENABLED:
                    mood  = "menacing and epic" if room.enemy.is_boss else "threatening"
                    label = "Generating boss portrait…" if room.enemy.is_boss else "Generating portrait…"
                    OUT_Q.put(("input_request", {"mode": "loading", "prompt": label, "choices": []}))
                    try:
                        img_path = creation_handler.generate_photo(
                            room.enemy.name, chosen_setting, mood, "photo-realistic"
                        )
                        if img_path:
                            _ui_show_image(img_path)
                    except Exception as img_err:
                        _ui_text(f"  (Portrait generation failed: {img_err})", "status")

                _ui_set_enemy(room.enemy)
                _ui_input_request("confirm", f"Engage {room.enemy.short_name}!")

                outcome = _ui_combat_loop(player, room.enemy, narrator)
                OUT_Q.put(("enemy", None))
                _ui_set_player(player)
                OUT_Q.put(("clear_image",))

                if outcome == "dead":
                    _ui_text(f"{'═' * 36}\n  GAME OVER\n{'═' * 36}", "heading")
                    _ui_input_request("confirm", "Close")
                    return

                if outcome == "fled":
                    _ui_text("You escaped — moving on.", "status")

                if outcome == "victory" and room.enemy.is_boss and zone_number == 3:
                    OUT_Q.put(("input_request", {"mode": "loading", "prompt": "Writing your victory…", "choices": []}))
                    narrator.narrate_boss_defeated(room.enemy, main_story, player)
                    _ui_text(f"{'═' * 36}\n  YOU WIN!\n{'═' * 36}", "heading")
                    _ui_input_request("confirm", "Close")
                    return

            _ui_input_request("confirm", "Move on →")
            _ui_separator()

    _ui_text(f"{'═' * 36}\n  YOU WIN!\n{'═' * 36}", "heading")
    _ui_input_request("confirm", "Close")


# ══════════════════════════════════════════════════════════════════════════════
# MAIN PYGAME LOOP
# ══════════════════════════════════════════════════════════════════════════════

def main():
    global GAME_RUNNING, IMAGES_ENABLED

    pygame.init()
    screen = pygame.display.set_mode((W, H))
    pygame.display.set_caption(TITLE)
    clock = pygame.time.Clock()

    # Fonts
    fonts = {
        "title":   pygame.font.SysFont("Georgia",  24, bold=True),
        "heading": pygame.font.SysFont("Georgia",  19, bold=True),
        "body":    pygame.font.SysFont("Georgia",  17),
        "small":   pygame.font.SysFont("Consolas", 14),
        "tiny":    pygame.font.SysFont("Consolas", 12),
    }

    text_log   = TextLog(R_TEXT, line_height=23)
    stats_pan  = StatsPanel(R_SIDE)
    action_bar = ActionBar(R_ACT)
    spinner    = Spinner()
    spinner.active = True

    # Images toggle button — lives in the top banner
    _img_btn_w, _img_btn_h = 130, 30
    _img_btn_x = int(W * 0.585) - _img_btn_w - 24   # just left of the usage separator
    _img_btn_y = (BNR_H - _img_btn_h) // 2
    img_toggle_btn = Button(
        (_img_btn_x, _img_btn_y, _img_btn_w, _img_btn_h),
        "Images: ON",
        color=BTN,
    )

    # Decorative star field
    stars = [(random.randint(0, W), random.randint(0, H),
              random.uniform(0.3, 1.0)) for _ in range(120)]

    waiting = False

    # Launch game thread
    gt = threading.Thread(target=game_thread, daemon=True)
    gt.start()

    running = True
    while running:
        dt = clock.tick(FPS)

        # ── Process messages from game thread ──────────────────────────────────
        while not OUT_Q.empty():
            try:
                msg = OUT_Q.get_nowait()
            except queue.Empty:
                break

            tag = msg[0]

            if tag == "text":
                _, text, style = msg
                col = {
                    "narrative": NARR_C,
                    "story":     STORY_C,
                    "status":    STATUS_C,
                    "heading":   GOLD,
                    "levelup":   CRIT_C,
                    "error":     RED_C,
                }.get(style, TEXT)
                text_log.add_text(text, fonts["body"], color=col)
                waiting = False

            elif tag == "separator":
                text_log.add_separator()

            elif tag == "player":
                stats_pan.player = msg[1]

            elif tag == "enemy":
                stats_pan.enemy = msg[1]

            elif tag == "setting":
                stats_pan.setting = msg[1]

            elif tag == "image":
                try:
                    img = pygame.image.load(msg[1]).convert()
                    stats_pan.set_image(img)
                except Exception:
                    pass

            elif tag == "clear_image":
                stats_pan.set_image(None)

            elif tag == "input_request":
                req  = msg[1]
                mode = req["mode"]
                if mode == "loading":
                    action_bar.set_loading(req.get("prompt", "Loading…"))
                    spinner.active = True
                    waiting = False
                elif mode == "choices":
                    action_bar.set_choices(req["prompt"], req["choices"])
                    spinner.active = False
                    waiting = True
                elif mode == "text_input":
                    action_bar.set_text_input(req["prompt"])
                    spinner.active = False
                    waiting = True
                elif mode == "confirm":
                    action_bar.set_confirm(req.get("prompt") or "Continue →")
                    spinner.active = False
                    waiting = True

            elif tag == "quit":
                running = False

        # ── Events ────────────────────────────────────────────────────────────
        mouse_pos  = pygame.mouse.get_pos()
        mouse_down = pygame.mouse.get_pressed()[0]

        for event in pygame.event.get():
            if event.type == QUIT:
                GAME_RUNNING = False
                running = False

            elif event.type == MOUSEWHEEL:
                text_log.scroll_by(-event.y * 28)

            elif img_toggle_btn.clicked(event):
                IMAGES_ENABLED = not IMAGES_ENABLED
                img_toggle_btn.label = "Images: ON" if IMAGES_ENABLED else "Images: OFF"
                img_toggle_btn._col  = BTN if IMAGES_ENABLED else BTN_PRE

            if waiting:
                result = action_bar.handle_event(event, fonts)
                if result is not None:
                    IN_Q.put(result)
                    waiting = False
                    spinner.active = True
                    action_bar.set_loading()

        action_bar.update(mouse_pos, mouse_down, dt)
        spinner.update(dt)

        # ── Render ─────────────────────────────────────────────────────────────
        screen.fill(BG)

        # Star field background
        for sx, sy, brightness in stars:
            c = int(brightness * 80)
            screen.set_at((sx, sy), (c, c, c + 30))

        # ── Top banner ────────────────────────────────────────────────────────
        pygame.draw.rect(screen, PANEL_DARK, pygame.Rect(0, 0, W, BNR_H))
        pygame.draw.line(screen, BORDER, (0, BNR_H), (W, BNR_H), 1)

        # Title — centred in left 55 % of the banner
        title_s = fonts["title"].render("⚔   P R O J E C T   S T O R Y   ⚔", True, GOLD)
        screen.blit(title_s, title_s.get_rect(center=(int(W * 0.3), BNR_H // 2)))

        # Usage stats — right 42 % of the banner, two lines
        fn_tiny = fonts["tiny"]
        ux = int(W * 0.585)
        # Vertical separator
        pygame.draw.line(screen, BORDER, (ux - 10, 6), (ux - 10, BNR_H - 6), 1)

        tok_line  = (f"Text   {USAGE.tokens_in:,} in  ·  {USAGE.tokens_out:,} out"
                     f"   {_fmt_eur(USAGE.text_eur)}")
        img_line  = (f"Images  {USAGE.images}"
                     f"   {_fmt_eur(USAGE.image_eur)}"
                     f"     Total  {_fmt_eur(USAGE.total_eur)}")

        lbl_txt   = fonts["small"].render("TOKEN USAGE", True, TEXT_DIM)
        tok_s     = fn_tiny.render(tok_line,  True, TEXT)
        img_s     = fn_tiny.render(img_line,  True, TEXT)

        screen.blit(lbl_txt, (ux, 5))
        screen.blit(tok_s,   (ux, 5  + lbl_txt.get_height() + 3))
        screen.blit(img_s,   (ux, 5  + lbl_txt.get_height() + 3 + tok_s.get_height() + 3))

        img_toggle_btn.update(mouse_pos, mouse_down)
        img_toggle_btn.draw(screen, fonts["small"])

        text_log.draw(screen)
        action_bar.draw(screen, fonts, spinner)
        stats_pan.draw(screen, fonts)

        # Tooltip drawn last so it floats above all panels
        tip_text, tip_anchor = action_bar.get_hovered_tooltip()
        if tip_text:
            draw_tooltip(screen, tip_text, tip_anchor, fonts["small"])

        pygame.display.flip()

    GAME_RUNNING = False
    pygame.quit()
    sys.exit(0)


if __name__ == "__main__":
    main()
