# -*- coding: utf-8 -*-
"""KanaQuiz — Tkinter application."""

import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import tkinter as tk
from tkinter import ttk, messagebox, font as tkfont

from . import APP_NAME, __version__
from .i18n import Translator, detect_language
from .kana import (
    ALL_CANONICAL, BASE_GROUPS, COLOR_ACCENT, COLOR_ACCENT_BG,
    COLOR_ACCENT_BORDER, COLOR_ACCENT_SOFT, COLOR_ACCENT_TEXT, COLOR_AMBER,
    COLOR_BG, COLOR_BORDER, COLOR_CELL_OFF, COLOR_CELL_OFF_FG, COLOR_CHIP,
    COLOR_CYAN, COLOR_DIM, COLOR_MUTED, COLOR_SURFACE, COLOR_SURFACE_2,
    COLOR_SURFACE_HOVER, COLOR_TABLE_FG, COLOR_TEXT, COLOR_TEXT_STRONG,
    CONFUSABLE_PAIRS, CORRECT_BG, CORRECT_BORDER, CORRECT_GREEN,
    CORRECT_TEXT, DISPLAY_GRID, EXAM_SECONDS, FEEDBACK_DELAY_MS,
    FONT_FALLBACKS, GROUPS, HIRA2KATA, HIRA2ROM, KANA_FONT_FALLBACKS,
    LEVEL_MAX, QUESTION_FONT_SIZE, SESSION_ACCURACY, SESSION_WINDOW,
    UI_FONT_FALLBACKS, WRONG_BG, WRONG_BORDER, WRONG_RED, WRONG_TEXT,
    level_color,
)

SAVE_NAME = "kanaquiz_save.json"
LOG_NAME = "kanaquiz_error.log"

SCRIPT_GLYPHS = {"hiragana": "あ", "katakana": "ア", "misto": "あア"}

# Palette for the dark UI (concept "Slate Focus" with serif kana)
BG = COLOR_BG
CARD = COLOR_SURFACE
BORDER = COLOR_BORDER
TEXT = COLOR_TEXT
TEXT_STRONG = COLOR_TEXT_STRONG
MUTED = COLOR_MUTED
ACCENT = COLOR_ACCENT
ACCENT_SOFT = COLOR_ACCENT_SOFT


def _xft_dpi_from_xlib():
    """Read Xft.dpi from the X RESOURCE_MANAGER property (no xrdb needed)."""
    try:
        import ctypes
        lib = ctypes.CDLL("libX11.so.6")
        lib.XOpenDisplay.restype = ctypes.c_void_p
        lib.XOpenDisplay.argtypes = [ctypes.c_char_p]
        dpy = lib.XOpenDisplay(None)
        if not dpy:
            return None
        try:
            lib.XDefaultRootWindow.restype = ctypes.c_ulong
            lib.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
            root = lib.XDefaultRootWindow(dpy)
            lib.XInternAtom.restype = ctypes.c_ulong
            lib.XInternAtom.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
            atom = lib.XInternAtom(dpy, b"RESOURCE_MANAGER", 0)
            actual_type = ctypes.c_ulong()
            actual_format = ctypes.c_int()
            nitems = ctypes.c_ulong()
            bytes_after = ctypes.c_ulong()
            prop = ctypes.c_void_p()
            lib.XGetWindowProperty.restype = ctypes.c_int
            lib.XGetWindowProperty.argtypes = [
                ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_long,
                ctypes.c_long, ctypes.c_int, ctypes.c_ulong,
                ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_int),
                ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_ulong),
                ctypes.POINTER(ctypes.c_void_p),
            ]
            status = lib.XGetWindowProperty(
                dpy, root, atom, 0, 2048, 0, 0,
                ctypes.byref(actual_type), ctypes.byref(actual_format),
                ctypes.byref(nitems), ctypes.byref(bytes_after),
                ctypes.byref(prop))
            text = ""
            if status == 0 and prop.value:
                text = ctypes.string_at(prop.value, nitems.value).decode(
                    "latin-1", "ignore")
                lib.XFree(prop)
            match = re.search(r"Xft\.dpi\s*:\s*([0-9.]+)", text)
            if match:
                return float(match.group(1))
        finally:
            lib.XCloseDisplay.argtypes = [ctypes.c_void_p]
            lib.XCloseDisplay(dpy)
    except Exception:
        pass
    return None


def _xft_dpi():
    """Return the Xft DPI used to render point-sized fonts, or None."""
    if sys.platform != "linux" or not os.environ.get("DISPLAY"):
        return None
    try:
        if shutil.which("xrdb"):
            out = subprocess.run(
                ["xrdb", "-query"], capture_output=True, text=True, timeout=1.5,
            ).stdout
            match = re.search(r"Xft\.dpi\s*:\s*([0-9.]+)", out)
            if match:
                return float(match.group(1))
    except Exception:
        pass
    return _xft_dpi_from_xlib()


def user_data_dir():
    """Writable per-user directory (works for AppImage/Flatpak/read-only installs)."""
    base = os.environ.get("XDG_DATA_HOME") or os.path.join(
        os.path.expanduser("~"), ".local", "share"
    )
    path = os.path.join(base, "kanaquiz")
    try:
        os.makedirs(path, exist_ok=True)
        return path
    except OSError:
        return os.path.dirname(os.path.abspath(__file__))


SAVE_FILE = os.path.join(user_data_dir(), SAVE_NAME)
LOG_FILE = os.path.join(user_data_dir(), LOG_NAME)


def resource_path(*parts):
    """Locate a bundled resource (PyInstaller _MEIPASS or source checkout)."""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        candidate = os.path.join(base, *parts)
        if os.path.exists(candidate):
            return candidate
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(here, *parts)


# ---------------------------------------------------------------------------
# Small drawing helpers (pure Tkinter Canvas, no external dependencies)
# ---------------------------------------------------------------------------

