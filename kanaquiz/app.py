# -*- coding: utf-8 -*-
"""KanaQuiz — Tkinter application."""

import json
import os
import random
import sys
import tkinter as tk
from tkinter import ttk, messagebox, font as tkfont

from . import APP_NAME, __version__
from .i18n import Translator, detect_language
from .kana import (
    ALL_CANONICAL, BASE_GROUPS, COLOR_BG, COLOR_CELL_OFF, COLOR_L4,
    CONFUSABLE_PAIRS, CORRECT_GREEN, DISPLAY_GRID, EXAM_SECONDS,
    FEEDBACK_DELAY_MS, FONT_FALLBACKS, GROUPS, HIRA2KATA, HIRA2ROM,
    LEVEL_MAX, QUESTION_FONT_SIZE, SESSION_ACCURACY, SESSION_WINDOW,
    WRONG_RED, level_color,
)

SAVE_NAME = "kanaquiz_save.json"
LOG_NAME = "kanaquiz_error.log"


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


class KanaQuizApp:
    def __init__(self, root):
        self.root = root
        self.root.configure(bg=COLOR_BG)
        self.root.minsize(680, 500)

        self._setup_theme()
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
            self.status_message(self.tr("status_error", err=exc_value))
            try:
                self.cancel_pending_question()
                self.next_question()
            except Exception:
                pass

        self.root.report_callback_exception = report

    # ------------------------------ Theme ----------------------------------

    def _setup_theme(self):
        self.root.option_add("*Font", ("Helvetica", 12))
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TCheckbutton", background=COLOR_BG)
        style.configure("TLabel", background=COLOR_BG)
        style.configure("TFrame", background=COLOR_BG)

        families = set(tkfont.families(self.root))
        self.kana_font = next(
            (f for f in FONT_FALLBACKS if f in families), "Helvetica"
        )

        icon = resource_path("assets", "io.github.iz0fiu.KanaQuiz.png")
        try:
            if os.path.exists(icon):
                self._icon = tk.PhotoImage(file=icon)
                self.root.iconphoto(True, self._icon)
        except tk.TclError:
            pass

    def _f(self, size, bold=False):
        weight = "bold" if bold else "normal"
        return (self.kana_font, size, weight)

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

    def setup_ui(self):
        container = tk.Frame(self.root, bg=COLOR_BG, padx=12, pady=8)
        container.pack(fill=tk.BOTH, expand=True)

        # ---- Top bar: mode selectors ----
        top = tk.Frame(container, bg=COLOR_BG)
        top.pack(side=tk.TOP, fill=tk.X)

        self.mode_btn = tk.Button(
            top, text="", font=("Helvetica", 12), command=self.toggle_mode,
            bg="#E8E3D8", relief=tk.FLAT, padx=10,
        )
        self.mode_btn.pack(side=tk.RIGHT, padx=2)

        self.script_btn = tk.Button(
            top, text="", font=("Helvetica", 12), command=self.cycle_script,
            bg="#E8E3D8", relief=tk.FLAT, padx=10,
        )
        self.script_btn.pack(side=tk.RIGHT, padx=2)

        self.exam_btn = tk.Button(
            top, text="", font=("Helvetica", 12), command=self.toggle_exam,
            bg="#E8E3D8", relief=tk.FLAT, padx=10,
        )
        self.exam_btn.pack(side=tk.RIGHT, padx=2)

        self.lang_btn = tk.Button(
            top, text="", font=("Helvetica", 12), command=self.cycle_language,
            bg="#E8E3D8", relief=tk.FLAT, padx=10,
        )
        self.lang_btn.pack(side=tk.LEFT, padx=2)

        # ---- Timer (exam mode) ----
        self.timer_label = tk.Label(
            container, text="", font=("Helvetica", 16, "bold"), bg=COLOR_BG,
            fg=WRONG_RED,
        )
        self.timer_label.pack()

        # ---- Question ----
        self.question_label = tk.Label(
            container, text="", font=self._f(QUESTION_FONT_SIZE, bold=True),
            bg=COLOR_BG,
        )
        self.question_label.pack(pady=(10, 4))

        self.feedback_label = tk.Label(
            container, text="", font=("Helvetica", 18, "bold"), bg=COLOR_BG
        )
        self.feedback_label.pack(pady=2)

        # ---- 6 answer buttons (3x2 grid) ----
        button_frame = tk.Frame(container, bg=COLOR_BG)
        button_frame.pack(pady=8)

        for i in range(6):
            btn = tk.Button(
                button_frame, text="", width=10, height=2,
                font=self._f(20, bold=True), relief=tk.FLAT,
                bg="white", activebackground="#EFEAE0",
                command=lambda i=i: self.answer(i),
            )
            btn.grid(row=i // 3, column=i % 3, padx=12, pady=8)
            self.buttons.append(btn)

        # ---- Session stats ----
        self.stats_label = tk.Label(
            container, text="", font=("Helvetica", 13), bg=COLOR_BG
        )
        self.stats_label.pack(pady=(2, 0))
        self._update_stats()

        # ---- Auxiliary buttons ----
        aux = tk.Frame(container, bg=COLOR_BG)
        aux.pack(pady=6)

        self.table_btn = tk.Button(
            aux, text="", font=("Helvetica", 12),
            command=self.toggle_table, bg="#E8E3D8", relief=tk.FLAT, padx=10,
        )
        self.table_btn.pack(side=tk.LEFT, padx=4)

        self.save_btn = tk.Button(
            aux, text="", font=("Helvetica", 12),
            command=self.save_and_quit, bg="#E8E3D8", relief=tk.FLAT, padx=10,
        )
        self.save_btn.pack(side=tk.LEFT, padx=4)

        # ---- Gojūon table (hidden by default) ----
        self.table_frame = tk.Frame(container, bg=COLOR_BG)
        self.table_cells = {}
        self._build_table()

        # ---- Status messages ----
        self.status_label = tk.Label(
            container, text="", font=("Helvetica", 10), bg=COLOR_BG, fg="gray40"
        )
        self.status_label.pack(side=tk.BOTTOM, pady=2)

    def _build_table(self):
        header = tk.Label(
            self.table_frame, text="  ".join(["a", "i", "u", "e", "o"]),
            font=("Helvetica", 10), bg=COLOR_BG, fg="gray40",
        )
        header.grid(row=0, column=0, columnspan=5, pady=(0, 2))

        for r, row in enumerate(DISPLAY_GRID, start=1):
            for c, hira in enumerate(row):
                if hira is None:
                    tk.Label(self.table_frame, text=" ", bg=COLOR_BG, width=4).grid(
                        row=r, column=c, padx=1, pady=1
                    )
                    continue
                cell = tk.Button(
                    self.table_frame, text=hira, width=4,
                    font=self._f(15), relief=tk.FLAT,
                    command=lambda h=hira: self.toggle_char(h),
                )
                cell.grid(row=r, column=c, padx=1, pady=1)
                self.table_cells[hira] = cell

        ext_frame = tk.Frame(self.table_frame, bg=COLOR_BG)
        ext_frame.grid(row=len(DISPLAY_GRID) + 1, column=0, columnspan=5, pady=(6, 0))

        for i, g in enumerate(g for g in GROUPS if g["extended"]):
            hiras = [h for (h, _, _) in g["chars"]]
            var = tk.BooleanVar(value=any(h in self.enabled for h in hiras))
            cb = ttk.Checkbutton(
                ext_frame, text=g["name"], variable=var,
                command=lambda h=hiras, v=var: self.toggle_group(h, v.get()),
            )
            cb.grid(row=i // 6, column=i % 6, padx=4, pady=1, sticky="w")

        self.refresh_table()

    def refresh_table(self):
        for hira, cell in self.table_cells.items():
            if hira in self.enabled:
                cell.config(
                    bg=level_color(self.levels.get(hira, 0)),
                    fg="black", text=hira,
                )
            else:
                cell.config(bg=COLOR_CELL_OFF, fg="gray55")

    def toggle_table(self):
        if self.table_frame.winfo_ismapped():
            self.table_frame.pack_forget()
            self.table_btn.config(relief=tk.FLAT)
        else:
            self.table_frame.pack(pady=6)
            self.table_btn.config(relief=tk.SUNKEN)

    def toggle_char(self, hira):
        if hira in self.enabled:
            self.enabled.discard(hira)
        else:
            self.enabled.add(hira)
        if not self.enabled:
            self.enabled.add(hira)
        self.refresh_table()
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
        self.status_message(self.tr("status_chars", n=len(self.enabled)))

    # --------------------------- Language / labels -------------------------

    def _apply_language(self):
        self.root.title(APP_NAME)
        self.mode_btn.config(
            text=self.tr("mode_direct" if self.mode == "direct" else "mode_reverse")
        )
        self.script_btn.config(text=self.tr(f"script_{self.script_mode}"))
        self.lang_btn.config(text=self.tr("lang_btn"))
        self.table_btn.config(text=self.tr("table_btn"))
        self.save_btn.config(text=self.tr("save_quit_btn"))
        self._update_exam_btn()
        self._update_stats()

    def cycle_language(self):
        self.tr.set_language(self.tr.next_language())
        self.lang = self.tr.lang
        self._apply_language()
        self.status_message(self.tr("status_active", n=len(self.enabled)))

    # --------------------------- UI interactions ---------------------------

    def toggle_mode(self):
        self.mode = "reverse" if self.mode == "direct" else "direct"
        self.mode_btn.config(
            text=self.tr("mode_direct" if self.mode == "direct" else "mode_reverse")
        )
        self.next_question()

    def cycle_script(self):
        order = ["hiragana", "katakana", "misto"]
        self.script_mode = order[(order.index(self.script_mode) + 1) % len(order)]
        self.script_btn.config(text=self.tr(f"script_{self.script_mode}"))
        self.next_question()

    def toggle_exam(self):
        self.exam_mode = not self.exam_mode
        self._update_exam_btn()
        self.cancel_timer()
        self.next_question()

    def _update_exam_btn(self):
        if self.exam_mode:
            self.exam_btn.config(text=self.tr("exam_on"), bg=COLOR_L4)
        else:
            self.exam_btn.config(text=self.tr("exam_off"), bg="#E8E3D8")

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

    def status_message(self, msg):
        self.status_label.config(text=msg)

    def _update_stats(self):
        wrong = self.session_total - self.session_correct
        acc = (
            f" ({self.session_correct / self.session_total * 100:.0f}%)"
            if self.session_total else ""
        )
        self.stats_label.config(
            text=self.tr("stats", correct=self.session_correct, wrong=wrong,
                         acc=acc, streak=self.streak)
        )

    # -------------------------- Quiz logic ---------------------------------

    def _current_script(self):
        if self.script_mode == "misto":
            return random.choice(["hiragana", "katakana"])
        return self.script_mode

    def next_question(self):
        self.after_id = None
        self.cancel_timer()

        if not self.enabled:
            self.question_label.config(text=self.tr("no_chars"))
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
            self.question_label.config(text=display_char)
        else:
            self.question_label.config(text=romaji)

        options = self._build_options(canonical)
        self.current_options = options

        for i, btn in enumerate(self.buttons):
            btn.config(
                text=options[i], state=tk.NORMAL,
                bg="white", fg="black", activebackground="#EFEAE0",
            )

        self.feedback_label.config(text="")
        self.status_message(self.tr("status_active", n=len(self.enabled)))
        self.refresh_table()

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
            btn.config(state=tk.DISABLED)

        chosen = self.current_options[idx]
        if self.mode == "direct":
            is_correct = (chosen == self.current_romaji)
            correct_idx = self.current_options.index(self.current_romaji)
        else:
            is_correct = (chosen == self.current_char)
            disp = HIRA2KATA[self.current_char] if self.current_script == "katakana" else self.current_char
            correct_idx = self.current_options.index(disp)

        self.buttons[idx].config(bg=(COLOR_L4 if is_correct else "#EF9A9A"))
        if not is_correct:
            self.buttons[correct_idx].config(bg=COLOR_L4, fg=CORRECT_GREEN)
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
            btn.config(state=tk.DISABLED)
        self.session_total += 1
        self.streak = 0
        self.levels[self.current_char] = 0
        self.root.bell()
        answer_text = (
            self.current_char if self.mode == "reverse" else self.current_romaji
        )
        self.feedback_label.config(
            text=self.tr("timeout_era", answer=answer_text), fg=WRONG_RED
        )
        self._update_stats()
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
