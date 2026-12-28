#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Nebula Forge Neo Launcher
Nebula-themed GUI wrapper that replaces webui-user.bat for
Stable Diffusion WebUI Forge Neo.

- Console runs inside this window (terminal-like \\r progress)
- Optional minimized console with graphical generation progress bar
- Start / Stop / Restart, COMMANDLINE_ARGS, tray, open UI
"""

from __future__ import annotations

import json
import os
import queue
import re
import shlex
import subprocess
import sys
import threading
import ctypes
import time
import webbrowser
from pathlib import Path
from typing import Optional

HAS_TRAY = False
try:
    import pystray
    from PIL import Image, ImageDraw
    HAS_TRAY = True
except ImportError:
    pass

import tkinter as tk
from tkinter import ttk
from tkinter import filedialog, messagebox, scrolledtext

# ---------------------------------------------------------------------------
# Nebula palette
# ---------------------------------------------------------------------------
NB = {
    "void": "#08080c",
    "bg": "#0c0c12",
    "elevated": "#12121a",
    "panel": "#16161f",
    "hover": "#1a1a24",
    "border": "#252532",
    "border_str": "#2e2e3c",
    "text": "#e4e4ed",
    "text_muted": "#8b8b9e",
    "text_dim": "#5c5c70",
    "accent": "#22d3ee",
    "accent_dim": "#0891b2",
    "accent_soft": "#0e3a42",
    "accent_glow": "#163a44",
    "btn": "#1c1c28",
    "btn_hover": "#262634",
    "btn_primary": "#167e92",
    "btn_pri_hov": "#1a9bb0",
    "success": "#34d399",
    "danger": "#f87171",
    "danger_bg": "#3f1a1a",
    "danger_hov": "#5a2222",
    "warning": "#fbbf24",
    "track": "#2a2a38",
}

CONFIG_NAME = "nebula_launcher_config.json"
DEFAULT_ARGS = "--autolaunch --theme dark --no-prompt-history --reserve-vram 2 --disable-sage"
DEFAULT_PORT = 7860

_ANSI_RE = re.compile(
    r"""
    \x1b\[ [0-9;?]* [A-Za-z]
  | \x1b\] [^\x07\x1b]* (?:\x07|\x1b\\)
  | \x1b[()][0-9A-Za-z]
  | \x1b.
    """,
    re.VERBOSE,
)

# tqdm / Forge progress lines
_PROGRESS_RE = re.compile(
    r"""
    (?P<pct>\d+(?:\.\d+)?)\s*%
    \|[^|]*\|
    \s*(?P<cur>\d+)\s*/\s*(?P<total>\d+)
    (?:\s*\[
        (?P<elapsed>\?|\d+:\d+(?::\d+)?)
        (?:<(?P<remaining>\?|\d+:\d+(?::\d+)?))?
        (?:,\s*(?P<rate>\?|[\d.]+)\s*(?P<unit>it/s|s/it))?
    \])?
    """,
    re.VERBOSE | re.IGNORECASE,
)

_STEP_RE = re.compile(
    r"(?:step|sampling|steps?)\s*[:=]?\s*(?P<cur>\d+)\s*/\s*(?P<total>\d+)",
    re.IGNORECASE,
)
_RATE_RE = re.compile(r"(?P<rate>[\d.]+)\s*(?P<unit>it/s|s/it)", re.IGNORECASE)
_ELAPSED_RE = re.compile(r"\[(?P<elapsed>\d+:\d+(?::\d+)?)")


def _parse_time_to_seconds(value) -> float | None:
    """Convert tqdm time (00:06, 1:02:03) or numeric seconds to float seconds."""
    if value is None or value == "" or value == "?":
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip()
    if not s or s == "?":
        return None
    # plain number
    try:
        return float(s)
    except ValueError:
        pass
    parts = s.split(":")
    try:
        nums = [float(x) for x in parts]
    except ValueError:
        return None
    if len(nums) == 2:  # MM:SS or M:SS.s
        return nums[0] * 60 + nums[1]
    if len(nums) == 3:  # HH:MM:SS
        return nums[0] * 3600 + nums[1] * 60 + nums[2]
    return None


def format_elapsed(value) -> str:
    """
    Match Forge Neo (modules/call_queue.py):
      3.3 sec.   ·   1 min. 3.3 sec.
    """
    secs = _parse_time_to_seconds(value)
    if secs is None:
        return "—"
    if secs < 0:
        secs = 0.0

    elapsed_m = int(secs // 60)
    elapsed_s = secs % 60
    # Same formatting as Forge Neo UI
    elapsed_text = f"{elapsed_s:.1f} sec."
    if elapsed_m > 0:
        elapsed_text = f"{elapsed_m} min. " + elapsed_text
    return elapsed_text


# Forge / A1111 final line, e.g. "Time taken: 3.5 sec." or "Time taken: 3.5s"
# Matches console + HTML: "Time taken: 3.3 sec." / "Time taken: 1 min. 3.3 sec."
_TIME_TAKEN_RE = re.compile(
    r"Time\s+taken:\s*(?:(?P<mins>\d+)\s*min\.?\s*)?(?P<secs>\d+(?:\.\d+)?)\s*(?:sec(?:onds?)?|s)\.?",
    re.IGNORECASE,
)


def parse_time_taken(text: str) -> float | None:
    """Extract Forge Neo's official generation duration (same value as the UI)."""
    m = _TIME_TAKEN_RE.search(strip_ansi(text))
    if not m:
        return None
    try:
        secs = float(m.group("secs"))
        mins = m.group("mins")
        if mins:
            secs += int(mins) * 60
        return secs
    except (ValueError, TypeError):
        return None


def resource_path(*parts: str) -> Path:
    return Path(__file__).resolve().parent.joinpath(*parts)


def load_config() -> dict:
    cfg_path = resource_path(CONFIG_NAME)
    defaults = {
        "forge_root": str(resource_path()),
        "commandline_args": DEFAULT_ARGS,
        "start_on_launch": False,
        "minimize_to_tray_on_start": False,
        "minimize_console": False,
        "window_geometry": "980x700",
    }
    if cfg_path.is_file():
        try:
            data = json.loads(cfg_path.read_text(encoding="utf-8"))
            defaults.update({k: v for k, v in data.items() if k in defaults})
        except Exception:
            pass
    return defaults


def save_config(cfg: dict) -> None:
    try:
        resource_path(CONFIG_NAME).write_text(
            json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8"
        )
    except Exception:
        pass


def find_python(forge_root: Path) -> Path:
    """Locate the Python used by this Forge install (venv or embedded)."""
    candidates = [
        # Standard venv
        forge_root / "venv" / "Scripts" / "python.exe",
        forge_root / "venv" / "Scripts" / "python",
        forge_root / "venv" / "bin" / "python",
        forge_root / "venv" / "bin" / "python3",
        # Common Windows portable / embedded layouts
        forge_root / "python" / "python.exe",
        forge_root / "python_embeded" / "python.exe",
        forge_root / "system" / "python" / "python.exe",
        forge_root.parent / "python" / "python.exe",
        forge_root.parent / "python_embeded" / "python.exe",
        # Prefer console python over pythonw if we fall back
    ]
    for c in candidates:
        if c.is_file():
            return c
    # Last resort: never use pythonw for the child (no useful stdio)
    exe = Path(sys.executable)
    if exe.name.lower() == "pythonw.exe":
        sibling = exe.with_name("python.exe")
        if sibling.is_file():
            return sibling
    return exe