def _rounded_points(x1, y1, x2, y2, radius, steps=7):
    """Points of a rounded rectangle polygon."""
    x1, y1, x2, y2 = float(x1), float(y1), float(x2), float(y2)
    r = max(0.0, min(float(radius), (x2 - x1) / 2.0, (y2 - y1) / 2.0))
    if r <= 0:
        return [x1, y1, x2, y1, x2, y2, x1, y2]
    pts = []
    corners = (
        (x2 - r, y1 + r, -90.0, 0.0),
        (x2 - r, y2 - r, 0.0, 90.0),
        (x1 + r, y2 - r, 90.0, 180.0),
        (x1 + r, y1 + r, 180.0, 270.0),
    )
    for cx, cy, a0, a1 in corners:
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            pts.extend((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def _round_rect(canvas, x1, y1, x2, y2, radius, fill="", outline="", width=1):
    return canvas.create_polygon(
        _rounded_points(x1, y1, x2, y2, radius),
        fill=fill, outline=outline, width=width,
    )


def _draw_icon(canvas, name, x, y, size, color, width=None):
    """Draw a small line icon inside the square (x, y, size)."""
    k = float(size) / 24.0
    if width is None:
        width = max(1.3, size / 9.5)

    def X(v):
        return x + v * k

    def Y(v):
        return y + v * k

    def line(coords, w=None):
        pts = []
        for i in range(0, len(coords), 2):
            pts.extend((X(coords[i]), Y(coords[i + 1])))
        canvas.create_line(pts, fill=color, width=width if w is None else w,
                           capstyle=tk.ROUND, joinstyle=tk.ROUND)

    def oval(x1, y1, x2, y2):
        canvas.create_oval(X(x1), Y(y1), X(x2), Y(y2), outline=color, width=width)

    if name == "globe":
        oval(3, 3, 21, 21)
        line([3, 12, 21, 12])
        oval(8, 3, 16, 21)
    elif name == "clock":
        oval(3, 3.5, 21, 21.5)
        line([12, 8, 12, 12.7, 15.5, 14.7])
        line([9, 2.2, 15, 2.2])
        line([12, 2.2, 12, 3.8])
    elif name == "swap":
        line([6, 8, 18, 8])
        line([15, 5, 18, 8, 15, 11])
        line([18, 16, 6, 16])
        line([9, 13, 6, 16, 9, 19])
    elif name == "table":
        _round_rect(canvas, X(4), Y(4), X(20), Y(20), 2.6 * k,
                    fill="", outline=color, width=width)
        line([4, 10, 20, 10])
        line([10, 10, 10, 20])
    elif name == "save":
        line([5, 4, 16, 4, 19, 7, 19, 20, 5, 20, 5, 4])
        line([8, 4, 8, 9, 15, 9, 15, 4])
        line([8, 14, 16, 14, 16, 20, 8, 20, 8, 14])
    elif name == "check":
        line([5, 12.5, 10, 17.5, 19, 7], w=max(1.6, width * 1.35))
    elif name == "cross":
        w = max(1.6, width * 1.35)
        line([6.5, 6.5, 17.5, 17.5], w=w)
        line([17.5, 6.5, 6.5, 17.5], w=w)
    elif name == "flame":
        flame = [12, 2.5, 14.2, 6.5, 17.4, 7.8, 19, 11.2, 17.8, 15.5,
                 14.8, 18.8, 9.6, 19.2, 6.2, 16.6, 4.8, 12.6, 6.4, 9.2,
                 8.5, 7.2, 8.8, 9.8, 10.6, 8.4]
        pts = []
        for i in range(0, len(flame), 2):
            pts.extend((X(flame[i]), Y(flame[i + 1])))
        canvas.create_polygon(pts, fill="", outline=color, width=width,
                              smooth=True, splinesteps=12)


# ---------------------------------------------------------------------------
# Custom widgets
# ---------------------------------------------------------------------------

class PillButton(tk.Canvas):
    """Compact rounded button used in the top bar and the status row."""

    STYLES = {
        "default": dict(bg=COLOR_SURFACE_2, hover_bg="#16233C",
                        border="#1F2E47", hover_border="#2E4266",
                        fg="#CBD5E1", hover_fg="#F1F5F9",
                        icon=COLOR_ACCENT_SOFT, hover_icon=COLOR_ACCENT_SOFT),
        "strong": dict(bg=COLOR_ACCENT_BG, hover_bg="#18264A",
                       border=COLOR_ACCENT_BORDER, hover_border="#4F63A8",
                       fg=COLOR_ACCENT_TEXT, hover_fg="#FFFFFF",
                       icon="#A5B4FC", hover_icon="#C7D2FE"),
        "accent": dict(bg="#16223F", hover_bg="#1D2C52",
                       border="#3B4C86", hover_border=COLOR_ACCENT,
                       fg=COLOR_ACCENT_TEXT, hover_fg="#FFFFFF",
                       icon="#A5B4FC", hover_icon="#FFFFFF"),
        "selected": dict(bg="#1B2A4E", hover_bg="#223461",
                         border=COLOR_ACCENT, hover_border="#818CF8",
                         fg="#FFFFFF", hover_fg="#FFFFFF",
                         icon="#FFFFFF", hover_icon="#FFFFFF"),
        "success": dict(bg="#123B2A", hover_bg="#16503A",
                        border="#34D399", hover_border="#6EE7B7",
                        fg="#D1FAE5", hover_fg="#ECFDF5",
                        icon="#6EE7B7", hover_icon="#A7F3D0"),
    }

    def __init__(self, parent, app, text="", command=None, *, icon=None,
                 glyph=None, style="default", height=40, radius=10,
                 padx=14, gap=6, font=None):
        self.app = app
        self.dp = app.dp
        self._command = command
        self._text = text
        self._icon = icon
        self._glyph = glyph
        self._glyph_font = app.font_kana(11, bold=True)
        self._font = font or app.font_ui(10)
        self._base_style = style
        self._style = style
        self._selected = False
        self._hover = False
        self._height = app.px(height)
        self._radius = app.px(radius)
        self._padx = app.px(padx)
        self._gap = app.px(gap)
        self._icon_size = app.px(16)
        self._font_measure = tkfont.Font(root=app.root, family=self._font[0],
                                         size=self._font[1], weight=self._font[2])
        self._glyph_measure = tkfont.Font(root=app.root,
                                          family=self._glyph_font[0],
                                          size=self._glyph_font[1],
                                          weight=self._glyph_font[2])
        super().__init__(parent, width=self._calc_width(), height=self._height,
                         bg=COLOR_BG, highlightthickness=0, bd=0, cursor="hand2")
        self.bind("<Configure>", lambda e: self._redraw())
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)
        self._redraw()

    def _calc_width(self):
        width = self._font_measure.measure(self._text)
        if self._icon:
            width += self._icon_size + self._gap
        if self._glyph:
            width += self._glyph_measure.measure(self._glyph) + self._gap
        return max(self._height, int(math.ceil(width + 2 * self._padx)))

    def _redraw(self):
        w, h = self.winfo_width(), self.winfo_height()
        if w <= 1 or h <= 1:
            w, h = int(self["width"]), int(self["height"])
        colors = self.STYLES.get(self._style, self.STYLES["default"])
        if self._hover:
            bg = colors["hover_bg"]
            border = colors["hover_border"]
            fg = colors["hover_fg"]
            icon = colors["hover_icon"]
        else:
            bg = colors["bg"]
            border = colors["border"]
            fg = colors["fg"]
            icon = colors["icon"]
        self.delete("all")
        _round_rect(self, 0.5, 0.5, w - 0.5, h - 0.5, self._radius,
                    fill=bg, outline=border, width=1)
        text_w = self._font_measure.measure(self._text)
        icon_w = (self._icon_size + self._gap) if self._icon else 0
        glyph_w = (self._glyph_measure.measure(self._glyph) + self._gap) if self._glyph else 0
        x = (w - (icon_w + glyph_w + text_w)) / 2.0
        cy = h / 2.0
        if self._icon:
            _draw_icon(self, self._icon, x, cy - self._icon_size / 2.0,
                       self._icon_size, icon)
            x += icon_w
        if self._glyph:
            self.create_text(x, cy, text=self._glyph, anchor="w",
                             font=self._glyph_font, fill=icon)
            x += glyph_w
        self.create_text(x, cy, text=self._text, anchor="w",
                         font=self._font, fill=fg)

    def _on_enter(self, _event):
        self._hover = True
        self._redraw()

    def _on_leave(self, _event):
        self._hover = False
        self._redraw()

    def _on_click(self, _event):
        if self._command:
            self._command()

    def set_text(self, text, icon=None, glyph=None):
        self._text = text
        if icon is not None:
            self._icon = icon
        if glyph is not None:
            self._glyph = glyph
        self.configure(width=self._calc_width())
        self._redraw()

    def set_selected(self, selected, style="selected"):
        self._selected = bool(selected)
        self._style = style if self._selected else self._base_style
        self._redraw()


class AnswerButton(tk.Canvas):
    """Rounded answer card with key number badge and hover/feedback states."""

    def __init__(self, parent, app, index, command):
        self.app = app
        self.dp = app.dp
        self.index = index
        self._command = command
        self._text = ""
        self._kana = False
        self._enabled = True
        self._hover = False
        self._feedback = None
        super().__init__(parent, width=app.px(230), height=app.px(84),
                         bg=COLOR_BG, highlightthickness=0, bd=0,
                         cursor="hand2")
        self.bind("<Configure>", lambda e: self._redraw())
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)

    # Compatibility with the old tk.Button-based guard
    # (``btn.cget("state") == "disabled"``).
    def cget(self, key):
        if key == "state":
            return "normal" if self._enabled else "disabled"
        return super().cget(key)

    def _on_enter(self, _event):
        if self._enabled and self._feedback is None:
            self._hover = True
            self._redraw()

    def _on_leave(self, _event):
        if self._hover:
            self._hover = False
            self._redraw()

    def _on_click(self, _event):
        if self._enabled and self._command:
            self._command(self.index)

    def set_text(self, text, kana=False):
        self._text = text
        self._kana = bool(kana)
        self._redraw()

    def set_enabled(self, enabled):
        self._enabled = bool(enabled)
        if not self._enabled:
            self._hover = False
        self.configure(cursor="hand2" if self._enabled else "")
        self._redraw()

    def set_feedback(self, kind):
        self._feedback = kind
        self._hover = False
        self._redraw()

    def reset(self):
        self._enabled = True
        self._hover = False
        self._feedback = None
        self.configure(cursor="hand2")
        self._redraw()

    def _redraw(self):
        w, h = self.winfo_width(), self.winfo_height()
        if w <= 1 or h <= 1:
            w, h = int(self["width"]), int(self["height"])
        dp = self.dp
        if self._feedback == "correct":
            bg, border, fg = CORRECT_BG, CORRECT_BORDER, CORRECT_TEXT
            badge_bg, badge_border, badge_fg = CORRECT_BORDER, CORRECT_BORDER, "#052E16"
        elif self._feedback == "wrong":
            bg, border, fg = WRONG_BG, WRONG_BORDER, WRONG_TEXT
            badge_bg, badge_border, badge_fg = WRONG_BORDER, WRONG_BORDER, "#450A0A"
        elif not self._enabled:
            bg, border, fg = "#0E1728", "#18253A", "#5B6B85"
            badge_bg, badge_border, badge_fg = "#0B1424", "#1B2940", "#4A5A73"
        elif self._hover:
            bg, border, fg = COLOR_SURFACE_HOVER, ACCENT, "#FFFFFF"
            badge_bg, badge_border, badge_fg = ACCENT, ACCENT, "#FFFFFF"
        else:
            bg, border, fg = CARD, "#1E2D46", TEXT
            badge_bg, badge_border, badge_fg = "#0B1424", "#22314B", "#7C8AA3"
        self.delete("all")
        _round_rect(self, 0.5, 0.5, w - 0.5, h - 0.5, 15 * dp,
                    fill=bg, outline=border, width=1)
        badge = 24 * dp
        bx = 13 * dp
        by = (h - badge) / 2.0
        _round_rect(self, bx, by, bx + badge, by + badge, 7 * dp,
                    fill=badge_bg, outline=badge_border, width=1)
        self.create_text(bx + badge / 2.0, by + badge / 2.0 - 0.5 * dp,
                         text=str(self.index + 1),
                         font=self.app.font_ui(9, bold=True), fill=badge_fg)
        font = (self.app.font_kana(18, bold=True) if self._kana
                else self.app.font_ui(17, bold=True))
        self.create_text(w / 2.0, h / 2.0 - 0.5 * dp, text=self._text,
                         font=font, fill=fg)


class KanaCard(tk.Canvas):
    """Big rounded card with a soft layered glow and the question kana."""

    GLOW_STEPS = 14

    def __init__(self, parent, app):
        self.app = app
        self.dp = app.dp
        super().__init__(parent, width=app.px(760), height=app.px(244),
                         bg=COLOR_BG, highlightthickness=0, bd=0)
        self._kana = ""
        self._corner = ""
        self._prompt = ""
        self._small = False
        self.bind("<Configure>", lambda e: self._redraw())

    def set_content(self, kana=None, prompt=None, corner=None, small=False):
        if kana is not None:
            self._kana = kana
        if prompt is not None:
            self._prompt = prompt
        if corner is not None:
            self._corner = corner
        self._small = small
        self._redraw()

    def _redraw(self):
        w, h = self.winfo_width(), self.winfo_height()
        if w <= 1 or h <= 1:
            w, h = int(self["width"]), int(self["height"])
        dp = self.dp
        self.delete("all")
        _round_rect(self, 0.5, 0.5, w - 0.5, h - 0.5, 22 * dp,
                    fill=CARD, outline=BORDER, width=1)
        cx, cy = w / 2.0, h / 2.0 - 2 * dp
        c0, c1 = (0x10, 0x1B, 0x2E), (0x1E, 0x31, 0x56)
        for idx in range(self.GLOW_STEPS):
            t = idx / (self.GLOW_STEPS - 1)          # outer -> inner
            shrink = 1.0 - 0.82 * t
            color = "#%02X%02X%02X" % tuple(
                int(round(c0[i] + (c1[i] - c0[i]) * t)) for i in range(3))
            rx, ry = w * 0.34 * shrink, h * 0.455 * shrink
            self.create_oval(cx - rx, cy - ry, cx + rx, cy + ry,
                             fill=color, outline="")
        if self._corner:
            self.create_text(20 * dp, 16 * dp, text=self._corner, anchor="nw",
                             font=self.app.font_ui(7.2, bold=True),
                             fill=COLOR_DIM)
        if self._kana:
            if self._small:
                self.create_text(cx, cy, text=self._kana,
                                 font=self.app.font_ui(17, bold=True),
                                 fill=MUTED)
            else:
                self.create_text(cx, cy - 4 * dp, text=self._kana,
                                 font=self.app.font_kana(QUESTION_FONT_SIZE),
                                 fill=TEXT_STRONG)
        if self._prompt:
            self.create_text(cx, h - 26 * dp, text=self._prompt,
                             font=self.app.font_ui(9.5), fill=MUTED)