def find_launch_script(forge_root: Path) -> Optional[Path]:
    for name in ("launch.py", "webui.py"):
        p = forge_root / name
        if p.is_file():
            return p
    return None


def build_venv_env(forge_root: Path, python: Path) -> dict:
    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    env["ERROR_REPORTING"] = "FALSE"
    env["SD_WEBUI_RESTART"] = str(forge_root / "tmp" / "restart")
    env.setdefault("TERM", "xterm-256color")
    env.setdefault("COLUMNS", "120")
    env.setdefault("LINES", "40")
    env.setdefault("NO_COLOR", "1")
    env.setdefault("FORCE_COLOR", "0")
    env.setdefault("TQDM_MININTERVAL", "0.1")

    scripts_dir = python.parent
    venv_dir = scripts_dir.parent
    if (venv_dir / "pyvenv.cfg").is_file() or scripts_dir.name.lower() in ("scripts", "bin"):
        env["VIRTUAL_ENV"] = str(venv_dir)
        path_pre = str(scripts_dir)
        old = env.get("PATH", "")
        if path_pre not in old.split(os.pathsep):
            env["PATH"] = path_pre + os.pathsep + old
        env.pop("PYTHONHOME", None)
    return env


def make_nebula_icon_image(size: int = 64):
    from PIL import Image, ImageDraw

    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    cx = cy = size / 2
    for r_frac, alpha in ((0.98, 25), (0.85, 40), (0.70, 55), (0.55, 80)):
        r = size * r_frac / 2
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(34, 211, 238, alpha))
    r = size * 0.38
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(8, 12, 24, 255))
    r1, r0 = size * 0.32, size * 0.22
    draw.ellipse([cx - r1, cy - r1, cx + r1, cy + r1], fill=(8, 145, 178, 255))
    draw.ellipse([cx - r0, cy - r0, cx + r0, cy + r0], fill=(12, 18, 32, 255))
    r = size * 0.14
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(34, 211, 238, 255))
    r = size * 0.06
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(240, 253, 255, 230))
    return img


def load_pil_icon(size: int = 64):
    if not HAS_TRAY:
        return None
    for p in (
        resource_path("nebula_icon.ico"),
        resource_path("favicon-32x32.png"),
        resource_path("nebula_icon_64.png"),
    ):
        if p.is_file():
            try:
                im = Image.open(p).convert("RGBA")
                if hasattr(im, "n_frames") and im.n_frames > 1:
                    best, best_diff = None, 10**9
                    for i in range(im.n_frames):
                        im.seek(i)
                        frame = im.copy().convert("RGBA")
                        d = abs(frame.size[0] - size)
                        if d < best_diff:
                            best_diff, best = d, frame
                    if best is not None:
                        return best.resize((size, size), Image.LANCZOS)
                return im.resize((size, size), Image.LANCZOS)
            except Exception:
                pass
    return make_nebula_icon_image(size)


def strip_ansi(text: str) -> str:
    return _ANSI_RE.sub("", text)


def tag_for_text(text: str) -> str:
    low = text.lower()
    if any(k in low for k in ("error", "exception", "traceback", "failed", "fatal")):
        return "error"
    if any(k in low for k in ("warning", "warn")):
        return "warn"
    if any(
        k in low
        for k in ("running on", "local url", "startup complete", "ready", "loaded")
    ):
        return "success"
    if "http://" in low or "https://" in low:
        return "accent"
    if any(
        k in low
        for k in ("it/s", "s/it", "%|", "sampling", "steps:", "step ", "progress", "generating")
    ):
        return "progress"
    return "info"


def parse_progress(text: str) -> Optional[dict]:
    """Extract pct / steps / rate / elapsed from a tqdm or Forge progress line."""
    clean = strip_ansi(text).strip()
    if not clean:
        return None
    # Require tqdm-style markers so normal log lines / args never match
    if "%" not in clean or ("|" not in clean and "[" not in clean):
        return None
    m = _PROGRESS_RE.search(clean)
    if m:
        pct = float(m.group("pct"))
        cur = int(m.group("cur"))
        total = int(m.group("total"))
        rate = m.group("rate")
        unit = m.group("unit") or "it/s"
        elapsed = m.group("elapsed")
        remaining = m.group("remaining")
        rate_val = None
        if rate and rate != "?":
            try:
                rate_val = float(rate)
            except ValueError:
                rate_val = None
        info = {
            "pct": pct,
            "cur": cur,
            "total": total,
            "rate": rate_val,
            "unit": unit.lower() if rate_val is not None else None,
            "elapsed": None if (not elapsed or elapsed == "?") else elapsed,
            "remaining": None if (not remaining or remaining == "?") else remaining,
            "raw": clean,
        }
        return info
    sm = _STEP_RE.search(clean)
    rm = _RATE_RE.search(clean)
    em = _ELAPSED_RE.search(clean)
    if sm:
        cur, total = int(sm.group("cur")), int(sm.group("total"))
        pct = (cur / total * 100.0) if total else 0.0
        info = {
            "pct": pct,
            "cur": cur,
            "total": total,
            "rate": None,
            "unit": None,
            "elapsed": em.group("elapsed") if em else None,
            "remaining": None,
            "raw": clean,
        }
        if rm:
            info["rate"] = float(rm.group("rate"))
            info["unit"] = rm.group("unit").lower()
        return info
    return None


# ---------------------------------------------------------------------------
# Custom widgets
# ---------------------------------------------------------------------------
class AccentFrame(tk.Frame):
    def __init__(self, master, **kw):
        bg = kw.pop("bg", NB["panel"])
        super().__init__(master, bg=bg, highlightthickness=0, **kw)
        self._accent = tk.Frame(self, bg=NB["accent"], height=2)
        self._accent.pack(side="top", fill="x")
        self.body = tk.Frame(self, bg=bg)
        self.body.pack(side="top", fill="both", expand=True)


class NebulaCheck(tk.Frame):
    def __init__(self, master, text: str, variable: tk.BooleanVar, command=None, **kw):
        super().__init__(master, bg=kw.get("bg", NB["bg"]), highlightthickness=0)
        self.variable = variable
        self._command = command
        self._box = tk.Canvas(
            self, width=16, height=16, bg=NB["bg"], highlightthickness=0, bd=0, cursor="hand2"
        )
        self._box.pack(side="left", padx=(0, 6))
        self._label = tk.Label(
            self, text=text, bg=NB["bg"], fg=NB["text_muted"], font=("Segoe UI", 9), cursor="hand2"
        )
        self._label.pack(side="left")
        self._box.bind("<Button-1>", self._toggle)
        self._label.bind("<Button-1>", self._toggle)
        self.variable.trace_add("write", lambda *_: self._draw())
        self._draw()

    def _toggle(self, _event=None):
        self.variable.set(not self.variable.get())
        if self._command:
            self._command()

    def _draw(self):
        self._box.delete("all")
        on = self.variable.get()
        if on:
            self._box.create_rectangle(
                1, 1, 15, 15, outline=NB["accent"], width=1, fill=NB["accent_soft"]
            )
            self._box.create_line(
                4, 8, 7, 12, 12, 4, fill=NB["accent"], width=2, capstyle="round", joinstyle="round"
            )
            self._label.configure(fg=NB["text"])
        else:
            self._box.create_rectangle(
                1, 1, 15, 15, outline=NB["border_str"], width=1, fill=NB["elevated"]
            )
            self._label.configure(fg=NB["text_muted"])