class MasteryBars(tk.Canvas):
    """Five small bars showing the mastery level (0..5) of the current kana."""

    def __init__(self, parent, app):
        self.app = app
        self.dp = app.dp
        self._level = 0
        self._bar_w = app.px(18)
        self._gap = app.px(4)
        super().__init__(parent, width=5 * self._bar_w + 4 * self._gap,
                         height=app.px(6), bg=COLOR_BG, highlightthickness=0,
                         bd=0)
        self._redraw()

    def set_level(self, level):
        self._level = max(0, min(LEVEL_MAX, int(level)))
        self._redraw()

    def _redraw(self):
        self.delete("all")
        dp = self.dp
        for i in range(5):
            x1 = i * (self._bar_w + self._gap)
            fill = ACCENT if i < self._level else "#1E293B"
            _round_rect(self, x1, dp, x1 + self._bar_w, dp + 4 * dp,
                        2 * dp, fill=fill, outline="")


class LogoMark(tk.Canvas):
    def __init__(self, parent, app):
        self.app = app
        self.dp = app.dp
        self._size = app.px(34)
        super().__init__(parent, width=self._size, height=self._size,
                         bg=COLOR_BG, highlightthickness=0, bd=0)
        self._redraw()

    def _redraw(self):
        self.delete("all")
        s, dp = self._size, self.dp
        _round_rect(self, 0.5, 0.5, s - 0.5, s - 0.5, 10 * dp,
                    fill="#5B5EF0", outline="#818CF8", width=1)
        self.create_text(s / 2.0, s / 2.0 - dp, text="あ",
                         font=self.app.font_kana(14.5, bold=True),
                         fill="#FFFFFF")


class IconView(tk.Canvas):
    def __init__(self, parent, app, name, color, size=14):
        px = app.px(size)
        super().__init__(parent, width=px, height=px, bg=COLOR_BG,
                         highlightthickness=0, bd=0)
        _draw_icon(self, name, 0, 0, px, color)


# ---------------------------------------------------------------------------
# Application
# ---------------------------------------------------------------------------