class NebulaButton(tk.Frame):
    def __init__(
        self, master, text: str, command=None, variant: str = "normal", state: str = "normal", **kw
    ):
        super().__init__(master, bg=NB["bg"], highlightthickness=0)
        self.command = command
        self.variant = variant
        self._state = state
        self._colors = self._palette(variant)
        self.btn = tk.Label(
            self,
            text=text,
            font=("Segoe UI Semibold", 9) if variant == "primary" else ("Segoe UI", 9),
            padx=14,
            pady=7,
            cursor="hand2",
            bg=self._colors["bg"],
            fg=self._colors["fg"],
        )
        self.btn.pack()
        self.btn.bind("<Enter>", self._enter)
        self.btn.bind("<Leave>", self._leave)
        self.btn.bind("<Button-1>", self._click)
        self._apply_state()

    @staticmethod
    def _palette(variant: str):
        if variant == "primary":
            return {
                "bg": NB["btn_primary"],
                "fg": "#f0fdff",
                "hover": NB["btn_pri_hov"],
                "dis_bg": NB["accent_soft"],
                "dis_fg": NB["text_dim"],
            }
        if variant == "danger":
            return {
                "bg": NB["danger_bg"],
                "fg": NB["danger"],
                "hover": NB["danger_hov"],
                "dis_bg": NB["elevated"],
                "dis_fg": NB["text_dim"],
            }
        return {
            "bg": NB["btn"],
            "fg": NB["text"],
            "hover": NB["btn_hover"],
            "dis_bg": NB["elevated"],
            "dis_fg": NB["text_dim"],
        }

    def _enter(self, _e=None):
        if self._state == "normal":
            self.btn.configure(bg=self._colors["hover"])

    def _leave(self, _e=None):
        if self._state == "normal":
            self.btn.configure(bg=self._colors["bg"])

    def _click(self, _e=None):
        if self._state == "normal" and self.command:
            self.command()

    def configure(self, **kw):  # noqa: A003
        if "state" in kw:
            self._state = kw.pop("state")
            self._apply_state()
        if "text" in kw:
            self.btn.configure(text=kw.pop("text"))
        if kw:
            super().configure(**kw)

    def _apply_state(self):
        if self._state == "disabled":
            self.btn.configure(bg=self._colors["dis_bg"], fg=self._colors["dis_fg"], cursor="arrow")
        else:
            self.btn.configure(bg=self._colors["bg"], fg=self._colors["fg"], cursor="hand2")


class NebulaEntry(tk.Frame):
    def __init__(self, master, textvariable: tk.StringVar, **kw):
        super().__init__(master, bg=NB["border"], highlightthickness=0, padx=1, pady=1)
        self._border_idle = NB["border"]
        self._border_focus = NB["accent"]
        self.inner = tk.Frame(self, bg=NB["elevated"], highlightthickness=0)
        self.inner.pack(fill="both", expand=True)
        self.entry = tk.Entry(
            self.inner,
            textvariable=textvariable,
            bg=NB["elevated"],
            fg=NB["text"],
            insertbackground=NB["accent"],
            relief="flat",
            font=("Segoe UI", 10),
            highlightthickness=0,
            bd=0,
        )
        self.entry.pack(fill="both", expand=True, padx=8, pady=6)
        self.entry.bind("<FocusIn>", self._on_focus_in)
        self.entry.bind("<FocusOut>", self._on_focus_out)

    def _on_focus_in(self, _event=None):
        self.configure(bg=self._border_focus)

    def _on_focus_out(self, _event=None):
        self.configure(bg=self._border_idle)

    def clear_focus_style(self):
        """Force unfocused border (used when focus moves to non-entry widgets)."""
        self.configure(bg=self._border_idle)