class KanaQuizApp:
    def __init__(self, root):
        self.root = root
        self.root.configure(bg=COLOR_BG)

        self._setup_theme()
        self.root.minsize(self.px(880), self.px(690))
        self.load_state()
        self.tr = Translator(self.lang)

        self.buttons = []
        self.after_id = None       # pending "next question" callback
        self.timer_id = None       # exam countdown
        self.timer_left = 0

        self.session_total = 0
        self.session_correct = 0
        self.streak = 0
        self.suggested = False
        self.current_options = None

        self.setup_ui()
        self._apply_language()
        self._bind_keys()

        self.root.protocol("WM_DELETE_WINDOW", self.save_and_quit)
        self._install_error_reporter()
        self.next_question()

    # --------------------------- Diagnostics -------------------------------

    def _install_error_reporter(self):
        """Show Tk callback exceptions in the status bar and write them to a log,
        so the app never appears silently frozen."""

        def report(exc_type, exc_value, exc_tb):
            import traceback
            tb = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
            try:
                with open(LOG_FILE, "a", encoding="utf-8") as f:
                    f.write(tb + "\n")
            except Exception:
                pass
            self.status_message(self.tr("status_error", err=exc_value), error=True)
            try:
                self.cancel_pending_question()
                self.next_question()
            except Exception:
                pass

        self.root.report_callback_exception = report

    # ------------------------------ Theme ----------------------------------

    def _setup_theme(self):
        # On X11 Tk 8.6 may report a ``tk scaling`` that ignores Xft.dpi, while
        # point-sized fonts are actually rendered at the Xft DPI (e.g. 192 on
        # HiDPI / 200% desktops).  Scale our widget geometry with the same
        # pixel-per-point ratio the fonts really use, otherwise text is drawn
        # twice as large as its containers and gets clipped.
        scaling = float(self.root.tk.call("tk", "scaling"))
        px_per_point = scaling
        if self.root.tk.call("tk", "windowingsystem") == "x11":
            xft_dpi = _xft_dpi()
            if xft_dpi:
                px_per_point = xft_dpi / 72.0
        self.dp = max(0.75, min(4.0, px_per_point / (96.0 / 72.0)))
        self._measure_fonts = {}

        families = set(tkfont.families(self.root))
        self.ui_font = next(
            (f for f in UI_FONT_FALLBACKS if f in families), "Helvetica"
        )
        self.kana_font = next(
            (f for f in KANA_FONT_FALLBACKS if f in families),
            next((f for f in FONT_FALLBACKS if f in families), "Helvetica"),
        )
        self.root.option_add("*Font", self.font_ui(10))

        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Kana.TCheckbutton", background=COLOR_BG,
                        foreground="#CBD5E1", focuscolor=COLOR_BG,
                        font=self.font_ui(9),
                        indicatorbackground=COLOR_SURFACE_2,
                        indicatorforeground=COLOR_ACCENT_SOFT,
                        bordercolor="#2E4266")
        style.map("Kana.TCheckbutton",
                  background=[("active", COLOR_BG)],
                  foreground=[("active", TEXT_STRONG)],
                  indicatorbackground=[("selected", "#1B2A4E")],
                  indicatorforeground=[("selected", COLOR_ACCENT_SOFT)],
                  bordercolor=[("selected", COLOR_ACCENT_SOFT)])

        icon = resource_path("assets", "io.github.iz0fiu.KanaQuiz.png")
        try:
            if os.path.exists(icon):
                self._icon = tk.PhotoImage(file=icon)
                self.root.iconphoto(True, self._icon)
        except tk.TclError:
            pass

    def px(self, value):
        """Scale a 96-dpi design pixel to the current Tk scaling."""
        return int(round(value * self.dp))

    def font_ui(self, size, bold=False):
        return (self.ui_font, int(round(size)), "bold" if bold else "normal")

    def font_kana(self, size, bold=False):
        return (self.kana_font, int(round(size)), "bold" if bold else "normal")

    def _font_measure(self, font):
        cached = self._measure_fonts.get(font)
        if cached is None:
            cached = tkfont.Font(root=self.root, family=font[0], size=font[1],
                                 weight=font[2])
            self._measure_fonts[font] = cached
        return cached

    # --------------------------- Persistence -------------------------------

    def load_state(self):
        data = {}
        legacy_path = self._find_legacy_save()
        path = SAVE_FILE if os.path.exists(SAVE_FILE) else legacy_path
        if path:
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except Exception as e:
                print(f"Error loading state: {e}")

        self.mode = data.get("mode", "direct")
        self.script_mode = data.get("script_mode", "hiragana")
        self.exam_mode = bool(data.get("exam_mode", False))
        self.lang = data.get("lang") or detect_language()
        self.levels = {
            c: int(l) for c, l in data.get("levels", {}).items() if c in HIRA2ROM
        }

        enabled = data.get("enabled")
        if enabled is None:
            # Migrate old format (hiragana_save2.json: "next_group" prefix + "missed")
            enabled = []
            for g in range(int(data.get("next_group", 1))):
                if g < len(BASE_GROUPS):
                    enabled.extend(h for (h, _, _) in BASE_GROUPS[g]["chars"])
            for entry in data.get("missed", []):
                if entry and entry[0] in HIRA2ROM:
                    self.levels.setdefault(entry[0], 0)
            if not enabled:
                enabled = [h for (h, _, _) in BASE_GROUPS[0]["chars"]]

        self.enabled = {c for c in enabled if c in HIRA2ROM}
        if not self.enabled:
            self.enabled = {h for (h, _, _) in BASE_GROUPS[0]["chars"]}

    @staticmethod
    def _find_legacy_save():
        for name in ("hiragana_save3.json", "hiragana_save2.json", "hiragana_save.json"):
            candidate = os.path.join(os.getcwd(), name)
            if os.path.exists(candidate):
                return candidate
        return None

    def save_state(self):
        data = {
            "version": 3,
            "mode": self.mode,
            "script_mode": self.script_mode,
            "exam_mode": self.exam_mode,
            "lang": self.lang,
            "levels": self.levels,
            "enabled": sorted(self.enabled),
        }
        try:
            with open(SAVE_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"Error saving state: {e}")

    # -------------------------------- UI -----------------------------------

    def _vsep(self, parent):
        sep = tk.Frame(parent, bg="#1E293B", width=max(1, self.px(1)),
                       height=self.px(16))
        sep.pack(side=tk.LEFT, padx=self.px(14))
        return sep

    def setup_ui(self):
        outer = tk.Frame(self.root, bg=COLOR_BG)
        outer.pack(fill=tk.BOTH, expand=True)

        # ---- Top bar ----
        topbar = tk.Frame(outer, bg=COLOR_BG)
        topbar.pack(side=tk.TOP, fill=tk.X, padx=self.px(28),
                    pady=(self.px(14), self.px(12)))

        brand = tk.Frame(topbar, bg=COLOR_BG)
        brand.pack(side=tk.LEFT)
        LogoMark(brand, self).pack(side=tk.LEFT)
        brand_text = tk.Frame(brand, bg=COLOR_BG)
        brand_text.pack(side=tk.LEFT, padx=(self.px(11), 0))
        tk.Label(brand_text, text=APP_NAME, font=self.font_ui(13, bold=True),
                 bg=COLOR_BG, fg=TEXT_STRONG).pack(anchor="w")
        tk.Label(brand_text, text="HIRAGANA & KATAKANA TRAINER",
                 font=self.font_ui(6.8), bg=COLOR_BG,
                 fg="#64748B").pack(anchor="w", pady=(self.px(1), 0))

        controls = tk.Frame(topbar, bg=COLOR_BG)
        controls.pack(side=tk.RIGHT)
        self.lang_btn = PillButton(controls, self, command=self.cycle_language,
                                   icon="globe", style="default", height=40,
                                   padx=14)
        self.exam_btn = PillButton(controls, self, command=self.toggle_exam,
                                   icon="clock", style="default", height=40,
                                   padx=14)
        self.script_btn = PillButton(controls, self, command=self.cycle_script,
                                     glyph="あ", style="strong", height=40,
                                     padx=14)
        self.mode_btn = PillButton(controls, self, command=self.toggle_mode,
                                   icon="swap", style="strong", height=40,
                                   padx=14)
        for btn in (self.lang_btn, self.exam_btn, self.script_btn, self.mode_btn):
            btn.pack(side=tk.LEFT, padx=(0, self.px(8)))

        tk.Frame(outer, bg="#16233A", height=max(1, self.px(1))).pack(
            side=tk.TOP, fill=tk.X)

        # ---- Footer / status line (reserved before the expanding content) ----
        footer = tk.Frame(outer, bg=COLOR_BG)
        footer.pack(side=tk.BOTTOM, fill=tk.X, pady=(0, self.px(12)))
        self.status_label = tk.Label(footer, text="", font=self.font_ui(8.4),
                                     bg=COLOR_BG, fg=COLOR_DIM)
        self.status_label.pack()

        # ---- Centered content column ----
        wrap = tk.Frame(outer, bg=COLOR_BG)
        wrap.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
        wrap.grid_columnconfigure(0, weight=1)
        wrap.grid_columnconfigure(2, weight=1)
        main = tk.Frame(wrap, bg=COLOR_BG, width=self.px(760))
        main.grid(row=0, column=1, sticky="n", pady=(self.px(16), 0))

        # Meta row: mode chip on the left, timer + mastery bars on the right
        meta = tk.Frame(main, bg=COLOR_BG)
        meta.pack(fill=tk.X, pady=(0, self.px(10)))
        chip = tk.Frame(meta, bg=COLOR_BG)
        chip.pack(side=tk.LEFT)
        dot = tk.Canvas(chip, width=self.px(8), height=self.px(8), bg=COLOR_BG,
                        highlightthickness=0, bd=0)
        r = self.px(3)
        dot.create_oval(self.px(1), self.px(1), self.px(1) + 2 * r,
                        self.px(1) + 2 * r, fill=COLOR_CYAN, outline="")
        dot.pack(side=tk.LEFT, padx=(0, self.px(6)))
        self.meta_chip = tk.Label(chip, text="", font=self.font_ui(7.9, bold=True),
                                  bg=COLOR_BG, fg=COLOR_CHIP)
        self.meta_chip.pack(side=tk.LEFT)
        self.mastery = MasteryBars(meta, self)
        self.mastery.pack(side=tk.RIGHT)
        self.timer_label = tk.Label(meta, text="", font=self.font_ui(10.5, bold=True),
                                    bg=COLOR_BG, fg=COLOR_AMBER)
        self.timer_label.pack(side=tk.RIGHT, padx=(0, self.px(10)))

        # Question card
        self.kana_card = KanaCard(main, self)
        self.kana_card.pack(fill=tk.X)

        # Feedback line (keeps its height so the layout does not jump)
        self.feedback_label = tk.Label(main, text="",
                                       font=self.font_ui(12.5, bold=True),
                                       bg=COLOR_BG)
        self.feedback_label.pack(pady=(self.px(4), self.px(4)))

        # 6 answer buttons (3x2 grid)
        grid = tk.Frame(main, bg=COLOR_BG)
        grid.pack(fill=tk.X)
        for i in range(6):
            btn = AnswerButton(grid, self, i, self.answer)
            row, col = divmod(i, 3)
            pad_l = 0 if col == 0 else self.px(6)
            pad_r = 0 if col == 2 else self.px(6)
            pad_t = 0 if row == 0 else self.px(12)
            btn.grid(row=row, column=col, sticky="ew",
                     padx=(pad_l, pad_r), pady=(pad_t, 0))
            self.buttons.append(btn)
        for col in range(3):
            grid.grid_columnconfigure(col, weight=1, uniform="answer")

        # Session stats + action buttons
        status = tk.Frame(main, bg=COLOR_BG)
        status.pack(fill=tk.X, pady=(self.px(16), 0))
        stats = tk.Frame(status, bg=COLOR_BG)
        stats.pack(side=tk.LEFT)
        self.stat_session_lbl = tk.Label(stats, text="", font=self.font_ui(9.2),
                                         bg=COLOR_BG, fg=MUTED)
        self.stat_session_lbl.pack(side=tk.LEFT, padx=(0, self.px(7)))
        IconView(stats, self, "check", CORRECT_GREEN, size=13).pack(side=tk.LEFT)
        self.stat_ok = tk.Label(stats, text="0", font=self.font_ui(9.4, bold=True),
                                bg=COLOR_BG, fg=TEXT)
        self.stat_ok.pack(side=tk.LEFT, padx=(self.px(4), self.px(8)))
        IconView(stats, self, "cross", WRONG_RED, size=13).pack(side=tk.LEFT)
        self.stat_ko = tk.Label(stats, text="0", font=self.font_ui(9.4, bold=True),
                                bg=COLOR_BG, fg=TEXT)
        self.stat_ko.pack(side=tk.LEFT, padx=(self.px(4), 0))
        self._vsep(stats)
        IconView(stats, self, "flame", COLOR_AMBER, size=13).pack(side=tk.LEFT)
        self.stat_streak_lbl = tk.Label(stats, text="", font=self.font_ui(9.2),
                                        bg=COLOR_BG, fg=MUTED)
        self.stat_streak_lbl.pack(side=tk.LEFT, padx=(self.px(6), self.px(5)))
        self.stat_streak = tk.Label(stats, text="0", font=self.font_ui(9.4, bold=True),
                                    bg=COLOR_BG, fg=TEXT)
        self.stat_streak.pack(side=tk.LEFT)
        self._vsep(stats)
        self.stat_active_lbl = tk.Label(stats, text="", font=self.font_ui(9.2),
                                        bg=COLOR_BG, fg=MUTED)
        self.stat_active_lbl.pack(side=tk.LEFT, padx=(0, self.px(6)))
        self.stat_active = tk.Label(stats, text="0", font=self.font_ui(9.4, bold=True),
                                    bg=COLOR_BG, fg=TEXT)
        self.stat_active.pack(side=tk.LEFT)

        actions = tk.Frame(status, bg=COLOR_BG)
        actions.pack(side=tk.RIGHT)
        self.table_btn = PillButton(actions, self, command=self.toggle_table,
                                    icon="table", style="default", height=44,
                                    padx=15)
        self.save_btn = PillButton(actions, self, command=self.save_and_quit,
                                   icon="save", style="accent", height=44,
                                   padx=15)
        self.table_btn.pack(side=tk.LEFT, padx=(0, self.px(8)))
        self.save_btn.pack(side=tk.LEFT)

        # Gojuon table (hidden by default)
        self.table_frame = tk.Frame(main, bg=COLOR_BG)
        self.table_cells = {}
        self._build_table()

    def _build_table(self):
        for col, vowel in enumerate(("a", "i", "u", "e", "o")):
            tk.Label(self.table_frame, text=vowel, font=self.font_ui(8.2),
                     bg=COLOR_BG, fg=COLOR_DIM).grid(
                row=0, column=col, pady=(0, self.px(4)))

        for r, row in enumerate(DISPLAY_GRID, start=1):
            for c, hira in enumerate(row):
                if hira is None:
                    continue
                cell = tk.Button(
                    self.table_frame, text=hira, width=3,
                    font=self.font_kana(13), relief=tk.FLAT, bd=0,
                    highlightthickness=0, cursor="hand2",
                    command=lambda h=hira: self.toggle_char(h),
                )
                cell.grid(row=r, column=c, padx=self.px(2), pady=self.px(2))
                self.table_cells[hira] = cell

        ext_frame = tk.Frame(self.table_frame, bg=COLOR_BG)
        ext_frame.grid(row=len(DISPLAY_GRID) + 1, column=0, columnspan=5,
                       pady=(self.px(8), 0))
        for i, g in enumerate(g for g in GROUPS if g["extended"]):
            hiras = [h for (h, _, _) in g["chars"]]
            var = tk.BooleanVar(value=any(h in self.enabled for h in hiras))
            cb = ttk.Checkbutton(
                ext_frame, text=g["name"], variable=var,
                style="Kana.TCheckbutton",
                command=lambda h=hiras, v=var: self.toggle_group(h, v.get()),
            )
            cb.grid(row=i // 6, column=i % 6, padx=self.px(4), pady=self.px(2),
                    sticky="w")

        self.refresh_table()

    def refresh_table(self):
        for hira, cell in self.table_cells.items():
            if hira in self.enabled:
                bg = level_color(self.levels.get(hira, 0))
                cell.config(bg=bg, fg=COLOR_TABLE_FG, activebackground=bg,
                            activeforeground=COLOR_TABLE_FG)
            else:
                cell.config(bg=COLOR_CELL_OFF, fg=COLOR_CELL_OFF_FG,
                            activebackground=COLOR_CELL_OFF,
                            activeforeground=COLOR_CELL_OFF_FG)

    def toggle_table(self):
        if self.table_frame.winfo_ismapped():
            self.table_frame.pack_forget()
            self.table_btn.set_selected(False)
        else:
            self.table_frame.pack(pady=(self.px(10), 0))
            self.table_btn.set_selected(True)

    def toggle_char(self, hira):
        if hira in self.enabled:
            self.enabled.discard(hira)
        else:
            self.enabled.add(hira)
        if not self.enabled:
            self.enabled.add(hira)
        self.refresh_table()
        self._update_stats()
        self.status_message(self.tr("status_chars", n=len(self.enabled)))

    def toggle_group(self, hiras, state):
        for h in hiras:
            if state:
                self.enabled.add(h)
            else:
                self.enabled.discard(h)
        if not self.enabled:
            self.enabled.add(hiras[0])
        self.refresh_table()
        self._update_stats()
        self.status_message(self.tr("status_chars", n=len(self.enabled)))

    # --------------------------- Language / labels -------------------------

    def _update_meta(self):
        script = self.tr(f"script_{self.script_mode}").upper()
        mode = self.tr("mode_direct" if self.mode == "direct"
                       else "mode_reverse").upper()
        self.meta_chip.config(text=f"{script}  ·  {mode}")

    def _apply_language(self):
        self.root.title(APP_NAME)
        self.mode_btn.set_text(
            self.tr("mode_direct" if self.mode == "direct" else "mode_reverse")
        )
        self.script_btn.set_text(self.tr(f"script_{self.script_mode}"),
                                 glyph=SCRIPT_GLYPHS[self.script_mode])
        self.lang_btn.set_text(self.tr("lang_btn"))
        self.table_btn.set_text(self.tr("table_btn"))
        self.save_btn.set_text(self.tr("save_quit_btn"))
        self.stat_session_lbl.config(text=self.tr("session_label"))
        self.stat_streak_lbl.config(text=self.tr("streak_label"))
        self.stat_active_lbl.config(text=self.tr("active_label"))
        self._update_exam_btn()
        self._update_meta()
        self.kana_card.set_content(
            corner=self.tr("question_tag"),
            prompt=self.tr("prompt_direct" if self.mode == "direct"
                           else "prompt_reverse"),
        )
        self.status_message(self.tr("footer_hint"))
        self._update_stats()

    def cycle_language(self):
        self.tr.set_language(self.tr.next_language())
        self.lang = self.tr.lang
        self._apply_language()

    # --------------------------- UI interactions ---------------------------

    def toggle_mode(self):
        self.mode = "reverse" if self.mode == "direct" else "direct"
        self.mode_btn.set_text(
            self.tr("mode_direct" if self.mode == "direct" else "mode_reverse")
        )
        self._update_meta()
        self.next_question()

    def cycle_script(self):
        order = ["hiragana", "katakana", "misto"]
        self.script_mode = order[(order.index(self.script_mode) + 1) % len(order)]
        self.script_btn.set_text(self.tr(f"script_{self.script_mode}"),
                                 glyph=SCRIPT_GLYPHS[self.script_mode])
        self._update_meta()
        self.next_question()

    def toggle_exam(self):
        self.exam_mode = not self.exam_mode
        self._update_exam_btn()
        self.cancel_timer()
        self.next_question()

    def _update_exam_btn(self):
        self.exam_btn.set_text(self.tr("exam_on" if self.exam_mode else "exam_off"))
        self.exam_btn.set_selected(self.exam_mode, style="success")

    def _bind_keys(self):
        # One handler for all keys: digits 1-6 (top row and keypad, regardless
        # of NumLock) and M for mode. Keypad keycodes are mapped because without
        # NumLock Tk reports arrow symbols with an empty char.
        KEYPAD_CODES = {83: 4, 84: 5, 85: 6, 87: 1, 88: 2, 89: 3}

        def on_key(event):
            if event.char and event.char in "123456":
                self.answer(int(event.char) - 1)
            elif event.keycode in KEYPAD_CODES:
                self.answer(KEYPAD_CODES[event.keycode] - 1)
            elif event.char and event.char in "mM":
                self.toggle_mode()

        self.root.bind_all("<KeyPress>", on_key)

    def status_message(self, msg, error=False):
        self.status_label.config(text=msg,
                                 fg=WRONG_RED if error else COLOR_DIM)

    def _update_stats(self):
        wrong = self.session_total - self.session_correct
        self.stat_ok.config(text=str(self.session_correct))
        self.stat_ko.config(text=str(wrong))
        self.stat_streak.config(text=str(self.streak))
        self.stat_active.config(text=str(len(self.enabled)))

    def _update_mastery(self):
        current = getattr(self, "current_char", None)
        self.mastery.set_level(self.levels.get(current, 0) if current else 0)

    # -------------------------- Quiz logic ---------------------------------

    def _current_script(self):
        if self.script_mode == "misto":
            return random.choice(["hiragana", "katakana"])
        return self.script_mode

    def next_question(self):
        self.after_id = None
        self.cancel_timer()

        if not self.enabled:
            self.kana_card.set_content(kana=self.tr("no_chars"), prompt="",
                                       small=True)
            return

        # Simplified SRS: lower-level characters appear more often
        active = sorted(self.enabled)
        weights = [LEVEL_MAX + 1 - self.levels.get(c, 0) for c in active]
        canonical = random.choices(active, weights=weights, k=1)[0]
        romaji = HIRA2ROM[canonical]
        script = self._current_script()
        display_char = HIRA2KATA[canonical] if script == "katakana" else canonical

        self.current_char = canonical
        self.current_romaji = romaji
        self.current_script = script

        if self.mode == "direct":
            question = display_char
        else:
            question = romaji
        self.kana_card.set_content(
            corner=self.tr("question_tag"), kana=question,
            prompt=self.tr("prompt_direct" if self.mode == "direct"
                           else "prompt_reverse"),
            small=False,
        )

        options = self._build_options(canonical)
        self.current_options = options

        kana_options = (self.mode == "reverse")
        for i, btn in enumerate(self.buttons):
            btn.reset()
            btn.set_text(options[i], kana=kana_options)

        self.feedback_label.config(text="")
        self._update_meta()
        self._update_mastery()
        self._update_stats()
        self.refresh_table()
        self.status_message(self.tr("footer_hint"))

        if self.exam_mode:
            self.start_timer()

    def _display(self, canonical):
        return HIRA2KATA[canonical] if self.current_script == "katakana" else canonical

    def _build_options(self, canonical):
        """Return 6 unique options for the given canonical character.
        Direct mode: romaji options. Reverse mode: kana in the current script.
        Distractors prefer confusable and active characters."""
        correct_romaji = HIRA2ROM[canonical]
        is_direct = (self.mode == "direct")

        if is_direct:
            correct_display = correct_romaji
        else:
            correct_display = self._display(canonical)

        wrong = []
        seen = {correct_display}

        def as_display(romaji):
            if is_direct:
                return romaji
            pool = sorted(c for c in self.enabled if HIRA2ROM[c] == romaji) \
                or sorted(c for c in ALL_CANONICAL if HIRA2ROM[c] == romaji)
            return self._display(pool[0])

        active_romaji = {HIRA2ROM[c] for c in self.enabled}

        # 1) Confusable distractors: same consonant/vowel or known pairs
        confusable = {
            r for r in active_romaji
            if r != correct_romaji
            and (r[0] == correct_romaji[0] or r[-1] == correct_romaji[-1])
        }
        for a, b in CONFUSABLE_PAIRS:
            if correct_romaji == a and b in active_romaji:
                confusable.add(b)
            elif correct_romaji == b and a in active_romaji:
                confusable.add(a)

        pool = list(confusable)
        random.shuffle(pool)

        # 2) Fill with remaining active characters
        rest = [r for r in active_romaji if r != correct_romaji and r not in confusable]
        random.shuffle(rest)
        romaji_pool = pool + rest

        for r in romaji_pool:
            disp = as_display(r)
            if disp not in seen:
                wrong.append(disp)
                seen.add(disp)
            if len(wrong) == 5:
                break

        # 3) Last resort: any existing romaji, still without duplicates
        if len(wrong) < 5:
            full = [r for r in set(HIRA2ROM.values()) if r != correct_romaji]
            random.shuffle(full)
            for r in full:
                disp = as_display(r)
                if disp not in seen:
                    wrong.append(disp)
                    seen.add(disp)
                if len(wrong) == 5:
                    break

        options = [correct_display] + wrong
        random.shuffle(options)
        return options

    # ------------------------------ Answer ---------------------------------

    def answer(self, idx):
        # Ignore only if the button is disabled (feedback in progress).
        # NB: state is 'active' while the mouse hovers a button — do not treat
        # that as disabled or mouse clicks would be ignored.
        if self.buttons[idx].cget("state") == "disabled" or self.current_options is None:
            return
        self.cancel_timer()

        for btn in self.buttons:
            btn.set_enabled(False)

        chosen = self.current_options[idx]
        if self.mode == "direct":
            is_correct = (chosen == self.current_romaji)
            correct_idx = self.current_options.index(self.current_romaji)
        else:
            is_correct = (chosen == self.current_char)
            disp = HIRA2KATA[self.current_char] if self.current_script == "katakana" else self.current_char
            correct_idx = self.current_options.index(disp)

        if is_correct:
            self.buttons[idx].set_feedback("correct")
        else:
            self.buttons[idx].set_feedback("wrong")
            self.buttons[correct_idx].set_feedback("correct")
            self.root.bell()

        self.session_total += 1
        if is_correct:
            self.session_correct += 1
            self.streak += 1
            self.levels[self.current_char] = min(
                self.levels.get(self.current_char, 0) + 1, LEVEL_MAX
            )
            self.feedback_label.config(text=self.tr("correct"), fg=CORRECT_GREEN)
        else:
            self.streak = 0
            self.levels[self.current_char] = 0
            if self.mode == "direct":
                msg = self.tr("wrong_era", answer=self.current_romaji)
            else:
                msg = self.tr("wrong_era", answer=self.current_char)
            self.feedback_label.config(text=msg, fg=WRONG_RED)

        self._update_stats()
        self._update_mastery()
        self._maybe_suggest_group()
        self.after_id = self.root.after(FEEDBACK_DELAY_MS, self.next_question)

    # --------------------------- Exam mode ---------------------------------

    def start_timer(self):
        self.timer_left = EXAM_SECONDS
        self._tick()

    def _tick(self):
        if self.timer_left <= 0:
            self.timer_id = None
            self._timeout()
            return
        self.timer_label.config(text=f"⏱ {self.timer_left}")
        self.timer_left -= 1
        self.timer_id = self.root.after(1000, self._tick)

    def cancel_timer(self):
        if self.timer_id is not None:
            try:
                self.root.after_cancel(self.timer_id)
            except Exception:
                pass
            self.timer_id = None
        self.timer_label.config(text="")

    def _timeout(self):
        for btn in self.buttons:
            btn.set_enabled(False)
        self.session_total += 1
        self.streak = 0
        self.levels[self.current_char] = 0
        self.root.bell()
        if self.mode == "direct":
            answer_text = self.current_romaji
            correct_disp = self.current_romaji
        else:
            answer_text = self.current_char
            correct_disp = (HIRA2KATA[self.current_char]
                            if self.current_script == "katakana"
                            else self.current_char)
        if self.current_options and correct_disp in self.current_options:
            self.buttons[self.current_options.index(correct_disp)].set_feedback("correct")
        self.feedback_label.config(
            text=self.tr("timeout_era", answer=answer_text), fg=WRONG_RED
        )
        self._update_stats()
        self._update_mastery()
        self._maybe_suggest_group()
        self.after_id = self.root.after(FEEDBACK_DELAY_MS, self.next_question)

    # --------------------- Suggest a new group -----------------------------

    def _maybe_suggest_group(self):
        if self.suggested or self.session_total < SESSION_WINDOW:
            return
        if self.session_correct / self.session_total < SESSION_ACCURACY:
            return

        inactive = [
            g for g in GROUPS
            if not any(h in self.enabled for h, _, _ in g["chars"])
        ]
        if not inactive:
            return
        self.suggested = True
        g = inactive[0]
        chars = "  ".join(h for h, _, _ in g["chars"])
        if messagebox.askyesno(
            self.tr("suggest_title"),
            self.tr(
                "suggest_body",
                correct=self.session_correct,
                total=self.session_total,
                pct=self.session_correct / self.session_total * 100,
                group=g["name"],
                chars=chars,
            ),
            parent=self.root,
        ):
            for h, _, _ in g["chars"]:
                self.enabled.add(h)
            self.refresh_table()
            self._update_stats()
            self.status_message(self.tr("group_added", group=g["name"]))

    # ------------------------------ Exit -----------------------------------

    def cancel_pending_question(self):
        if self.after_id is not None:
            try:
                self.root.after_cancel(self.after_id)
            except Exception:
                pass
            self.after_id = None
        self.cancel_timer()

    def save_and_quit(self):
        self.save_state()
        self.cancel_pending_question()
        self.root.destroy()


def main():
    root = tk.Tk()
    KanaQuizApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