class ProgressPanel(tk.Frame):
    """Status + generation progress for minimized-console mode."""

    BAR_H = 18
    # phases: idle | starting | ready | generating | complete | stopped
    PHASE_IDLE = "idle"
    PHASE_STARTING = "starting"
    PHASE_READY = "ready"
    PHASE_GENERATING = "generating"
    PHASE_COMPLETE = "complete"
    PHASE_STOPPED = "stopped"

    def __init__(self, master, **kw):
        super().__init__(master, bg=NB["void"], highlightthickness=0, **kw)
        self._pct = 0.0
        self._cur = 0
        self._total = 0
        self._rate = None
        self._unit = "it/s"
        self._elapsed = None
        self._remaining = None
        self._active = False
        self._phase = self.PHASE_IDLE
        self._bar_w = 440
        # Wall-clock timing (same idea as Forge modules.timer.Timer)
        self._gen_t0: float | None = None
        self._forge_time_taken: float | None = None  # from "Time taken: X.Xs"

        self.inner = tk.Frame(self, bg=NB["void"])
        self.inner.place(relx=0.5, rely=0.5, anchor="center")

        self.title = tk.Label(
            self.inner,
            text="Waiting…",
            bg=NB["void"],
            fg=NB["text_muted"],
            font=("Segoe UI Semibold", 13),
            width=36,  # fixed so phase changes don't reflow
            anchor="center",
        )
        self.title.pack(pady=(0, 8))

        self.subtitle = tk.Label(
            self.inner,
            text="",
            bg=NB["void"],
            fg=NB["text_dim"],
            font=("Consolas", 9) if sys.platform == "win32" else ("monospace", 9),
            height=1,
            width=36,  # fixed width — spin frames are padded to match
            anchor="center",
        )
        self.subtitle.pack(pady=(0, 16))

        # Progress chrome (hidden until generating)
        self.progress_chrome = tk.Frame(self.inner, bg=NB["void"])

        self.bar_outer = tk.Frame(self.progress_chrome, bg=NB["border_str"], padx=1, pady=1)
        self.bar_outer.pack(fill="x", padx=4)
        self.track = tk.Canvas(
            self.bar_outer,
            width=self._bar_w,
            height=self.BAR_H,
            bg=NB["track"],
            highlightthickness=0,
            bd=0,
        )
        self.track.pack()
        self._fill_dim = self.track.create_rectangle(0, 0, 0, self.BAR_H, fill=NB["accent_dim"], width=0)
        self._fill_main = self.track.create_rectangle(0, 0, 0, self.BAR_H, fill=NB["accent"], width=0)
        self._fill_hi = self.track.create_rectangle(0, 0, 0, 5, fill="#5eead4", width=0)

        # Evenly spaced stat columns under the bar
        stats = tk.Frame(self.progress_chrome, bg=NB["void"])
        stats.pack(fill="x", pady=(18, 4), padx=4)

        _stat_specs = (
            ("PROGRESS", "pct_lbl", NB["accent"]),
            ("STEPS", "steps_lbl", NB["text"]),
            ("SPEED", "rate_lbl", NB["text"]),
            ("TIME", "time_lbl", NB["text"]),
        )
        for col_i, (label, value_attr, color) in enumerate(_stat_specs):
            stats.grid_columnconfigure(col_i, weight=1, uniform="stats")
            cell = tk.Frame(stats, bg=NB["void"])
            cell.grid(row=0, column=col_i, sticky="nsew", padx=6, pady=2)
            tk.Label(
                cell, text=label, bg=NB["void"], fg=NB["text_dim"], font=("Segoe UI", 8)
            ).pack(anchor="center")
            lbl = tk.Label(
                cell,
                text="—",
                bg=NB["void"],
                fg=color,
                font=("Segoe UI Semibold", 12),
                anchor="center",
                justify="center",
            )
            lbl.pack(anchor="center", pady=(4, 0))
            setattr(self, value_attr, lbl)

        # Spinner-ish dots for starting phase (simple animated label via after)
        self._spin_job = None
        self._spin_i = 0

        self.bind("<Configure>", self._on_resize)
        self.set_phase(self.PHASE_IDLE)

    def _on_resize(self, event):
        w = max(300, min(560, event.width - 100))
        self._bar_w = w
        self.track.configure(width=w)
        self._redraw_bar()

    def _redraw_bar(self):
        import math
        w = self._bar_w
        h = self.BAR_H
        frac = max(0.0, min(1.0, self._pct / 100.0))
        # ceil so 100% covers the full track with no gap
        fill = w if frac >= 1.0 else (0 if frac <= 0 else max(1, int(math.ceil(w * frac))))
        if fill <= 0:
            for item in (self._fill_dim, self._fill_main, self._fill_hi):
                self.track.coords(item, 0, 0, 0, 0)
            return
        # dim underlayer never extends past the fill (avoids a tail past 100%)
        self.track.coords(self._fill_dim, 0, 0, fill, h)
        self.track.coords(self._fill_main, 0, 0, fill, h)
        self.track.coords(self._fill_hi, 0, 0, fill, max(3, h // 4))

    def _stop_spin(self):
        if self._spin_job is not None:
            try:
                self.after_cancel(self._spin_job)
            except Exception:
                pass
            self._spin_job = None

    # Fixed-width frames so "..." animation never shifts layout
    _SPIN_FRAMES = (
        "Loading models and extensions   ",
        "Loading models and extensions.  ",
        "Loading models and extensions.. ",
        "Loading models and extensions...",
    )

    def _spin_tick(self):
        if self._phase != self.PHASE_STARTING:
            self._stop_spin()
            return
        frame = self._SPIN_FRAMES[self._spin_i % len(self._SPIN_FRAMES)]
        self.subtitle.configure(text=frame)
        self._spin_i += 1
        self._spin_job = self.after(450, self._spin_tick)

    def set_phase(self, phase: str, detail: str = ""):
        self._phase = phase
        self._stop_spin()
        self.progress_chrome.pack_forget()

        if phase == self.PHASE_STARTING:
            self._active = False
            self.title.configure(text="Starting Forge…", fg=NB["accent"])
            self.subtitle.configure(text=self._SPIN_FRAMES[0])
            self._gen_t0 = None
            self._forge_time_taken = None
            self._spin_i = 0
            self._spin_job = self.after(450, self._spin_tick)

        elif phase == self.PHASE_READY:
            self._active = False
            self.title.configure(text="Forge Ready", fg=NB["success"])
            self.subtitle.configure(text=detail or "Waiting for a generation")
            self._gen_t0 = None
            self._forge_time_taken = None

        elif phase == self.PHASE_GENERATING:
            self._active = True
            self.title.configure(text="Generating…", fg=NB["accent"])
            self.subtitle.configure(text=detail or "")
            self.progress_chrome.pack()

        elif phase == self.PHASE_COMPLETE:
            self._active = True
            self.title.configure(text="Generation complete", fg=NB["success"])
            self.subtitle.configure(text=detail or "")
            self.progress_chrome.pack()

        elif phase == self.PHASE_STOPPED:
            self._active = False
            self.title.configure(text="Stopped", fg=NB["text_muted"])
            self.subtitle.configure(text=detail or "")
            self._pct = 0
            self._gen_t0 = None
            self._forge_time_taken = None
            self._redraw_bar()

        else:  # idle
            self._active = False
            self.title.configure(text="Waiting…", fg=NB["text_muted"])
            self.subtitle.configure(text=detail or "Start Forge to begin")
            self._pct = 0
            self._gen_t0 = None
            self._forge_time_taken = None
            self._redraw_bar()

    def update_progress(self, info: dict):
        new_pct = float(info.get("pct") or 0)
        new_cur = int(info.get("cur") or 0)
        new_total = int(info.get("total") or 0)

        # New generation? Reset wall-clock so time never accumulates across runs
        is_new_gen = (
            self._gen_t0 is None
            or self._phase in (self.PHASE_READY, self.PHASE_COMPLETE, self.PHASE_IDLE, self.PHASE_STARTING)
            or (self._total and new_total and new_total != self._total)
            or (self._cur is not None and new_cur < self._cur and new_pct < 100)
        )
        if is_new_gen and new_pct < 100:
            self._gen_t0 = time.time()
            self._forge_time_taken = None

        if self._phase not in (self.PHASE_GENERATING, self.PHASE_COMPLETE):
            self.set_phase(self.PHASE_GENERATING)

        self._pct = new_pct
        self._cur = new_cur
        self._total = new_total
        self._rate = info.get("rate")
        self._unit = info.get("unit") or "it/s"
        self._elapsed = info.get("elapsed")
        self._remaining = info.get("remaining")

        if self._gen_t0 is None:
            self._gen_t0 = time.time()
            self._forge_time_taken = None

        done = self._pct >= 100 or (self._total and self._cur >= self._total)
        if done:
            if self._phase != self.PHASE_COMPLETE:
                self.set_phase(self.PHASE_COMPLETE)
        else:
            if self._phase != self.PHASE_GENERATING:
                self.set_phase(self.PHASE_GENERATING)
            else:
                self.title.configure(text="Generating…", fg=NB["accent"])

        self.pct_lbl.configure(text=f"{self._pct:.0f}%")
        self.steps_lbl.configure(text=f"{self._cur} / {self._total}")
        if self._rate is not None:
            self.rate_lbl.configure(text=f"{self._rate:.2f} {self._unit}")
        else:
            self.rate_lbl.configure(text=f"— {self._unit}")

        # Prefer Forge's official Time taken; else this generation's wall-clock only
        if self._forge_time_taken is not None:
            secs = self._forge_time_taken
        elif self._gen_t0 is not None:
            secs = max(0.0, time.time() - self._gen_t0)
        else:
            secs = _parse_time_to_seconds(self._elapsed)

        self.time_lbl.configure(text=format_elapsed(secs))
        if done:
            self.subtitle.configure(text="")

        self._redraw_bar()

    def reset_idle(self, message: str = "Waiting…"):
        # Back-compat shim used by older call sites
        low = message.lower()
        if "start" in low or "running" in low or "loading" in low:
            self.set_phase(self.PHASE_STARTING)
        elif "stop" in low:
            self.set_phase(self.PHASE_STOPPED)
        elif "ready" in low:
            self.set_phase(self.PHASE_READY)
        else:
            self.set_phase(self.PHASE_IDLE, message)


# ---------------------------------------------------------------------------
# Main app
# ---------------------------------------------------------------------------
class NebulaLauncher(tk.Tk):
    def __init__(self):
        super().__init__()
        self.cfg = load_config()
        self.process: Optional[subprocess.Popen] = None
        self._stop_reader = threading.Event()
        self._line_queue: queue.Queue = queue.Queue()
        self._tray_icon = None
        self._is_running = False
        self._poll_job = None
        self._progress_line_active = False
        self._auto_started = False

        self.title("Nebula · Forge Neo Launcher")
        self.geometry(self.cfg.get("window_geometry", "980x700"))
        self.minsize(760, 520)
        self.configure(bg=NB["bg"])
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        self._set_window_icon()
        self._apply_dark_titlebar()  # native Windows title bar dark mode
        self._build_ui()
        self._apply_console_mode()
        self._update_status("Ready", NB["text_muted"])
        self.bind_all("<Button-1>", self._on_global_click, add="+")
        self.after(150, self._validate_root)
        self.after(40, self._drain_queue)
        self.after(200, self._apply_dark_titlebar)
        self.after(500, self._maybe_auto_start)

    def _apply_dark_titlebar(self):
        """Make the OS title bar match the Nebula dark theme (Windows 10/11)."""
        if sys.platform != "win32":
            return
        try:
            self.update_idletasks()
            hwnd = self.winfo_id()
            # On Tk, the real toplevel HWND is the parent of the client window
            get_parent = ctypes.windll.user32.GetParent
            toplevel = get_parent(hwnd) or hwnd

            DWMWA_USE_IMMERSIVE_DARK_MODE = 20
            # Some builds use attribute 19
            value = ctypes.c_int(1)
            dwm = ctypes.windll.dwmapi
            for attr in (20, 19):
                try:
                    dwm.DwmSetWindowAttribute(
                        toplevel, attr, ctypes.byref(value), ctypes.sizeof(value)
                    )
                except Exception:
                    pass

            # Caption / border colors (Win 11 22000+)
            # DWMWA_CAPTION_COLOR = 35, DWMWA_BORDER_COLOR = 34
            # COLORREF is 0x00BBGGRR
            def _bgr(hex_color: str) -> int:
                h = hex_color.lstrip("#")
                r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
                return r | (g << 8) | (b << 16)

            caption = ctypes.c_int(_bgr(NB["panel"]))
            border = ctypes.c_int(_bgr(NB["border_str"]))
            textc = ctypes.c_int(_bgr(NB["text"]))
            for attr, val in ((35, caption), (34, border), (36, textc)):
                try:
                    dwm.DwmSetWindowAttribute(
                        toplevel, attr, ctypes.byref(val), ctypes.sizeof(val)
                    )
                except Exception:
                    pass
        except Exception:
            pass

    def _style_nebula_scrollbar(self):
        """Theme the vertical scrollbar to Nebula colors."""
        style = ttk.Style(self)
        try:
            # clam allows background/trough/arrow coloring on most platforms
            if "clam" in style.theme_names():
                style.theme_use("clam")
        except Exception:
            pass
        style.configure(
            "Nebula.Vertical.TScrollbar",
            troughcolor=NB["void"],
            background=NB["border_str"],
            darkcolor=NB["border"],
            lightcolor=NB["border_str"],
            bordercolor=NB["void"],
            arrowcolor=NB["accent"],
            gripcount=0,
        )
        style.map(
            "Nebula.Vertical.TScrollbar",
            background=[
                ("active", NB["accent_dim"]),
                ("pressed", NB["accent"]),
                ("!disabled", NB["border_str"]),
            ],
            arrowcolor=[
                ("active", NB["accent"]),
                ("pressed", "#f0fdff"),
                ("!disabled", NB["accent"]),
            ],
        )

    def _set_window_icon(self):
        ico = resource_path("nebula_icon.ico")
        try:
            if sys.platform == "win32" and ico.is_file():
                self.iconbitmap(default=str(ico))
                self.iconbitmap(str(ico))
        except Exception:
            pass
        try:
            png = resource_path("favicon-32x32.png")
            if not png.is_file():
                png = resource_path("nebula_icon_64.png")
            if png.is_file():
                self._tk_icon = tk.PhotoImage(file=str(png))
                self.iconphoto(True, self._tk_icon)
        except Exception:
            pass

    def _build_ui(self):
        header = tk.Frame(self, bg=NB["bg"])
        header.pack(fill="x", padx=20, pady=(12, 2))
        tk.Label(
            header,
            text="Deep-space console wrapper  ·  replaces webui-user.bat",
            bg=NB["bg"],
            fg=NB["text_dim"],
            font=("Segoe UI", 8),
        ).pack(anchor="w")

        # Path
        path_card = AccentFrame(self, bg=NB["panel"])
        path_card.pack(fill="x", padx=20, pady=(14, 6))
        path_body = path_card.body
        path_body.configure(padx=12, pady=10)
        tk.Label(
            path_body, text="FORGE NEO FOLDER", bg=NB["panel"], fg=NB["text_dim"], font=("Segoe UI", 8)
        ).pack(anchor="w")
        path_row = tk.Frame(path_body, bg=NB["panel"])
        path_row.pack(fill="x", pady=(4, 0))
        self.root_var = tk.StringVar(value=self.cfg["forge_root"])
        NebulaEntry(path_row, self.root_var).pack(side="left", fill="x", expand=True)
        NebulaButton(path_row, "Browse…", command=self._browse_root).pack(side="left", padx=(8, 0))

        # Args
        args_card = AccentFrame(self, bg=NB["panel"])
        args_card.pack(fill="x", padx=20, pady=(6, 6))
        args_body = args_card.body
        args_body.configure(padx=12, pady=10)
        args_hdr = tk.Frame(args_body, bg=NB["panel"])
        args_hdr.pack(fill="x")
        tk.Label(
            args_hdr, text="COMMANDLINE_ARGS", bg=NB["panel"], fg=NB["text_dim"], font=("Segoe UI", 8)
        ).pack(side="left")
        tk.Label(
            args_hdr, text="  same as webui-user.bat", bg=NB["panel"], fg=NB["text_dim"], font=("Segoe UI", 8)
        ).pack(side="left")
        self.args_var = tk.StringVar(value=self.cfg["commandline_args"])
        NebulaEntry(args_body, self.args_var).pack(fill="x", pady=(4, 0))

        # Controls: checks left, buttons right
        ctrl = tk.Frame(self, bg=NB["bg"])
        ctrl.pack(fill="x", padx=20, pady=(10, 6))

        left = tk.Frame(ctrl, bg=NB["bg"])
        left.pack(side="left", fill="y")

        self.start_on_launch_var = tk.BooleanVar(value=self.cfg.get("start_on_launch", False))
        NebulaCheck(left, "Start Forge on launch", self.start_on_launch_var).pack(
            side="left", padx=(0, 14)
        )

        self.tray_on_start_var = tk.BooleanVar(
            value=self.cfg.get("minimize_to_tray_on_start", False)
        )
        NebulaCheck(left, "Minimize to tray on start", self.tray_on_start_var).pack(
            side="left", padx=(0, 14)
        )

        self.minimize_console_var = tk.BooleanVar(value=self.cfg.get("minimize_console", False))
        NebulaCheck(
            left, "Minimize console", self.minimize_console_var, command=self._on_console_mode_toggle
        ).pack(side="left")

        right = tk.Frame(ctrl, bg=NB["bg"])
        right.pack(side="right")
        self.start_btn = NebulaButton(right, "▶  Start", command=self._start, variant="primary")
        self.start_btn.pack(side="left", padx=(0, 6))
        self.stop_btn = NebulaButton(
            right, "■  Stop", command=self._stop, variant="danger", state="disabled"
        )
        self.stop_btn.pack(side="left", padx=(0, 6))
        self.restart_btn = NebulaButton(right, "↻  Restart", command=self._restart, state="disabled")
        self.restart_btn.pack(side="left", padx=(0, 6))
        NebulaButton(right, "🌐  Open UI", command=self._open_browser).pack(side="left", padx=(0, 6))
        self.tray_btn = NebulaButton(right, "⬇  Tray", command=self._minimize_to_tray)
        self.tray_btn.pack(side="left")
        if not HAS_TRAY:
            self.tray_btn.configure(state="disabled")

        # Console / progress card
        self.console_card = AccentFrame(self, bg=NB["elevated"])
        self.console_card.pack(fill="both", expand=True, padx=20, pady=(8, 8))
        cbody = self.console_card.body
        cbody.configure(bg=NB["elevated"])

        ch = tk.Frame(cbody, bg=NB["elevated"])
        ch.pack(fill="x", padx=10, pady=(8, 2))
        self.console_title = tk.Label(
            ch, text="CONSOLE", bg=NB["elevated"], fg=NB["text_dim"], font=("Segoe UI", 8)
        )
        self.console_title.pack(side="left")
        self.console_subtitle = tk.Label(
            ch, text="  ·  Forge Neo output", bg=NB["elevated"], fg=NB["text_dim"], font=("Segoe UI", 8)
        )
        self.console_subtitle.pack(side="left")

        # Stack: text console OR progress panel
        self.view_stack = tk.Frame(cbody, bg=NB["elevated"])
        self.view_stack.pack(fill="both", expand=True, padx=8, pady=(2, 8))

        # Console text + Nebula-themed scrollbar
        console_wrap = tk.Frame(self.view_stack, bg=NB["void"], highlightthickness=1,
                                highlightbackground=NB["border"], highlightcolor=NB["accent"])
        self._console_wrap = console_wrap
        self.console = tk.Text(
            console_wrap,
            wrap="char",
            font=("Cascadia Code", 9) if sys.platform == "win32" else ("Consolas", 9),
            bg=NB["void"],
            fg=NB["text"],
            insertbackground=NB["accent"],
            selectbackground=NB["accent_dim"],
            selectforeground="#f0fdff",
            relief="flat",
            borderwidth=0,
            highlightthickness=0,
            padx=12,
            pady=10,
        )
        self._style_nebula_scrollbar()
        self.console_scroll = ttk.Scrollbar(
            console_wrap,
            orient="vertical",
            command=self.console.yview,
            style="Nebula.Vertical.TScrollbar",
        )
        self.console.configure(yscrollcommand=self.console_scroll.set)
        self.console_scroll.pack(side="right", fill="y")
        self.console.pack(side="left", fill="both", expand=True)
        self.console.configure(state="disabled")
        for tag, color in (
            ("info", NB["text"]),
            ("accent", NB["accent"]),
            ("success", NB["success"]),
            ("warn", NB["warning"]),
            ("error", NB["danger"]),
            ("dim", NB["text_dim"]),
            ("progress", NB["accent"]),
        ):
            self.console.tag_configure(tag, foreground=color)

        self.progress_panel = ProgressPanel(self.view_stack)

        # Status (no visible bar — values kept for internal logic)
        self.status_var = tk.StringVar(value="Ready")
        self.pid_var = tk.StringVar(value="")

    # ------------------------------------------------------------------ console mode
    def _on_console_mode_toggle(self):
        self._apply_console_mode()
        self._persist()

    def _apply_console_mode(self):
        minimized = self.minimize_console_var.get()
        if hasattr(self, "_console_wrap"):
            self._console_wrap.pack_forget()
        else:
            self.console.pack_forget()
        self.progress_panel.pack_forget()
        if minimized:
            self.console_title.configure(text="PROGRESS")
            self.console_subtitle.configure(text="  ·  generation status")
            self.progress_panel.pack(fill="both", expand=True)
            # Keep current phase if already in a meaningful state
            if self.progress_panel._phase in (
                ProgressPanel.PHASE_IDLE,
                ProgressPanel.PHASE_STOPPED,
            ):
                if self._is_running:
                    self.progress_panel.set_phase(ProgressPanel.PHASE_STARTING)
                else:
                    self.progress_panel.set_phase(ProgressPanel.PHASE_IDLE)
        else:
            self.console_title.configure(text="CONSOLE")
            self.console_subtitle.configure(text="  ·  Forge Neo output")
            if hasattr(self, "_console_wrap"):
                self._console_wrap.pack(fill="both", expand=True)
            else:
                self.console.pack(fill="both", expand=True)

    # ------------------------------------------------------------------ console write
    def _console_append(self, text: str, tag: str = "info"):
        self.console.configure(state="normal")
        self.console.insert("end", text, tag)
        self.console.see("end")
        self.console.configure(state="disabled")

    def _console_overwrite_line(self, text: str, tag: str = "progress"):
        self.console.configure(state="normal")
        self.console.delete("end-1l linestart", "end-1c")
        self.console.insert("end", text, tag)
        self.console.see("end")
        self.console.configure(state="disabled")
        self._progress_line_active = True

    def _console_newline(self):
        self.console.configure(state="normal")
        content = self.console.get("end-2c", "end-1c")
        if content != "\n":
            self.console.insert("end", "\n")
        self.console.see("end")
        self.console.configure(state="disabled")
        self._progress_line_active = False

    def _log(self, text: str, tag: str = "info"):
        self.console.configure(state="normal")
        if self._progress_line_active:
            self.console.insert("end", "\n")
            self._progress_line_active = False
        self.console.insert("end", text if text.endswith("\n") else text + "\n", tag)
        self.console.see("end")
        self.console.configure(state="disabled")

    def _clear_console(self):
        self.console.configure(state="normal")
        self.console.delete("1.0", "end")
        self.console.configure(state="disabled")
        self._progress_line_active = False
        if self._is_running:
            # Don't wipe a live generation; only reset if idle/starting
            if self.progress_panel._phase in (
                ProgressPanel.PHASE_IDLE,
                ProgressPanel.PHASE_STOPPED,
                ProgressPanel.PHASE_READY,
            ):
                self.progress_panel.set_phase(ProgressPanel.PHASE_READY)
        else:
            self.progress_panel.set_phase(ProgressPanel.PHASE_IDLE)

    def _on_global_click(self, event):
        """Clicking outside an Entry removes focus so the border returns to idle."""
        w = event.widget
        try:
            if isinstance(w, tk.Entry):
                return
            # Clicks inside an Entry's child/frame still count as entry focus area
            parent = getattr(w, "master", None)
            for _ in range(5):
                if parent is None:
                    break
                if isinstance(parent, NebulaEntry) or isinstance(parent, tk.Entry):
                    return
                parent = getattr(parent, "master", None)
        except Exception:
            pass
        # Move focus off the Entry → FocusOut → idle border
        try:
            self.focus_set()
        except Exception:
            pass
        for child in self.winfo_children():
            self._reset_entry_borders(child)

    def _reset_entry_borders(self, widget):
        if isinstance(widget, NebulaEntry):
            widget.clear_focus_style()
        try:
            for c in widget.winfo_children():
                self._reset_entry_borders(c)
        except Exception:
            pass

    def _update_status(self, text: str, color: str = NB["text_muted"]):
        # Status bar removed; keep var for any internal callers
        try:
            self.status_var.set(text)
        except Exception:
            pass

    def _sync_status_from_phase(self):
        """Keep the bottom status bar aligned with the real runtime phase."""
        if not self._is_running:
            self._update_status("Ready", NB["text_muted"])
            return
        phase = self.progress_panel._phase
        if phase == ProgressPanel.PHASE_STARTING:
            self._update_status("Starting Forge…", NB["accent"])
        elif phase == ProgressPanel.PHASE_READY:
            self._update_status("Forge Ready", NB["success"])
        elif phase == ProgressPanel.PHASE_GENERATING:
            self._update_status("Generating…", NB["accent"])
        elif phase == ProgressPanel.PHASE_COMPLETE:
            taken = self.progress_panel._forge_time_taken
            if taken is not None:
                self._update_status(f"Complete  ·  {format_elapsed(taken)}", NB["success"])
            else:
                self._update_status("Generation complete", NB["success"])
        elif phase == ProgressPanel.PHASE_STOPPED:
            self._update_status("Stopped", NB["text_muted"])
        else:
            self._update_status("Running…", NB["accent"])

    def _handle_log_line(self, text: str):
        """Update minimized-console phase + progress from any log line."""
        # Official Forge duration (modules.timer → "Time taken: 3.5 sec.")
        taken = parse_time_taken(text)
        if taken is not None:
            # Official Gradio/Forge figure (from Gradio HTML via inline bootstrap)
            self.progress_panel._forge_time_taken = taken
            try:
                self.progress_panel.time_lbl.configure(text=format_elapsed(taken))
            except Exception:
                pass
            if self.progress_panel._phase in (
                ProgressPanel.PHASE_GENERATING,
                ProgressPanel.PHASE_COMPLETE,
                ProgressPanel.PHASE_READY,
            ):
                self.progress_panel.set_phase(ProgressPanel.PHASE_COMPLETE)
            self._update_status(f"Complete  ·  {format_elapsed(taken)}", NB["success"])

        info = parse_progress(text)
        if info:
            self.progress_panel.update_progress(info)
            done = float(info.get("pct") or 0) >= 100 or (
                info.get("total") and info.get("cur") >= info.get("total")
            )
            if done:
                taken = self.progress_panel._forge_time_taken
                if taken is not None:
                    self._update_status(f"Complete  ·  {format_elapsed(taken)}", NB["success"])
                else:
                    self._update_status("Generation complete", NB["success"])
            else:
                rate = ""
                if info.get("rate") is not None:
                    rate = f"  ·  {info['rate']:.2f} {info.get('unit') or 'it/s'}"
                self._update_status(
                    f"Generating  {info['cur']}/{info['total']}  ({info['pct']:.0f}%){rate}",
                    NB["accent"],
                )
            return

        low = text.lower()
        # Forge finished loading / server is up
        ready_markers = (
            "running on local url",
            "running on public url",
            "startup time:",
            "startup complete",
            "model loaded",
            "application startup complete",
        )
        if any(m in low for m in ready_markers):
            # Only flip to ready if we were starting (don't interrupt generation)
            if self.progress_panel._phase in (
                ProgressPanel.PHASE_STARTING,
                ProgressPanel.PHASE_IDLE,
            ):
                self.progress_panel.set_phase(ProgressPanel.PHASE_READY)
                self._update_status("Forge Ready", NB["success"])
            return

        # Generation job is about to start (before sampling) — start timer like
        # Forge's wrap_gradio_call_no_job which uses time.perf_counter() around the whole call
        job_start_markers = (
            "starting generation",
            "txt2img",
            "img2img",
            "loading weights",
            "begin to load",
            "sampling:",
            "  0%",  # very early progress
        )
        # Only arm timer once per run, before progress ticks
        if self.progress_panel._phase in (
            ProgressPanel.PHASE_READY,
            ProgressPanel.PHASE_COMPLETE,
            ProgressPanel.PHASE_IDLE,
        ):
            if any(m in low for m in ("sampling", "steps:", "total progress")):
                if self.progress_panel._gen_t0 is None or self.progress_panel._phase != ProgressPanel.PHASE_GENERATING:
                    self.progress_panel._gen_t0 = time.time()
                    self.progress_panel._forge_time_taken = None
                    self.progress_panel.set_phase(ProgressPanel.PHASE_GENERATING)
                    self._update_status("Generating…", NB["accent"])

    def _drain_queue(self):
        try:
            while True:
                item = self._line_queue.get_nowait()
                kind = item[0]
                if kind == "write":
                    text = item[1]
                    self._handle_log_line(text)
                    tag = tag_for_text(text)
                    if self._progress_line_active and not text.startswith("\n"):
                        self._console_append(text, tag if tag != "info" else "progress")
                    else:
                        if self._progress_line_active and text.startswith("\n"):
                            self._progress_line_active = False
                        self._console_append(text, tag)
                elif kind == "cr":
                    text = item[1]
                    self._handle_log_line(text)
                    self._console_overwrite_line(text, tag_for_text(text) if text else "progress")
                elif kind == "nl":
                    self._console_newline()
        except queue.Empty:
            pass
        self._poll_job = self.after(33, self._drain_queue)

    # ------------------------------------------------------------------ config
    def _browse_root(self):
        path = filedialog.askdirectory(
            title="Select Forge Neo root folder (contains launch.py)",
            initialdir=self.root_var.get() or str(Path.home()),
        )
        if path:
            self.root_var.set(path)
            self._validate_root()

    def _validate_root(self) -> bool:
        root = Path(self.root_var.get().strip())
        launch = find_launch_script(root)
        if not root.is_dir():
            self._update_status("Folder does not exist", NB["danger"])
            return False
        if launch is None:
            self._update_status("launch.py not found", NB["warning"])
            self._log(f"⚠  No launch.py in: {root}", "warn")
            return False
        py = find_python(root)
        self._update_status(f"Ready · {root.name}", NB["success"])
        self._log(f"◈  Forge root: {root}", "accent")
        self._log(f"   Python:     {py}", "dim")
        self._log(f"   Launch:     {launch.name}", "dim")
        return True

    def _persist(self):
        self.cfg["forge_root"] = self.root_var.get().strip()
        self.cfg["commandline_args"] = self.args_var.get().strip()
        self.cfg["start_on_launch"] = self.start_on_launch_var.get()
        self.cfg["minimize_to_tray_on_start"] = self.tray_on_start_var.get()
        self.cfg["minimize_console"] = self.minimize_console_var.get()
        try:
            self.cfg["window_geometry"] = self.geometry()
        except Exception:
            pass
        save_config(self.cfg)

    def _parse_args(self) -> list[str]:
        raw = self.args_var.get().strip()
        return shlex.split(raw, posix=False) if raw else []

    def _maybe_auto_start(self):
        if self._auto_started:
            return
        self._auto_started = True
        if self.tray_on_start_var.get() and HAS_TRAY:
            self._minimize_to_tray()
        if self.start_on_launch_var.get():
            self._start()

    # ------------------------------------------------------------------ process
    def _start(self):
        if self.process and self.process.poll() is None:
            return
        self._persist()
        root = Path(self.root_var.get().strip())
        if not self._validate_root():
            messagebox.showerror(
                "Forge Neo folder",
                "Select a valid Forge Neo folder (the one with launch.py).",
            )
            return

        launch = find_launch_script(root)
        python = find_python(root)
        args = self._parse_args()
        env = build_venv_env(root, python)
        cmd = [str(python), "-u", str(launch)] + args

        self._log("─" * 60, "dim")
        self._log(f"▶  {' '.join(cmd)}", "accent")
        self._log(f"   cwd: {root}", "dim")
        self._log("─" * 60, "dim")

        try:
            popen_kwargs = dict(
                args=cmd,
                cwd=str(root),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                env=env,
                bufsize=0,
            )
            if sys.platform == "win32":
                # NEW_PROCESS_GROUP allows clean Ctrl-break / taskkill of the tree
                flags = subprocess.CREATE_NEW_PROCESS_GROUP
                # Prefer CREATE_NO_WINDOW when available; fall back to hidden window
                if hasattr(subprocess, "CREATE_NO_WINDOW"):
                    flags |= subprocess.CREATE_NO_WINDOW
                popen_kwargs["creationflags"] = flags
                si = subprocess.STARTUPINFO()
                si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                si.wShowWindow = 0  # SW_HIDE
                popen_kwargs["startupinfo"] = si
            self.process = subprocess.Popen(**popen_kwargs)
            self._log(f"   started PID {self.process.pid}", "dim")
        except Exception as e:
            self._log(f"✖  Failed to start: {e}", "error")
            self._update_status("Start failed", NB["danger"])
            if self.minimize_console_var.get():
                self.progress_panel.set_phase(
                    ProgressPanel.PHASE_STOPPED, detail=f"Start failed: {e}"
                )
            return

        self._is_running = True
        self._stop_reader.clear()
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.restart_btn.configure(state="normal")
        self.pid_var.set(f"PID {self.process.pid}")
        self._update_status("Starting Forge…", NB["accent"])
        if self.minimize_console_var.get():
            self.progress_panel.set_phase(ProgressPanel.PHASE_STARTING)

        threading.Thread(target=self._reader_thread, daemon=True).start()
        threading.Thread(target=self._watchdog_thread, daemon=True).start()

    def _reader_thread(self):
        assert self.process and self.process.stdout
        buf = b""
        current = ""

        def flush_cr():
            nonlocal current
            self._line_queue.put(("cr", strip_ansi(current)))

        def flush_nl():
            nonlocal current
            visible = strip_ansi(current)
            if visible:
                self._line_queue.put(("write", visible))
            self._line_queue.put(("nl",))
            current = ""

        try:
            while not self._stop_reader.is_set():
                chunk = self.process.stdout.read(512)
                if not chunk:
                    break
                buf += chunk
                try:
                    text = buf.decode("utf-8")
                    buf = b""
                except UnicodeDecodeError as e:
                    text = buf[: e.start].decode("utf-8", errors="replace")
                    buf = buf[e.start :]
                for ch in text:
                    if ch == "\r":
                        flush_cr()
                        current = ""
                    elif ch == "\n":
                        flush_nl()
                    elif ch == "\x08":
                        current = current[:-1] if current else current
                    else:
                        current += ch
            if current:
                visible = strip_ansi(current)
                if visible:
                    self._line_queue.put(("write", visible))
                    self._line_queue.put(("nl",))
        except Exception as e:
            self._line_queue.put(("write", f"Reader error: {e}"))
            self._line_queue.put(("nl",))
        self.after(0, self._on_process_ended)

    def _watchdog_thread(self):
        if not self.process:
            return
        self.process.wait()
        self.after(0, self._on_process_ended)

    def _on_process_ended(self):
        if not self._is_running:
            return
        code = self.process.returncode if self.process else "?"
        was_starting = (
            self.progress_panel._phase == ProgressPanel.PHASE_STARTING
            or (isinstance(code, int) and code not in (0, None) and not self.progress_panel._phase == ProgressPanel.PHASE_READY)
        )
        self._is_running = False
        self._stop_reader.set()
        self._log(f"■  Process exited (code {code})", "warn" if code else "success")
        self._update_status(f"Stopped · exit {code}", NB["text_muted"])
        self.pid_var.set("")
        self.start_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")
        self.restart_btn.configure(state="disabled")
        self.process = None
        if self.minimize_console_var.get():
            if was_starting or (isinstance(code, int) and code != 0):
                self.progress_panel.set_phase(
                    ProgressPanel.PHASE_STOPPED,
                    detail=f"Exited early (code {code}) — uncheck Minimize console to see the log",
                )
            else:
                self.progress_panel.set_phase(ProgressPanel.PHASE_STOPPED)

    def _stop(self):
        if not self.process or self.process.poll() is not None:
            return
        self._log("■  Stopping…", "warn")
        self._update_status("Stopping…", NB["warning"])
        self._stop_reader.set()
        pid = self.process.pid
        try:
            if sys.platform == "win32":
                subprocess.run(
                    ["taskkill", "/PID", str(pid), "/T", "/F"],
                    capture_output=True,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                    timeout=10,
                )
            else:
                self.process.terminate()
                try:
                    self.process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.process.kill()
        except Exception as e:
            self._log(f"Stop issue: {e}", "error")
            try:
                self.process.kill()
            except Exception:
                pass

    def _restart(self):
        def do():
            self._stop()
            time.sleep(1.2)
            self.after(0, self._start)

        threading.Thread(target=do, daemon=True).start()

    def _open_browser(self):
        port = DEFAULT_PORT
        m = re.search(r"--port[=\s]+(\d+)", self.args_var.get())
        if m:
            port = int(m.group(1))
        url = f"http://127.0.0.1:{port}"
        self._log(f"🌐  Opening {url}", "accent")
        webbrowser.open(url)

    # ------------------------------------------------------------------ tray
    def _minimize_to_tray(self):
        if not HAS_TRAY:
            messagebox.showinfo(
                "Tray support",
                "Install for system-tray support:\n\n    pip install pystray Pillow\n",
            )
            return
        self._persist()
        self.withdraw()
        if self._tray_icon is None:
            self._create_tray()
        else:
            try:
                self._tray_icon.visible = True
            except Exception:
                self._create_tray()

    def _create_tray(self):
        icon_img = load_pil_icon(64) or make_nebula_icon_image(64)

        def on_show(icon, item):
            self.after(0, self._restore_from_tray)

        def on_start(icon, item):
            self.after(0, self._start)

        def on_stop(icon, item):
            self.after(0, self._stop)

        def on_browser(icon, item):
            self.after(0, self._open_browser)

        def on_quit(icon, item):
            self.after(0, self._quit_from_tray)

        menu = pystray.Menu(
            pystray.MenuItem("Show Launcher", on_show, default=True),
            pystray.MenuItem("Start Forge Neo", on_start),
            pystray.MenuItem("Stop", on_stop),
            pystray.MenuItem("Open WebUI", on_browser),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Quit", on_quit),
        )
        self._tray_icon = pystray.Icon("nebula_forge", icon_img, "Nebula · Forge Neo", menu)
        threading.Thread(target=self._tray_icon.run, daemon=True).start()

    def _restore_from_tray(self):
        self.deiconify()
        self.lift()
        self.focus_force()
        if self._tray_icon:
            try:
                self._tray_icon.visible = False
            except Exception:
                pass

    def _quit_from_tray(self):
        if self._tray_icon:
            try:
                self._tray_icon.stop()
            except Exception:
                pass
            self._tray_icon = None
        self._on_close(force=True)

    def _on_close(self, force: bool = False):
        if self._is_running and not force:
            if not messagebox.askyesno(
                "Forge Neo is running",
                "Forge Neo is still running.\n\nStop it and quit?",
            ):
                return
            self._stop()
            time.sleep(0.7)
        self._persist()
        if self._poll_job:
            try:
                self.after_cancel(self._poll_job)
            except Exception:
                pass
        if self._tray_icon:
            try:
                self._tray_icon.stop()
            except Exception:
                pass
        self.destroy()


def main():
    os.chdir(resource_path())
    app = NebulaLauncher()
    app.mainloop()


if __name__ == "__main__":
    main()
