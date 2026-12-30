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
from collections import deque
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
from tkinter import filedialog, messagebox, scrolledtext, colorchooser

# ---------------------------------------------------------------------------
# Theme system (ComfyUI-style presets + live palette dict NB)
# ---------------------------------------------------------------------------
THEME_PRESETS = {
    "Nebula": {
        "void": "#08080c", "bg": "#0c0c12", "elevated": "#12121a", "panel": "#16161f",
        "hover": "#1a1a24", "border": "#252532", "border_str": "#2e2e3c",
        "text": "#e4e4ed", "text_muted": "#8b8b9e", "text_dim": "#5c5c70",
        "accent": "#22d3ee", "accent_dim": "#0891b2", "accent_soft": "#0e3a42",
        "accent_glow": "#163a44", "btn": "#1c1c28", "btn_hover": "#262634",
        "btn_primary": "#167e92", "btn_pri_hov": "#1a9bb0",
        "success": "#34d399", "danger": "#f87171", "danger_bg": "#3f1a1a",
        "danger_hov": "#5a2222", "warning": "#fbbf24", "track": "#2a2a38",
        "bar": "#22d3ee", "bar_dim": "#0891b2", "bar_hi": "#5eead4",
    },
    "Dark": {
        "void": "#0d0d0d", "bg": "#141414", "elevated": "#1a1a1a", "panel": "#1e1e1e",
        "hover": "#262626", "border": "#333333", "border_str": "#404040",
        "text": "#e0e0e0", "text_muted": "#9a9a9a", "text_dim": "#666666",
        "accent": "#4a9eff", "accent_dim": "#2d6bc4", "accent_soft": "#1a3050",
        "accent_glow": "#1e3a5f", "btn": "#2a2a2a", "btn_hover": "#353535",
        "btn_primary": "#2d6bc4", "btn_pri_hov": "#3d7fd9",
        "success": "#4caf50", "danger": "#e57373", "danger_bg": "#3d1f1f",
        "danger_hov": "#522828", "warning": "#ffb74d", "track": "#2c2c2c",
        "bar": "#4a9eff", "bar_dim": "#2d6bc4", "bar_hi": "#90caf9",
    },
    "Light": {
        "void": "#e8e8ec", "bg": "#f4f4f6", "elevated": "#ffffff", "panel": "#fafafa",
        "hover": "#ececf0", "border": "#d0d0d8", "border_str": "#b8b8c4",
        "text": "#1a1a22", "text_muted": "#5a5a6a", "text_dim": "#8a8a9a",
        "accent": "#0891b2", "accent_dim": "#0e7490", "accent_soft": "#cffafe",
        "accent_glow": "#a5f3fc", "btn": "#e8e8ee", "btn_hover": "#dcdce4",
        "btn_primary": "#0891b2", "btn_pri_hov": "#0e7490",
        "success": "#059669", "danger": "#dc2626", "danger_bg": "#fee2e2",
        "danger_hov": "#fecaca", "warning": "#d97706", "track": "#d4d4dc",
        "bar": "#0891b2", "bar_dim": "#0e7490", "bar_hi": "#67e8f9",
    },
    "Nord": {
        "void": "#2e3440", "bg": "#3b4252", "elevated": "#434c5e", "panel": "#4c566a",
        "hover": "#565f72", "border": "#4c566a", "border_str": "#5e677a",
        "text": "#eceff4", "text_muted": "#d8dee9", "text_dim": "#a0a8b8",
        "accent": "#88c0d0", "accent_dim": "#5e81ac", "accent_soft": "#3d4f5f",
        "accent_glow": "#4c5f70", "btn": "#434c5e", "btn_hover": "#4c566a",
        "btn_primary": "#5e81ac", "btn_pri_hov": "#81a1c1",
        "success": "#a3be8c", "danger": "#bf616a", "danger_bg": "#4a3035",
        "danger_hov": "#5a3a40", "warning": "#ebcb8b", "track": "#3b4252",
        "bar": "#88c0d0", "bar_dim": "#5e81ac", "bar_hi": "#8fbcbb",
    },
    "Obsidian": {
        "void": "#0a0a0c", "bg": "#100f14", "elevated": "#16141c", "panel": "#1c1a24",
        "hover": "#24222e", "border": "#2e2a3a", "border_str": "#3a3548",
        "text": "#e8e4f0", "text_muted": "#9a94a8", "text_dim": "#6a6478",
        "accent": "#a78bfa", "accent_dim": "#7c3aed", "accent_soft": "#2e1065",
        "accent_glow": "#3b1d7a", "btn": "#1e1c28", "btn_hover": "#2a2736",
        "btn_primary": "#6d28d9", "btn_pri_hov": "#7c3aed",
        "success": "#6ee7b7", "danger": "#fb7185", "danger_bg": "#3f1520",
        "danger_hov": "#5a1e2e", "warning": "#fcd34d", "track": "#2a2736",
        "bar": "#a78bfa", "bar_dim": "#7c3aed", "bar_hi": "#c4b5fd",
    },
    "Solarized Dark": {
        "void": "#002b36", "bg": "#073642", "elevated": "#0a3d4a", "panel": "#0e4a58",
        "hover": "#125664", "border": "#586e75", "border_str": "#657b83",
        "text": "#fdf6e3", "text_muted": "#93a1a1", "text_dim": "#657b83",
        "accent": "#2aa198", "accent_dim": "#268bd2", "accent_soft": "#0a4a50",
        "accent_glow": "#0d5560", "btn": "#0a3d4a", "btn_hover": "#0e4a58",
        "btn_primary": "#268bd2", "btn_pri_hov": "#2aa198",
        "success": "#859900", "danger": "#dc322f", "danger_bg": "#4a1818",
        "danger_hov": "#5c2020", "warning": "#b58900", "track": "#073642",
        "bar": "#2aa198", "bar_dim": "#268bd2", "bar_hi": "#2aa198",
    },
    "Dracula": {
        "void": "#191a21", "bg": "#21222c", "elevated": "#282a36", "panel": "#2e303e",
        "hover": "#383a4a", "border": "#44475a", "border_str": "#6272a4",
        "text": "#f8f8f2", "text_muted": "#bd93f9", "text_dim": "#6272a4",
        "accent": "#ff79c6", "accent_dim": "#bd93f9", "accent_soft": "#4a2050",
        "accent_glow": "#5a2860", "btn": "#2e303e", "btn_hover": "#383a4a",
        "btn_primary": "#bd93f9", "btn_pri_hov": "#ff79c6",
        "success": "#50fa7b", "danger": "#ff5555", "danger_bg": "#4a2020",
        "danger_hov": "#5a2828", "warning": "#f1fa8c", "track": "#44475a",
        "bar": "#8be9fd", "bar_dim": "#6272a4", "bar_hi": "#50fa7b",
    },
    "Forest": {
        "void": "#0a120e", "bg": "#0f1a14", "elevated": "#15241c", "panel": "#1a2e24",
        "hover": "#22382c", "border": "#2a4535", "border_str": "#3a5a48",
        "text": "#e0f0e6", "text_muted": "#8aab96", "text_dim": "#5a7a68",
        "accent": "#4ade80", "accent_dim": "#22c55e", "accent_soft": "#14532d",
        "accent_glow": "#166534", "btn": "#1a2e24", "btn_hover": "#22382c",
        "btn_primary": "#16a34a", "btn_pri_hov": "#22c55e",
        "success": "#86efac", "danger": "#f87171", "danger_bg": "#3f1a1a",
        "danger_hov": "#5a2222", "warning": "#fbbf24", "track": "#1a2e24",
        "bar": "#4ade80", "bar_dim": "#22c55e", "bar_hi": "#86efac",
    },
}

# Mutable live palette (widgets read from this)
NB = dict(THEME_PRESETS["Nebula"])

# Keys user can edit in the Color window
COLOR_EDIT_KEYS = [
    ("accent", "Accent"),
    ("accent_dim", "Accent (dim)"),
    ("bar", "Progress bar"),
    ("bar_dim", "Progress bar (dim)"),
    ("bar_hi", "Progress bar (highlight)"),
    ("track", "Progress track"),
    ("bg", "Background"),
    ("panel", "Panel"),
    ("elevated", "Elevated / inputs"),
    ("void", "Console void"),
    ("text", "Text"),
    ("text_muted", "Text muted"),
    ("border", "Border"),
    ("btn_primary", "Primary button"),
    ("success", "Success"),
    ("danger", "Danger"),
    ("warning", "Warning"),
]


def apply_window_chrome(window) -> None:
    """Theme a Tk toplevel's OS title bar to match the active NB palette (Win 10/11)."""
    if sys.platform != "win32":
        return
    try:
        window.update_idletasks()
        hwnd = window.winfo_id()
        get_parent = ctypes.windll.user32.GetParent
        toplevel = get_parent(hwnd) or hwnd

        # Dark title bar for dark themes; light for light ones
        use_dark = 0 if _is_light_color(NB.get("bg", "#0c0c12")) else 1
        value = ctypes.c_int(use_dark)
        dwm = ctypes.windll.dwmapi
        for attr in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE
            try:
                dwm.DwmSetWindowAttribute(
                    toplevel, attr, ctypes.byref(value), ctypes.sizeof(value)
                )
            except Exception:
                pass

        def _bgr(hex_color: str) -> int:
            h = hex_color.lstrip("#")
            if len(h) == 3:
                h = "".join(c * 2 for c in h)
            r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
            return r | (g << 8) | (b << 16)

        caption = ctypes.c_int(_bgr(NB.get("panel", NB.get("bg", "#16161f"))))
        border = ctypes.c_int(_bgr(NB.get("border_str", NB.get("border", "#2e2e3c"))))
        textc = ctypes.c_int(_bgr(NB.get("text", "#e4e4ed")))
        for attr, val in ((35, caption), (34, border), (36, textc)):
            try:
                dwm.DwmSetWindowAttribute(
                    toplevel, attr, ctypes.byref(val), ctypes.sizeof(val)
                )
            except Exception:
                pass
    except Exception:
        pass


def _win_hwnd_for(widget) -> int:
    """Best-effort Windows HWND for a Tk widget/toplevel."""
    try:
        hwnd = int(widget.winfo_id())
        parent = ctypes.windll.user32.GetParent(hwnd)
        return int(parent or hwnd)
    except Exception:
        return 0


def _foreground_is_our_app(owner_widget) -> bool:
    """True if the OS foreground window belongs to this process / our owner tree."""
    if sys.platform != "win32":
        try:
            f = owner_widget.focus_get()
            return f is not None
        except Exception:
            return True
    try:
        fg = int(ctypes.windll.user32.GetForegroundWindow())
        if not fg:
            return False
        owner_hwnd = _win_hwnd_for(owner_widget)
        if fg == owner_hwnd:
            return True
        # Walk parent chain of foreground hwnd toward desktop
        user32 = ctypes.windll.user32
        hwnd = fg
        for _ in range(12):
            if not hwnd:
                break
            if hwnd == owner_hwnd:
                return True
            hwnd = int(user32.GetParent(hwnd) or 0)
        # Same process?
        pid_fg = ctypes.c_ulong()
        user32.GetWindowThreadProcessId(fg, ctypes.byref(pid_fg))
        pid_us = ctypes.c_ulong()
        user32.GetWindowThreadProcessId(owner_hwnd, ctypes.byref(pid_us))
        return bool(pid_fg.value and pid_fg.value == pid_us.value)
    except Exception:
        return True


def apply_theme(name: str, overrides: dict | None = None) -> str:
    """Load a preset into NB, then apply optional color overrides. Returns resolved name."""
    if not name or name not in THEME_PRESETS:
        name = "Nebula"
    NB.clear()
    NB.update(THEME_PRESETS[name])
    if overrides:
        for k, v in overrides.items():
            if isinstance(v, str) and v.startswith("#") and len(v) in (4, 7, 9):
                NB[k] = v
    if "bar" not in NB:
        NB["bar"] = NB.get("accent", "#22d3ee")
    if "bar_dim" not in NB:
        NB["bar_dim"] = NB.get("accent_dim", NB.get("bar", "#0891b2"))
    if "bar_hi" not in NB:
        NB["bar_hi"] = NB.get("bar", NB.get("accent", "#22d3ee"))
    return name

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
# Forge / A1111 final duration lines, e.g.:
#   "Time taken: 3.5 sec."  "Time taken: 3.5s"  "Time taken: 1 min. 3.3 sec."
#   "Time taken: 3.52 seconds"  "Total time: 4.1s"
_TIME_TAKEN_RE = re.compile(
    r"(?:Time\s+taken|Total\s+time|Elapsed(?:\s+time)?)\s*:\s*"
    r"(?:(?P<mins>\d+)\s*min(?:ute)?s?\.?\s*)?"
    r"(?P<secs>\d+(?:\.\d+)?)\s*(?:sec(?:onds?)?|s)?\.?",
    re.IGNORECASE,
)
# Also "Time taken: 1:23.4" / "0:03.5"
_TIME_TAKEN_COLON_RE = re.compile(
    r"(?:Time\s+taken|Total\s+time)\s*:\s*"
    r"(?:(?P<hours>\d+):)?(?P<mins>\d+):(?P<secs>\d+(?:\.\d+)?)",
    re.IGNORECASE,
)


def parse_time_taken(text: str) -> float | None:
    """Extract Forge Neo's official generation duration from console text."""
    cleaned = strip_ansi(text)
    # Prefer M:SS / H:MM:SS so "0:03.5" is not misread as 0 sec
    m2 = _TIME_TAKEN_COLON_RE.search(cleaned)
    if m2:
        try:
            secs = float(m2.group("secs"))
            secs += int(m2.group("mins") or 0) * 60
            if m2.group("hours"):
                secs += int(m2.group("hours")) * 3600
            return secs
        except (ValueError, TypeError):
            pass
    m = _TIME_TAKEN_RE.search(cleaned)
    if m:
        try:
            # Reject if the match is actually the start of a M:SS value
            full = m.group(0)
            if re.search(r"\d:\d", cleaned[m.start(): m.start() + 16]):
                pass  # fall through only if colon form failed
            else:
                secs = float(m.group("secs"))
                mins = m.group("mins")
                if mins:
                    secs += int(mins) * 60
                return secs
        except (ValueError, TypeError):
            pass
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
        "theme": "Nebula",
        "color_overrides": {},
        "settings_panel_expanded": True,
    }
    if cfg_path.is_file():
        try:
            data = json.loads(cfg_path.read_text(encoding="utf-8"))
            for k, v in data.items():
                if k in defaults or k in ("theme", "color_overrides", "settings_panel_expanded", "path_panel_expanded", "args_panel_expanded"):
                    defaults[k] = v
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


def nebula_time_file(forge_root: Path) -> Path:
    """Optional file for Gradio p.time bridge (unused unless hook is enabled)."""
    return Path(forge_root) / "tmp" / "nebula_last_gen_time.txt"


def build_venv_env(forge_root: Path, python: Path) -> dict:
    """Environment for the Forge child process — keep close to a normal bat launch."""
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


class AccordionPanel(tk.Frame):
    """Collapsible section with themed header (chevron + title)."""

    def __init__(
        self,
        master,
        title: str,
        *,
        expanded: bool = True,
        on_toggle=None,
        bg: str | None = None,
    ):
        bg = bg or NB["panel"]
        super().__init__(master, bg=bg, highlightthickness=0)
        self._bg = bg
        self._title = title
        self._expanded = bool(expanded)
        self._on_toggle = on_toggle

        self._accent = tk.Frame(self, bg=NB["accent"], height=2)
        self._accent.pack(side="top", fill="x")

        self._header = tk.Frame(self, bg=bg, cursor="hand2")
        self._header.pack(side="top", fill="x")

        self._chev = tk.Label(
            self._header,
            text="",
            bg=bg,
            fg=NB["accent"],
            font=("Segoe UI", 9),
            cursor="hand2",
            width=2,
        )
        self._chev.pack(side="left", padx=(10, 0), pady=8)
        self._title_lbl = tk.Label(
            self._header,
            text=title,
            bg=bg,
            fg=NB["text_dim"],
            font=("Segoe UI", 8),
            cursor="hand2",
            anchor="w",
        )
        self._title_lbl.pack(side="left", fill="x", expand=True, pady=8)

        self.body = tk.Frame(self, bg=bg)

        for w in (self._header, self._chev, self._title_lbl):
            w.bind("<Button-1>", self._click)
            w.bind("<Enter>", self._on_enter)
            w.bind("<Leave>", self._on_leave)

        self._apply_expanded()

    @property
    def expanded(self) -> bool:
        return self._expanded

    def _on_enter(self, _e=None):
        try:
            self._header.configure(bg=NB["hover"])
            self._chev.configure(bg=NB["hover"])
            self._title_lbl.configure(bg=NB["hover"], fg=NB["text"])
        except Exception:
            pass

    def _on_leave(self, _e=None):
        try:
            self._header.configure(bg=self._bg)
            self._chev.configure(bg=self._bg)
            self._title_lbl.configure(bg=self._bg, fg=NB["text_dim"])
        except Exception:
            pass

    def _click(self, _e=None):
        self.set_expanded(not self._expanded)

    def set_expanded(self, value: bool):
        self._expanded = bool(value)
        self._apply_expanded()
        if self._on_toggle:
            try:
                self._on_toggle(self._expanded)
            except Exception:
                pass

    def _apply_expanded(self):
        self._chev.configure(text="▼" if self._expanded else "▶")
        if self._expanded:
            self.body.pack(side="top", fill="both", expand=True)
        else:
            self.body.pack_forget()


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


def _is_light_color(hex_color: str) -> bool:
    try:
        h = hex_color.lstrip("#")
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        return (0.299 * r + 0.587 * g + 0.114 * b) > 160
    except Exception:
        return False


class ThemedPopup(tk.Toplevel):
    """
    Custom popup matching the closed ThemePicker look:
    1px NB['border'] chrome around NB['elevated'] body, accent hover rows,
    thin NB['border'] separators (same language as the closed dropdown).

    Closes on: Escape, click inside/outside the main app (not on a menu item),
    main window move/resize, deactivate, or another popup opening.
    """

    _active = None  # only one open at a time

    @classmethod
    def dismiss_active(cls):
        pop = cls._active
        if pop is not None:
            try:
                pop.dismiss()
            except Exception:
                cls._active = None

    def __init__(self, master, x: int, y: int):
        ThemedPopup.dismiss_active()
        ThemedPopup._active = self

        super().__init__(master)
        self.overrideredirect(True)
        self.configure(bg=NB["border"])
        # Do NOT use -topmost: keeps menu above other apps when launcher is behind

        self._owner = master.winfo_toplevel()
        self._chrome = tk.Frame(self, bg=NB["border"], padx=1, pady=1)
        self._chrome.pack(fill="both", expand=True)
        self._body = tk.Frame(self._chrome, bg=NB["elevated"])
        self._body.pack(fill="both", expand=True)

        self._hover_fg = (
            NB["void"] if _is_light_color(NB.get("accent", "#22d3ee")) else "#ffffff"
        )
        self._items: list[tk.Widget] = []
        self._closed = False
        self._owner_geom = None
        try:
            self._owner_geom = self._owner.winfo_geometry()
        except Exception:
            pass

        # Local dismiss only — no FocusOut (it races with open and closes immediately)
        self.bind("<Escape>", lambda e: self.dismiss())
        try:
            self._owner.bind("<Configure>", self._on_owner_configure, add="+")
            self._owner.bind("<Unmap>", lambda e: ThemedPopup.dismiss_active(), add="+")
        except Exception:
            pass

        self.geometry(f"+{int(x)}+{int(y)}")
        # Grace so the opening click / focus churn cannot close us
        self._opened_at = time.time()
        self._grace_s = 0.4
        self._poll_job = self.after(80, self._poll_tick)

    def _is_event_on_popup(self, event) -> bool:
        try:
            w = event.widget
            while w is not None:
                if w is self:
                    return True
                w = getattr(w, "master", None)
        except Exception:
            pass
        # Coordinate fallback
        try:
            px, py = self.winfo_rootx(), self.winfo_rooty()
            pw, ph = self.winfo_width(), self.winfo_height()
            return px <= event.x_root <= px + pw and py <= event.y_root <= py + ph
        except Exception:
            return False

    def _on_press_inside(self, event):
        # Clicks on the popup itself are fine; item handlers close after action
        return

    def _on_global_press(self, event):
        if self._closed:
            return
        if self._is_event_on_popup(event):
            return
        # Click anywhere else (inside app or outside) → close
        self.dismiss()

    def _on_owner_configure(self, event):
        if self._closed:
            return
        if time.time() - getattr(self, "_opened_at", 0) < getattr(self, "_grace_s", 0.4):
            # Refresh baseline geom during grace (open can jitter layout)
            try:
                self._owner_geom = self._owner.winfo_geometry()
            except Exception:
                pass
            return
        try:
            if event.widget is not self._owner:
                return
        except Exception:
            return
        try:
            geom = self._owner.winfo_geometry()
        except Exception:
            geom = None
        if geom and geom != self._owner_geom:
            self.dismiss()

    def _poll_tick(self):
        if self._closed:
            return
        try:
            geom = self._owner.winfo_geometry()
            if time.time() - getattr(self, "_opened_at", 0) < getattr(self, "_grace_s", 0.4):
                self._owner_geom = geom
            elif self._owner_geom is not None and geom != self._owner_geom:
                self.dismiss()
                return
            else:
                self._owner_geom = geom
        except Exception:
            pass
        # Another app brought to front while menu is open → close menu
        if time.time() - getattr(self, "_opened_at", 0) >= getattr(self, "_grace_s", 0.4):
            try:
                if not _foreground_is_our_app(self._owner):
                    self.dismiss()
                    return
            except Exception:
                pass
        self._poll_job = self.after(100, self._poll_tick)

    def _on_owner_focus_out(self, _event=None):
        self.after(40, self._maybe_dismiss_focus)

    def _maybe_dismiss_focus(self):
        # Intentionally soft: FocusOut races with popup open on Windows.
        # Outside clicks handle dismiss; only close on true app deactivate after grace.
        if self._closed:
            return
        if time.time() - getattr(self, "_opened_at", 0) < getattr(self, "_grace_s", 0.4):
            return
        try:
            f = self.focus_get()
            if f is not None:
                w = f
                while w is not None:
                    if w is self or w is self._owner:
                        return
                    w = getattr(w, "master", None)
                return  # focus somewhere in Tk still
        except Exception:
            pass
        # No Tk focus at all (alt-tab away) → close
        self.dismiss()

    def dismiss(self):
        if self._closed:
            return
        self._closed = True
        try:
            if getattr(self, "_poll_job", None):
                self.after_cancel(self._poll_job)
        except Exception:
            pass
        self._poll_job = None
        # Drop only our bind_all callbacks by replacing with no-ops is hard;
        # handlers check self._closed / _active so leftover binds are harmless.
        try:
            if ThemedPopup._active is self:
                ThemedPopup._active = None
        except Exception:
            pass
        try:
            self.destroy()
        except Exception:
            pass

    def add_command(self, label: str, command=None, state: str = "normal"):
        enabled = state != "disabled"
        row = tk.Label(
            self._body,
            text=f"  {label}  ",
            anchor="w",
            bg=NB["elevated"],
            fg=NB["text"] if enabled else NB["text_dim"],
            font=("Segoe UI", 9),
            padx=10,
            pady=5,
            cursor="hand2" if enabled else "arrow",
        )
        row.pack(fill="x")
        self._items.append(row)

        if not enabled:
            return

        def on_enter(_e, r=row):
            r.configure(bg=NB["accent"], fg=self._hover_fg)

        def on_leave(_e, r=row):
            r.configure(bg=NB["elevated"], fg=NB["text"])

        def on_click(_e, cmd=command):
            self.dismiss()
            if cmd:
                try:
                    cmd()
                except Exception:
                    pass

        row.bind("<Enter>", on_enter)
        row.bind("<Leave>", on_leave)
        row.bind("<Button-1>", on_click)

    def add_separator(self):
        wrap = tk.Frame(self._body, bg=NB["elevated"], pady=4)
        wrap.pack(fill="x")
        line = tk.Frame(wrap, bg=NB["border"], height=1)
        line.pack(fill="x", padx=8)
        self._items.append(wrap)

    def add_label(self, text: str):
        row = tk.Label(
            self._body,
            text=f"  {text}  ",
            anchor="w",
            bg=NB["elevated"],
            fg=NB["text_dim"],
            font=("Segoe UI", 8),
            padx=10,
            pady=3,
        )
        row.pack(fill="x")
        self._items.append(row)

    def show(self):
        self.update_idletasks()
        try:
            sw = self.winfo_screenwidth()
            sh = self.winfo_screenheight()
            w = self.winfo_reqwidth()
            h = self.winfo_reqheight()
            x = self.winfo_x()
            y = self.winfo_y()
            if x + w > sw:
                x = max(0, sw - w - 4)
            if y + h > sh:
                y = max(0, sh - h - 4)
            self.geometry(f"+{x}+{y}")
        except Exception:
            pass
        try:
            self.lift()
            # Do not focus_force — causes FocusOut races that close the popup
        except Exception:
            pass


def make_themed_menu(master, x: int, y: int) -> ThemedPopup:
    """Create a themed popup at screen coords (x, y). Caller adds items then show()."""
    return ThemedPopup(master, x, y)


class ThemePicker(tk.Frame):
    """Reliable themed theme selector (avoids flaky ttk.Combobox)."""

    def __init__(self, master, current: str, on_change):
        super().__init__(master, bg=NB["bg"], highlightthickness=0)
        self._on_change = on_change
        self._current = current if current in THEME_PRESETS else "Nebula"
        self._border = tk.Frame(self, bg=NB["border"], padx=1, pady=1)
        self._border.pack(fill="both", expand=True)
        self._btn = tk.Label(
            self._border,
            text=f"  {self._current}  ▾  ",
            bg=NB["elevated"],
            fg=NB["text"],
            font=("Segoe UI", 9),
            cursor="hand2",
            padx=6,
            pady=4,
        )
        self._btn.pack(fill="both", expand=True)
        # Open on release so ButtonPress dismiss handlers run first (no popup yet)
        self._btn.bind("<ButtonRelease-1>", self._open)
        self._btn.bind("<Enter>", lambda e: self._btn.configure(bg=NB["hover"]))
        self._btn.bind("<Leave>", lambda e: self._btn.configure(bg=NB["elevated"]))

    def set_theme(self, name: str):
        self._current = name if name in THEME_PRESETS else "Nebula"
        self._btn.configure(text=f"  {self._current}  ▾  ")

    def _open(self, event=None):
        # Toggle: second click on the closed control closes if still open
        if ThemedPopup._active is not None:
            try:
                ThemedPopup.dismiss_active()
            except Exception:
                pass
            return "break"
        x = self._btn.winfo_rootx()
        y = self._btn.winfo_rooty() + self._btn.winfo_height()
        menu = make_themed_menu(self, x, y)
        for name in THEME_PRESETS:
            label = f"✓  {name}" if name == self._current else name
            menu.add_command(label=label, command=lambda n=name: self._pick(n))
        menu.show()
        return "break"

    def _pick(self, name: str):
        if name not in THEME_PRESETS:
            return
        self.set_theme(name)
        self._on_change(name)


class NebulaEntry(tk.Frame):
    """Themed Entry with a normal edit menu: Undo/Redo, Cut/Copy/Paste, Select All."""

    def __init__(self, master, textvariable: tk.StringVar, **kw):
        super().__init__(master, bg=NB["border"], highlightthickness=0, padx=1, pady=1)
        self._border_idle = NB["border"]
        self._border_focus = NB["accent"]
        self._var = textvariable
        self._undo_stack: list[str] = [textvariable.get()]
        self._redo_stack: list[str] = []
        self._undo_lock = False  # prevent re-entrant traces while applying undo

        self.inner = tk.Frame(self, bg=NB["elevated"], highlightthickness=0)
        self.inner.pack(fill="both", expand=True)
        self.entry = tk.Entry(
            self.inner,
            textvariable=textvariable,
            bg=NB["elevated"],
            fg=NB["text"],
            insertbackground=NB["accent"],
            selectbackground=NB["accent"],
            selectforeground="#ffffff" if not _is_light_color(NB.get("accent", "#22d3ee")) else NB["void"],
            relief="flat",
            font=("Segoe UI", 10),
            highlightthickness=0,
            bd=0,
            exportselection=False,  # keep selection when focus shifts
        )
        self.entry.pack(fill="both", expand=True, padx=8, pady=6)

        self.entry.bind("<FocusIn>", self._on_focus_in)
        self.entry.bind("<FocusOut>", self._on_focus_out)
        self.entry.bind("<Button-3>", self._on_context_menu)
        self.entry.bind("<Control-Button-1>", self._on_context_menu)

        # Standard edit shortcuts
        self.entry.bind("<Control-z>", self._on_undo)
        self.entry.bind("<Control-Z>", self._on_undo)
        self.entry.bind("<Control-y>", self._on_redo)
        self.entry.bind("<Control-Y>", self._on_redo)
        self.entry.bind("<Control-a>", self._on_select_all)
        self.entry.bind("<Control-A>", self._on_select_all)
        # Keep default Ctrl+X/C/V (Tk already handles these)

        try:
            self._trace_id = textvariable.trace_add("write", self._on_var_write)
        except Exception:
            self._trace_id = None

    def _on_var_write(self, *_args):
        if self._undo_lock:
            return
        try:
            val = self._var.get()
        except Exception:
            return
        if not self._undo_stack or self._undo_stack[-1] != val:
            self._undo_stack.append(val)
            # Cap history
            if len(self._undo_stack) > 200:
                self._undo_stack = self._undo_stack[-200:]
            self._redo_stack.clear()

    def _on_focus_in(self, _event=None):
        self.configure(bg=self._border_focus)

    def _on_focus_out(self, _event=None):
        self.configure(bg=self._border_idle)

    def clear_focus_style(self):
        """Force unfocused border (used when focus moves to non-entry widgets)."""
        self.configure(bg=self._border_idle)

    def _apply_text(self, value: str):
        self._undo_lock = True
        try:
            self._var.set(value)
            self.entry.icursor("end")
        finally:
            self._undo_lock = False

    def _do_undo(self):
        if len(self._undo_stack) < 2:
            return
        current = self._undo_stack.pop()
        self._redo_stack.append(current)
        self._apply_text(self._undo_stack[-1])

    def _do_redo(self):
        if not self._redo_stack:
            return
        value = self._redo_stack.pop()
        self._undo_stack.append(value)
        self._apply_text(value)

    def _do_select_all(self):
        e = self.entry
        # Tell the launcher not to steal focus for a moment (keeps highlight)
        try:
            top = self.winfo_toplevel()
            top._keep_entry_focus_until = time.time() + 0.45
        except Exception:
            pass
        # Selection highlight only paints while the Entry has focus on Windows
        def _sel():
            try:
                e.focus_force()
            except Exception:
                try:
                    e.focus_set()
                except Exception:
                    pass
            try:
                # Explicit selection range
                e.selection_clear()
                e.selection_range(0, "end")
                e.icursor("end")
                # Some Tk builds only show highlight after a full update
                e.update_idletasks()
            except Exception:
                try:
                    e.select_range(0, "end")
                    e.icursor("end")
                except Exception:
                    pass
            # Re-assert focus + selection once more after menu teardown
            def _again():
                try:
                    e.focus_force()
                    e.selection_range(0, "end")
                    e.icursor("end")
                except Exception:
                    pass
            self.after(30, _again)

        self.after(1, _sel)

    def _on_undo(self, _event=None):
        self._do_undo()
        return "break"

    def _on_redo(self, _event=None):
        self._do_redo()
        return "break"

    def _on_select_all(self, _event=None):
        self._do_select_all()
        return "break"

    def _on_context_menu(self, event):
        e = self.entry
        try:
            e.focus_set()
        except Exception:
            pass
        try:
            has_sel = bool(e.selection_present())
        except Exception:
            has_sel = False
        try:
            clip = self.clipboard_get()
        except Exception:
            clip = ""
        has_clip = bool(clip)
        can_undo = len(self._undo_stack) >= 2
        can_redo = bool(self._redo_stack)

        def cut():
            try:
                e.focus_set()
                if e.selection_present():
                    e.event_generate("<<Cut>>")
            except Exception:
                pass

        def copy():
            try:
                e.focus_set()
                if e.selection_present():
                    e.event_generate("<<Copy>>")
            except Exception:
                pass

        def paste():
            try:
                e.focus_set()
                e.event_generate("<<Paste>>")
            except Exception:
                pass

        menu = make_themed_menu(self, event.x_root, event.y_root)
        menu.add_command(label="Undo", command=self._do_undo, state=("normal" if can_undo else "disabled"))
        menu.add_command(label="Redo", command=self._do_redo, state=("normal" if can_redo else "disabled"))
        menu.add_separator()
        menu.add_command(label="Cut", command=cut, state=("normal" if has_sel else "disabled"))
        menu.add_command(label="Copy", command=copy, state=("normal" if has_sel else "disabled"))
        menu.add_command(label="Paste", command=paste, state=("normal" if has_clip else "disabled"))
        menu.add_separator()
        menu.add_command(label="Select All", command=self._do_select_all)
        menu.show()
        return "break"


class ProgressPanel(tk.Frame):
    """Status + generation progress for minimized-console mode."""

    BAR_H = 18
    # phases: idle | starting | ready | generating | complete | stopped
    PHASE_IDLE = "idle"
    PHASE_STARTING = "starting"
    PHASE_RESTARTING = "restarting"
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
        self._forge_time_taken: float | None = None  # official console "Time taken:"
        self._provisional_time: float | None = None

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
        self._fill_dim = self.track.create_rectangle(
            0, 0, 0, self.BAR_H, fill=NB.get("bar_dim", NB.get("accent_dim", "#0891b2")), width=0
        )
        self._fill_main = self.track.create_rectangle(
            0, 0, 0, self.BAR_H, fill=NB.get("bar", NB.get("accent", "#22d3ee")), width=0
        )
        self._fill_hi = self.track.create_rectangle(
            0, 0, 0, 5, fill=NB.get("bar_hi", NB.get("bar", NB["accent"])), width=0
        )

        # Evenly spaced stat columns under the bar
        stats = tk.Frame(self.progress_chrome, bg=NB["void"])
        stats.pack(fill="x", pady=(18, 4), padx=4)

        _stat_specs = (
            ("PROGRESS", "pct_lbl", NB.get("bar", NB["accent"])),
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
        if self._phase not in (self.PHASE_STARTING, self.PHASE_RESTARTING):
            self._stop_spin()
            return
        if self._phase == self.PHASE_RESTARTING:
            frames = (
                "Reloading WebUI — please wait   ",
                "Reloading WebUI — please wait.  ",
                "Reloading WebUI — please wait.. ",
                "Reloading WebUI — please wait...",
            )
        else:
            frames = self._SPIN_FRAMES
        frame = frames[self._spin_i % len(frames)]
        self.subtitle.configure(text=frame)
        self._spin_i += 1
        self._spin_job = self.after(450, self._spin_tick)

    def set_phase(self, phase: str, detail: str = ""):
        self._phase = phase
        self._stop_spin()
        self.progress_chrome.pack_forget()

        if phase == self.PHASE_STARTING:
            self._active = False
            self.title.configure(text=detail or "Starting Forge…", fg=NB["accent"])
            self.subtitle.configure(text=self._SPIN_FRAMES[0])
            self._gen_t0 = None
            self._forge_time_taken = None
            self._provisional_time = None
            self._spin_i = 0
            self._spin_job = self.after(450, self._spin_tick)

        elif phase == self.PHASE_RESTARTING:
            self._active = False
            self.title.configure(text="Restarting Forge…", fg=NB["accent"])
            self.subtitle.configure(text=detail or "Reloading WebUI — please wait")
            self._gen_t0 = None
            self._forge_time_taken = None
            self._provisional_time = None
            self._spin_i = 0
            self._spin_job = self.after(450, self._spin_tick)

        elif phase == self.PHASE_READY:
            self._active = False
            self.title.configure(text="Forge Ready", fg=NB["success"])
            self.subtitle.configure(text=detail or "Waiting for a generation")
            self._gen_t0 = None
            self._forge_time_taken = None
            self._provisional_time = None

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
            self._provisional_time = None
            self._redraw_bar()

        else:  # idle
            self._active = False
            self.title.configure(text="Waiting…", fg=NB["text_muted"])
            self.subtitle.configure(text=detail or "Start Forge to begin")
            self._pct = 0
            self._gen_t0 = None
            self._forge_time_taken = None
            self._provisional_time = None
            self._redraw_bar()

    def update_progress(self, info: dict):
        new_pct = float(info.get("pct") or 0)
        new_cur = int(info.get("cur") or 0)
        new_total = int(info.get("total") or 0)

        step_reset = (
            self._cur is not None and new_cur < self._cur and new_pct < 100
        ) or (self._total and new_total and new_total != self._total and new_pct < 100)

        # Ignore stale 100% ticks once we have the official Forge duration
        if (
            self._phase == self.PHASE_COMPLETE
            and self._forge_time_taken is not None
            and not step_reset
            and new_pct >= 100
        ):
            return

        # Reset timer only for a truly new job — never when sampling progress
        # starts after model load (Forge p.time includes that load).
        if step_reset:
            self._gen_t0 = time.time()
            self._forge_time_taken = None
            self._provisional_time = None
        elif self._phase == self.PHASE_COMPLETE and new_pct < 100:
            self._gen_t0 = time.time()
            self._forge_time_taken = None
            self._provisional_time = None
        elif self._gen_t0 is None and new_pct < 100:
            self._gen_t0 = time.time()
            self._forge_time_taken = None
            self._provisional_time = None

        if self._phase not in (self.PHASE_GENERATING, self.PHASE_COMPLETE):
            self.set_phase(self.PHASE_GENERATING)

        self._pct = new_pct
        self._cur = new_cur
        self._total = new_total
        self._rate = info.get("rate")
        self._unit = info.get("unit") or "it/s"
        self._elapsed = info.get("elapsed")
        self._remaining = info.get("remaining")
        self._last_progress_at = time.time()

        if self._gen_t0 is None:
            self._gen_t0 = time.time()

        done = self._pct >= 100 or (
            self._total and self._cur is not None and self._cur >= self._total and self._total > 0
        )
        if done:
            # Freeze display time at sampling-complete; official Time taken may overwrite later
            if self._forge_time_taken is None and self._gen_t0 is not None:
                if self._provisional_time is None:
                    self._provisional_time = max(0.0, time.time() - self._gen_t0)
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

        if self._forge_time_taken is not None:
            secs = self._forge_time_taken
        elif self._phase == self.PHASE_GENERATING and self._gen_t0 is not None:
            secs = max(0.0, time.time() - self._gen_t0)
            self._provisional_time = secs
        elif getattr(self, "_provisional_time", None) is not None:
            secs = self._provisional_time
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

class ColorEditor(tk.Toplevel):
    """Pick accent, progress bar, and surface colors for the active theme."""

    def __init__(self, app: "NebulaLauncher"):
        super().__init__(app)
        self.app = app
        self.title("Nebula · Colors")
        self.configure(bg=NB["bg"])
        self.resizable(False, False)
        self.transient(app)

        tk.Label(
            self,
            text="Customize palette colors",
            bg=NB["bg"],
            fg=NB["text"],
            font=("Segoe UI Semibold", 11),
        ).pack(anchor="w", padx=16, pady=(14, 4))
        tk.Label(
            self,
            text="Click a color box to change it. Changes apply immediately and are saved with the theme.",
            bg=NB["bg"],
            fg=NB["text_dim"],
            font=("Segoe UI", 8),
        ).pack(anchor="w", padx=16, pady=(0, 10))

        body = tk.Frame(self, bg=NB["bg"])
        body.pack(fill="both", expand=True, padx=16, pady=(0, 8))

        self._swatches = {}
        overrides = dict(app.cfg.get("color_overrides") or {})

        for i, (key, label) in enumerate(COLOR_EDIT_KEYS):
            row = tk.Frame(body, bg=NB["bg"])
            row.grid(row=i // 2, column=i % 2, sticky="ew", padx=6, pady=4)
            tk.Label(
                row, text=label, bg=NB["bg"], fg=NB["text_muted"], font=("Segoe UI", 8), width=18, anchor="w"
            ).pack(side="left")
            # Click the swatch itself to open the system color picker
            sw = tk.Frame(
                row,
                bg=NB.get(key, "#888888"),
                width=36,
                height=22,
                highlightthickness=1,
                highlightbackground=NB["border_str"],
                cursor="hand2",
            )
            sw.pack(side="left", padx=(4, 6))
            sw.pack_propagate(False)
            self._swatches[key] = sw

            def _bind_swatch(widget, k):
                widget.bind("<Button-1>", lambda e, key=k: self._pick(key))
                widget.bind(
                    "<Enter>",
                    lambda e, w=widget: w.configure(highlightbackground=NB["accent"]),
                )
                widget.bind(
                    "<Leave>",
                    lambda e, w=widget: w.configure(highlightbackground=NB["border_str"]),
                )

            _bind_swatch(sw, key)

        foot = tk.Frame(self, bg=NB["bg"])
        foot.pack(fill="x", padx=16, pady=(8, 14))
        tk.Button(
            foot,
            text="Reset overrides",
            command=self._reset,
            bg=NB["btn"],
            fg=NB["text"],
            activebackground=NB["btn_hover"],
            relief="flat",
            font=("Segoe UI", 9),
            padx=10,
            pady=4,
            cursor="hand2",
            bd=0,
        ).pack(side="left")
        tk.Button(
            foot,
            text="Close",
            command=self.destroy,
            bg=NB["btn_primary"],
            fg="#ffffff",
            activebackground=NB["btn_pri_hov"],
            relief="flat",
            font=("Segoe UI", 9),
            padx=12,
            pady=4,
            cursor="hand2",
            bd=0,
        ).pack(side="right")

        self.update_idletasks()
        # Center on screen
        try:
            self.update_idletasks()
            w = self.winfo_reqwidth()
            h = self.winfo_reqheight()
            sw = self.winfo_screenwidth()
            sh = self.winfo_screenheight()
            x = max(0, (sw - w) // 2)
            y = max(0, (sh - h) // 2)
            self.geometry(f"+{x}+{y}")
        except Exception:
            pass
        # Match main window title-bar chrome to current theme (incl. Light)
        self.after(20, lambda: apply_window_chrome(self))
        self.after(120, lambda: apply_window_chrome(self))
        try:
            self.grab_set()
            self.focus_set()
        except Exception:
            pass

    def _pick(self, key: str):
        initial = NB.get(key, "#ffffff")
        color = colorchooser.askcolor(color=initial, title=f"Pick {key}", parent=self)
        if not color or not color[1]:
            return
        hex_color = color[1]
        overrides = dict(self.app.cfg.get("color_overrides") or {})
        overrides[key] = hex_color
        self.app.cfg["color_overrides"] = overrides
        apply_theme(self.app._theme_name, overrides)
        try:
            self._swatches[key].configure(bg=hex_color)
        except Exception:
            pass
        self.app._persist()
        self.app._rebuild_ui()
        # Re-open editor so it reflects new theme colors (optional: keep closed)
        # ColorEditor stays; swatches already updated for this key

    def _reset(self):
        self.app.cfg["color_overrides"] = {}
        apply_theme(self.app._theme_name, {})
        self.app._persist()
        self.destroy()
        self.app._rebuild_ui()


class NebulaLauncher(tk.Tk):
    def __init__(self):
        super().__init__()
        self.cfg = load_config()
        self._theme_name = apply_theme(
            self.cfg.get("theme", "Nebula"),
            self.cfg.get("color_overrides") or {},
        )
        self.cfg["theme"] = self._theme_name
        self.process: Optional[subprocess.Popen] = None
        self._stdout_log_file = None
        self._stdout_log_path = None
        self._stop_reader = threading.Event()
        self._line_queue: queue.Queue = queue.Queue()
        self._log_tail: deque[str] = deque(maxlen=2500)
        self._tray_icon = None
        self._is_running = False
        self._poll_job = None
        self._progress_line_active = False
        self._auto_started = False
        self._suppress_autolaunch = False  # True only for WebUI-triggered restarts
        self._webui_reloading = False
        self._forge_ready = False

        self._shutting_down = False
        self.title("Nebula · Forge Neo Launcher")
        geo = self.cfg.get("window_geometry") or "980x700"
        if not isinstance(geo, str) or "x" not in geo:
            geo = "980x700"
        try:
            self.geometry(geo)
        except Exception:
            self.geometry("980x700")
        self.minsize(760, 520)
        self.configure(bg=NB["bg"])
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        try:
            self._set_window_icon()
        except Exception:
            pass
        try:
            self._apply_dark_titlebar()
        except Exception:
            pass
        self._build_ui()
        self._apply_console_mode()
        self._update_status("Ready", NB["text_muted"])
        self.bind_all("<Button-1>", self._on_global_click, add="+")
        self.bind_all("<Button-3>", self._on_global_right_click, add="+")
        self.bind_all("<Control-Button-1>", self._on_global_right_click, add="+")
        # Also catch presses that some platforms report as ButtonPress
        self.bind_all("<ButtonPress-1>", self._on_any_press_dismiss, add="+")
        self.bind("<Configure>", self._on_root_configure_dismiss, add="+")
        self.bind("<Unmap>", lambda e: ThemedPopup.dismiss_active(), add="+")
        self.after(150, self._validate_root)
        self.after(40, self._drain_queue)
        self.after(200, self._apply_dark_titlebar)
        self.after(500, self._maybe_auto_start)

    def _apply_dark_titlebar(self):
        """Make the OS title bar match the active theme palette (Windows 10/11)."""
        apply_window_chrome(self)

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
        header.pack(fill="x", padx=8, pady=(12, 2))
        left_h = tk.Frame(header, bg=NB["bg"])
        left_h.pack(side="left", fill="x", expand=True)
        tk.Label(
            left_h,
            text="Console wrapper  ·  replaces webui-user.bat",
            bg=NB["bg"],
            fg=NB["text_dim"],
            font=("Segoe UI", 8),
        ).pack(anchor="w")
        # Theme preset dropdown (ComfyUI-style)
        th = tk.Frame(header, bg=NB["bg"])
        th.pack(side="right")
        tk.Label(th, text="THEME", bg=NB["bg"], fg=NB["text_dim"], font=("Segoe UI", 8)).pack(
            side="left", padx=(0, 6)
        )
        if self._theme_name not in THEME_PRESETS:
            self._theme_name = "Nebula"
        self.theme_picker = ThemePicker(th, self._theme_name, on_change=self._on_theme_picked)
        self.theme_picker.pack(side="left")

        # Path + args under one collapsible settings section
        expanded = self.cfg.get("settings_panel_expanded")
        if expanded is None:
            # migrate older split keys
            expanded = bool(self.cfg.get("path_panel_expanded", True)) and bool(
                self.cfg.get("args_panel_expanded", True)
            )
        self.settings_panel = AccordionPanel(
            self,
            "LAUNCH SETTINGS",
            expanded=bool(expanded),
            on_toggle=self._on_settings_panel_toggle,
            bg=NB["panel"],
        )
        self.settings_panel.pack(fill="x", padx=8, pady=(14, 6))
        settings_body = self.settings_panel.body

        tk.Label(
            settings_body,
            text="FORGE NEO FOLDER",
            bg=NB["panel"],
            fg=NB["text_dim"],
            font=("Segoe UI", 8),
        ).pack(anchor="w", padx=12, pady=(4, 0))
        path_row = tk.Frame(settings_body, bg=NB["panel"])
        path_row.pack(fill="x", padx=12, pady=(4, 8))
        self.root_var = tk.StringVar(value=self.cfg["forge_root"])
        NebulaEntry(path_row, self.root_var).pack(side="left", fill="x", expand=True)
        NebulaButton(path_row, "Browse…", command=self._browse_root).pack(side="left", padx=(8, 0))

        tk.Label(
            settings_body,
            text="COMMANDLINE_ARGS",
            bg=NB["panel"],
            fg=NB["text_dim"],
            font=("Segoe UI", 8),
        ).pack(anchor="w", padx=12, pady=(4, 0))
        self.args_var = tk.StringVar(value=self.cfg["commandline_args"])
        NebulaEntry(settings_body, self.args_var).pack(fill="x", padx=12, pady=(4, 10))

        # Controls: checks left, buttons right
        ctrl = tk.Frame(self, bg=NB["bg"])
        ctrl.pack(fill="x", padx=8, pady=(10, 6))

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
            left, "Hide console", self.minimize_console_var, command=self._on_console_mode_toggle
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
        self.console_card.pack(fill="both", expand=True, padx=8, pady=(8, 8))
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

    def _on_settings_panel_toggle(self, expanded: bool):
        self.cfg["settings_panel_expanded"] = bool(expanded)
        self._persist()

    def _apply_console_mode(self, *, infer_phase: bool = True):
        """Switch between console and progress panel.

        infer_phase: when True, refresh hidden-console status from process state.
        When False (theme rebuild), leave phase alone so the caller can restore it.
        """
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
            if infer_phase:
                self._refresh_hidden_progress()
        else:
            self.console_title.configure(text="CONSOLE")
            self.console_subtitle.configure(text="  ·  Forge Neo output")
            if hasattr(self, "_console_wrap"):
                self._console_wrap.pack(fill="both", expand=True)
            else:
                self.console.pack(fill="both", expand=True)

    def _refresh_hidden_progress(self):
        """Keep the Hide-console progress panel aligned with Forge runtime state."""
        if not getattr(self, "minimize_console_var", None) or not self.minimize_console_var.get():
            return
        pp = getattr(self, "progress_panel", None)
        if pp is None:
            return
        phase = pp._phase
        if phase in (ProgressPanel.PHASE_GENERATING, ProgressPanel.PHASE_COMPLETE):
            # Still allow override when a WebUI reload begins
            if not getattr(self, "_webui_reloading", False):
                return
        # WebUI reload / process restart window — show even if process briefly exited
        if getattr(self, "_webui_reloading", False):
            if phase != ProgressPanel.PHASE_RESTARTING:
                pp.set_phase(ProgressPanel.PHASE_RESTARTING)
            return
        if not self._is_running:
            if phase != ProgressPanel.PHASE_STOPPED:
                pp.set_phase(ProgressPanel.PHASE_IDLE)
            return
        if getattr(self, "_forge_ready", False):
            if phase not in (
                ProgressPanel.PHASE_READY,
                ProgressPanel.PHASE_GENERATING,
                ProgressPanel.PHASE_COMPLETE,
            ):
                pp.set_phase(ProgressPanel.PHASE_READY)
            return
        if phase not in (ProgressPanel.PHASE_STARTING, ProgressPanel.PHASE_RESTARTING):
            pp.set_phase(ProgressPanel.PHASE_STARTING)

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
        """Dismiss popups; clicking outside an Entry resets focus border."""
        # Close theme / context popups when clicking anywhere in the app
        try:
            pop = ThemedPopup._active
            if pop is not None:
                if time.time() - getattr(pop, "_opened_at", 0) >= getattr(pop, "_grace_s", 0.4):
                    if not pop._is_event_on_popup(event):
                        ThemedPopup.dismiss_active()
        except Exception:
            ThemedPopup.dismiss_active()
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
        # Skip if a field just did Select All (needs focus to show highlight)
        try:
            if getattr(self, "_keep_entry_focus_until", 0) > time.time():
                return
        except Exception:
            pass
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

    def _on_any_press_dismiss(self, event):
        """Close open popups when pressing outside them (in or out of the app)."""
        try:
            pop = ThemedPopup._active
            if pop is None:
                return
            # Same mouse-down that opened the popup must not close it
            if time.time() - getattr(pop, "_opened_at", 0) < getattr(pop, "_grace_s", 0.4):
                return
            if pop._is_event_on_popup(event):
                return
            ThemedPopup.dismiss_active()
        except Exception:
            ThemedPopup.dismiss_active()

    def _on_root_configure_dismiss(self, event):
        """Close popups when the main window is moved or resized."""
        if event.widget is not self:
            return
        pop = ThemedPopup._active
        if pop is None:
            return
        if time.time() - getattr(pop, "_opened_at", 0) < getattr(pop, "_grace_s", 0.4):
            return
        ThemedPopup.dismiss_active()

    def _is_under_nebula_entry(self, w) -> bool:
        parent = getattr(w, "master", None)
        for _ in range(8):
            if parent is None:
                break
            if isinstance(parent, NebulaEntry):
                return True
            parent = getattr(parent, "master", None)
        return isinstance(w, NebulaEntry)

    def _on_global_right_click(self, event):
        """App-wide context menu; text fields keep cut/copy/paste (not Color menu)."""
        w = event.widget

        # NebulaEntry / Entry: widget-level binding owns the menu. Do not dismiss
        # their popup and do not open the Color menu.
        if isinstance(w, tk.Entry) or self._is_under_nebula_entry(w):
            return "break"

        # If a popup is already open, close it instead of stacking (unless click is on it)
        try:
            if ThemedPopup._active is not None:
                if not ThemedPopup._active._is_event_on_popup(event):
                    ThemedPopup.dismiss_active()
                else:
                    return "break"
        except Exception:
            ThemedPopup.dismiss_active()

        # Console / any Text widget: cut/copy/paste/select all
        if isinstance(w, tk.Text):
            try:
                has_sel = bool(w.tag_ranges("sel"))
            except Exception:
                has_sel = False
            try:
                clip = self.clipboard_get()
            except Exception:
                clip = ""
            state = str(w.cget("state"))
            editable = state != "disabled"

            def cut():
                if has_sel and editable:
                    w.event_generate("<<Cut>>")

            def copy():
                if has_sel:
                    w.event_generate("<<Copy>>")

            def paste():
                if editable:
                    w.configure(state="normal")
                    w.event_generate("<<Paste>>")
                    if state == "disabled":
                        w.configure(state="disabled")

            def select_all():
                was = str(w.cget("state"))
                w.configure(state="normal")
                w.tag_add("sel", "1.0", "end-1c")
                if was == "disabled":
                    w.configure(state="disabled")

            menu = make_themed_menu(self, event.x_root, event.y_root)
            menu.add_command(label="Cut", command=cut, state=("normal" if has_sel and editable else "disabled"))
            menu.add_command(label="Copy", command=copy, state=("normal" if has_sel else "disabled"))
            menu.add_command(label="Paste", command=paste, state=("normal" if editable and clip else "disabled"))
            menu.add_separator()
            menu.add_command(label="Select All", command=select_all)
            menu.show()
            return "break"

        menu = make_themed_menu(self, event.x_root, event.y_root)
        menu.add_command(label="Color…", command=self._open_color_window)
        menu.add_separator()
        menu.add_label("Theme presets")
        for name in THEME_PRESETS:
            mark = "✓  " if name == getattr(self, "_theme_name", "") else ""
            menu.add_command(
                label=f"{mark}{name}",
                command=lambda n=name: self._apply_theme_name(n, clear_overrides=True),
            )
        menu.show()

    def _on_theme_picked(self, name: str):
        """Callback from ThemePicker menu."""
        name = (name or "").strip()
        if not name or name not in THEME_PRESETS:
            return
        if name == self._theme_name and not (self.cfg.get("color_overrides") or {}):
            return
        # Defer one tick so the popup menu can close cleanly
        self.after(10, lambda n=name: self._apply_theme_name(n, clear_overrides=True))

    def _apply_theme_name(self, name: str, clear_overrides: bool = False):
        name = (name or "").strip()
        if name not in THEME_PRESETS:
            name = "Nebula"
        if clear_overrides:
            self.cfg["color_overrides"] = {}
        resolved = apply_theme(name, self.cfg.get("color_overrides") or {})
        self._theme_name = resolved
        self.cfg["theme"] = resolved
        try:
            self._log(f"◈  Theme → {resolved}", "accent")
        except Exception:
            pass
        self._persist()
        self._rebuild_ui()

    def _snapshot_progress_state(self) -> dict | None:
        """Capture minimized-console progress UI so theme rebuild can restore it."""
        try:
            pp = self.progress_panel
        except Exception:
            return None
        try:
            subtitle = pp.subtitle.cget("text")
        except Exception:
            subtitle = ""
        return {
            "phase": getattr(pp, "_phase", ProgressPanel.PHASE_IDLE),
            "subtitle": subtitle,
            "pct": getattr(pp, "_pct", 0),
            "cur": getattr(pp, "_cur", None),
            "total": getattr(pp, "_total", None),
            "rate": getattr(pp, "_rate", None),
            "unit": getattr(pp, "_unit", "it/s"),
            "elapsed": getattr(pp, "_elapsed", None),
            "remaining": getattr(pp, "_remaining", None),
            "gen_t0": getattr(pp, "_gen_t0", None),
            "forge_time_taken": getattr(pp, "_forge_time_taken", None),
        }

    def _restore_progress_state(self, snap: dict | None):
        if not snap:
            return
        try:
            pp = self.progress_panel
        except Exception:
            return
        phase = snap.get("phase") or ProgressPanel.PHASE_IDLE
        detail = snap.get("subtitle") or ""
        # Restore phase first (shows chrome for generating/complete)
        pp.set_phase(phase, detail=detail if phase != ProgressPanel.PHASE_STARTING else "")
        # Put back numeric / timer state
        pp._pct = float(snap.get("pct") or 0)
        pp._cur = snap.get("cur")
        pp._total = snap.get("total")
        pp._rate = snap.get("rate")
        pp._unit = snap.get("unit") or "it/s"
        pp._elapsed = snap.get("elapsed")
        pp._remaining = snap.get("remaining")
        pp._gen_t0 = snap.get("gen_t0")
        pp._forge_time_taken = snap.get("forge_time_taken")
        if phase in (ProgressPanel.PHASE_GENERATING, ProgressPanel.PHASE_COMPLETE):
            try:
                pp.pct_lbl.configure(text=f"{pp._pct:.0f}%")
                if pp._cur is not None and pp._total is not None:
                    pp.steps_lbl.configure(text=f"{pp._cur} / {pp._total}")
                if pp._rate is not None:
                    pp.rate_lbl.configure(text=f"{pp._rate:.2f} {pp._unit}")
                else:
                    pp.rate_lbl.configure(text=f"— {pp._unit}")
                if pp._forge_time_taken is not None:
                    secs = pp._forge_time_taken
                elif phase == ProgressPanel.PHASE_COMPLETE:
                    secs = _parse_time_to_seconds(pp._elapsed) or 0.0
                    pp._forge_time_taken = secs
                elif pp._gen_t0 is not None and phase == ProgressPanel.PHASE_GENERATING:
                    secs = max(0.0, time.time() - pp._gen_t0)
                else:
                    secs = _parse_time_to_seconds(pp._elapsed) or 0.0
                pp.time_lbl.configure(text=format_elapsed(secs))
                pp._redraw_bar()
            except Exception:
                pass
            if phase == ProgressPanel.PHASE_COMPLETE:
                pp.title.configure(text="Generation complete", fg=NB["success"])
                if detail:
                    pp.subtitle.configure(text=detail)
            elif phase == ProgressPanel.PHASE_GENERATING:
                pp.title.configure(text="Generating…", fg=NB["accent"])
        elif phase == ProgressPanel.PHASE_STARTING:
            # set_phase already starts spin
            if detail and detail not in getattr(pp, "_SPIN_FRAMES", ()):
                pass
        elif phase == ProgressPanel.PHASE_READY:
            pp.title.configure(text="Forge Ready", fg=NB["success"])
            pp.subtitle.configure(text=detail or "Waiting for a generation")

    def _rebuild_ui(self):
        """Recreate widgets so the new palette is applied."""
        log_snapshot = ""
        try:
            log_snapshot = self.console.get("1.0", "end-1c")
        except Exception:
            pass
        min_console = False
        try:
            min_console = self.minimize_console_var.get()
        except Exception:
            min_console = self.cfg.get("minimize_console", False)

        # Keep progress view in the same state after a theme switch
        progress_snap = self._snapshot_progress_state() if min_console else None

        for child in list(self.winfo_children()):
            try:
                child.destroy()
            except Exception:
                pass

        self.configure(bg=NB["bg"])
        self._build_ui()
        self.cfg["minimize_console"] = min_console
        try:
            self.minimize_console_var.set(min_console)
        except Exception:
            pass
        # Do not infer Starting… — restore the real prior phase below
        self._apply_console_mode(infer_phase=False)
        if min_console:
            self._restore_progress_state(progress_snap)
        self._apply_dark_titlebar()
        self._style_nebula_scrollbar()
        if self._is_running:
            try:
                self.start_btn.configure(state="disabled")
                self.stop_btn.configure(state="normal")
                self.restart_btn.configure(state="normal")
            except Exception:
                pass
        if log_snapshot:
            try:
                self.console.configure(state="normal")
                self.console.delete("1.0", "end")
                self.console.insert("end", log_snapshot)
                self.console.see("end")
                self.console.configure(state="disabled")
            except Exception:
                pass

    def _open_color_window(self):
        ColorEditor(self)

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

    def _gradio_time_path(self) -> Path | None:
        try:
            root = Path(self.root_var.get().strip())
            return nebula_time_file(root)
        except Exception:
            return None

    def _read_gradio_p_time(self) -> float | None:
        """Read elapsed seconds written by the Gradio wrap_gradio_call hook (same as p.time)."""
        path = self._gradio_time_path()
        if path is None or not path.is_file():
            return None
        try:
            # Only accept a fresh write from the current generation window
            mtime = path.stat().st_mtime
            pp = self.progress_panel
            if pp._gen_t0 is not None and mtime + 0.05 < pp._gen_t0:
                return None
            raw = path.read_text(encoding="utf-8").strip()
            if not raw:
                return None
            secs = float(raw)
            if secs <= 0 or secs > 86400:
                return None
            return secs
        except Exception:
            return None

    def _apply_official_gen_time(self, taken: float, *, source: str = "") -> None:
        pp = self.progress_panel
        pp._forge_time_taken = taken
        pp._provisional_time = taken
        try:
            if pp._phase != ProgressPanel.PHASE_COMPLETE:
                pp.set_phase(ProgressPanel.PHASE_COMPLETE)
            pp.title.configure(text="Generation complete", fg=NB["success"])
            pp.time_lbl.configure(text=format_elapsed(taken))
            pp.progress_chrome.pack()
        except Exception:
            pass
        self._update_status(f"Complete  ·  {format_elapsed(taken)}", NB["success"])

    def _scan_official_gen_time(self):
        """Prefer Gradio p.time (hook file), then console 'Time taken:'."""
        pp = getattr(self, "progress_panel", None)
        if pp is None:
            return
        if pp._phase not in (ProgressPanel.PHASE_COMPLETE, ProgressPanel.PHASE_GENERATING):
            return

        # 1) Exact Gradio job elapsed (matches WebUI <p class="time">)
        taken = self._read_gradio_p_time()
        if taken is not None:
            # Always take newer/larger official samples during the same job
            if pp._forge_time_taken is None or abs(taken - pp._forge_time_taken) > 0.05:
                self._apply_official_gen_time(taken, source="gradio")
            return

        if pp._forge_time_taken is not None:
            return

        # 2) Console fallback
        best = None
        try:
            for line in self._log_tail:
                t = parse_time_taken(line)
                if t is not None:
                    best = t
        except Exception:
            pass
        if best is None:
            try:
                buf = self.console.get("1.0", "end")
                for line in buf.splitlines()[-200:]:
                    t = parse_time_taken(line)
                    if t is not None:
                        best = t
            except Exception:
                pass
        if best is not None:
            self._apply_official_gen_time(best, source="console")

    def _handle_log_line(self, text: str):
        """Update minimized-console phase + progress from any log line."""
        try:
            # Only while actively generating — not after complete (avoids extending timers)
            if self.progress_panel._phase == ProgressPanel.PHASE_GENERATING:
                self.progress_panel._last_progress_at = time.time()
        except Exception:
            pass
        # Official Forge duration (modules.timer → "Time taken: 3.5 sec.")
        taken = parse_time_taken(text)
        if taken is not None:
            # Official console "Time taken:" — authoritative final duration
            pp = self.progress_panel
            pp._forge_time_taken = taken
            pp._provisional_time = taken
            try:
                pp.time_lbl.configure(text=format_elapsed(taken))
                if pp._phase != ProgressPanel.PHASE_COMPLETE:
                    pp.set_phase(ProgressPanel.PHASE_COMPLETE)
                else:
                    pp.title.configure(text="Generation complete", fg=NB["success"])
            except Exception:
                pass
            if pp._phase in (
                ProgressPanel.PHASE_GENERATING,
                ProgressPanel.PHASE_COMPLETE,
                ProgressPanel.PHASE_READY,
            ):
                # Preserve stats chrome; only refresh title if needed
                if pp._phase != ProgressPanel.PHASE_COMPLETE:
                    pp.set_phase(ProgressPanel.PHASE_COMPLETE)
                else:
                    try:
                        pp.title.configure(text="Generation complete", fg=NB["success"])
                        pp.time_lbl.configure(text=format_elapsed(taken))
                    except Exception:
                        pass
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
                    # Sampling finished before Forge prints official duration — scan console shortly after
                    for _ms in (200, 500, 1000, 1500, 2500, 4000, 6000):
                        self.after(_ms, self._scan_official_gen_time)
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

        # In-UI reload / soft restart (process may stay alive)
        reload_markers = (
            "reloading ui",
            "reload ui",
            "restarting ui",
            "restarting server",
            "reloading...",
            "reloading extensions",
            "closing server",
            "shutting down",
            "server closed",
            "restart requested",
            "exiting...",
        )
        if any(m in low for m in reload_markers):
            if self._is_running or getattr(self, "_webui_reloading", False):
                self._webui_reloading = True
                self._forge_ready = False
                if self.progress_panel._phase not in (
                    ProgressPanel.PHASE_RESTARTING,
                    ProgressPanel.PHASE_STARTING,
                ):
                    self.progress_panel.set_phase(ProgressPanel.PHASE_RESTARTING)
                    self._update_status("Restarting Forge…", NB["accent"])
                try:
                    self._refresh_hidden_progress()
                except Exception:
                    pass
            # do not return — ready markers on same line are unlikely

        # Forge finished loading / server is up
        ready_markers = (
            "running on local url",
            "running on public url",
            "startup time:",
            "startup complete",
            "model loaded",
            "application startup complete",
            "uvicorn running",
            "to create a public link",
        )
        if any(m in low for m in ready_markers):
            self._forge_ready = True
            self._webui_reloading = False
            if self.progress_panel._phase in (
                ProgressPanel.PHASE_STARTING,
                ProgressPanel.PHASE_RESTARTING,
                ProgressPanel.PHASE_IDLE,
                ProgressPanel.PHASE_STOPPED,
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
            "loading model",
            "load weights",
            "sampling:",
            "total progress",
            "steps:",
        )
        # Arm timer at the start of the Gradio job (includes first-load), once per run
        if self.progress_panel._phase in (
            ProgressPanel.PHASE_READY,
            ProgressPanel.PHASE_COMPLETE,
            ProgressPanel.PHASE_IDLE,
        ):
            if any(m in low for m in job_start_markers):
                pp = self.progress_panel
                if pp._gen_t0 is None:
                    pp._gen_t0 = time.time()
                    pp._forge_time_taken = None
                    pp._provisional_time = None
                    try:
                        tp = self._gradio_time_path()
                        if tp is not None and tp.is_file():
                            tp.unlink()
                    except Exception:
                        pass
                if pp._phase != ProgressPanel.PHASE_GENERATING:
                    pp.set_phase(ProgressPanel.PHASE_GENERATING)
                    self._update_status("Generating…", NB["accent"])

    def _drain_queue(self):
        """Pump subprocess output into the UI without blocking the main thread.

        Model loads can emit thousands of lines at once. Processing the entire
        queue in one callback freezes Tk — limit work per tick and skip Text
        widget updates when the console is hidden.
        """
        hide = False
        try:
            hide = bool(self.minimize_console_var.get())
        except Exception:
            pass

        # More items per tick when hidden (no Text widget cost)
        budget = 80 if hide else 30
        processed = 0
        # Batch console writes: one state flip + one see() per tick
        console_batch: list[tuple[str, str]] = []
        need_overwrite = None  # (text, tag) last CR wins in this batch
        need_newline = False

        try:
            while processed < budget:
                item = self._line_queue.get_nowait()
                processed += 1
                kind = item[0]
                if kind == "write":
                    text = item[1]
                    try:
                        self._log_tail.append(text)
                    except Exception:
                        pass
                    self._handle_log_line(text)
                    if not hide:
                        tag = tag_for_text(text)
                        if self._progress_line_active and not text.startswith("\n"):
                            console_batch.append((text, tag if tag != "info" else "progress"))
                        else:
                            if self._progress_line_active and text.startswith("\n"):
                                self._progress_line_active = False
                            console_batch.append((text, tag))
                elif kind == "cr":
                    text = item[1]
                    try:
                        self._log_tail.append(text)
                    except Exception:
                        pass
                    self._handle_log_line(text)
                    if not hide:
                        need_overwrite = (text, tag_for_text(text) if text else "progress")
                elif kind == "nl":
                    if not hide:
                        need_newline = True
        except queue.Empty:
            pass

        if not hide:
            try:
                if need_overwrite is not None:
                    self._console_overwrite_line(need_overwrite[0], need_overwrite[1])
                if need_newline:
                    self._console_newline()
                if console_batch:
                    self.console.configure(state="normal")
                    if self._progress_line_active and console_batch:
                        # keep progress-line behavior simple for batches
                        pass
                    for chunk, tag in console_batch:
                        self.console.insert("end", chunk, tag)
                    self.console.see("end")
                    self.console.configure(state="disabled")
            except Exception:
                pass

        # If the queue is still backed up, reschedule ASAP so UI stays responsive
        pending = 0
        try:
            pending = self._line_queue.qsize()
        except Exception:
            pass
        # Pick up Gradio p.time as soon as the job hook writes it
        try:
            pp = self.progress_panel
            if pp._phase in (ProgressPanel.PHASE_GENERATING, ProgressPanel.PHASE_COMPLETE):
                if pp._phase == ProgressPanel.PHASE_COMPLETE or (
                    pp._pct is not None and pp._pct >= 99
                ):
                    taken = self._read_gradio_p_time()
                    if taken is not None and (
                        pp._forge_time_taken is None or abs(taken - (pp._forge_time_taken or 0)) > 0.05
                    ):
                        self._apply_official_gen_time(taken, source="gradio")
        except Exception:
            pass

        delay = 1 if pending > 0 else 33
        self._poll_job = self.after(delay, self._drain_queue)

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
        try:
            self.cfg["forge_root"] = self.root_var.get().strip()
            self.cfg["commandline_args"] = self.args_var.get().strip()
            self.cfg["start_on_launch"] = self.start_on_launch_var.get()
            self.cfg["minimize_to_tray_on_start"] = self.tray_on_start_var.get()
            self.cfg["minimize_console"] = self.minimize_console_var.get()
        except Exception:
            pass
        try:
            if hasattr(self, "settings_panel"):
                self.cfg["settings_panel_expanded"] = self.settings_panel.expanded
        except Exception:
            pass
        self.cfg["theme"] = getattr(self, "_theme_name", self.cfg.get("theme", "Nebula"))
        self.cfg.setdefault("color_overrides", {})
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
        if self._suppress_autolaunch:
            # Strip browser-launch flags so Forge keeps the existing WebUI tab
            stripped = []
            skip_next = False
            for a in args:
                if skip_next:
                    skip_next = False
                    continue
                al = a.lower()
                if al in ("--autolaunch", "--auto-launch", "--inbrowser", "--in-browser"):
                    continue
                if al.startswith("--autolaunch=") or al.startswith("--auto-launch="):
                    continue
                stripped.append(a)
            args = stripped
            self._suppress_autolaunch = False
        env = build_venv_env(root, python)
        cmd = [str(python), "-u", str(launch)] + args
        # Ensure tmp exists so Forge can write the restart flag
        try:
            (root / "tmp").mkdir(parents=True, exist_ok=True)
            # Clear a stale restart flag from a previous run
            stale = root / "tmp" / "restart"
            if stale.is_file():
                stale.unlink()
        except Exception:
            pass

        self._log("─" * 60, "dim")
        self._log(f"▶  {' '.join(cmd)}", "accent")
        self._log(f"   cwd: {root}", "dim")
        self._log("─" * 60, "dim")

        try:
            # Embedded console: capture stdout in-process.
            # CREATE_NO_WINDOW is avoided — it is a common source of 0xC0000005
            # (3221225477) in CUDA apps. CREATE_NEW_CONSOLE + SW_HIDE still gives
            # a console subsystem process without a visible window.
            self._stdout_log_path = None
            self._stdout_log_file = None
            (root / "tmp").mkdir(parents=True, exist_ok=True)

            popen_kwargs = dict(
                args=cmd,
                cwd=str(root),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                stdin=subprocess.PIPE,
                env=env,
                bufsize=0,
            )
            if sys.platform == "win32":
                flags = subprocess.CREATE_NEW_PROCESS_GROUP
                # Prefer a hidden console over CREATE_NO_WINDOW (CUDA-safe)
                if hasattr(subprocess, "CREATE_NEW_CONSOLE"):
                    flags |= subprocess.CREATE_NEW_CONSOLE
                popen_kwargs["creationflags"] = flags
                si = subprocess.STARTUPINFO()
                si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                si.wShowWindow = 0  # SW_HIDE — no visible console window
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
        if not self._webui_reloading:
            self._forge_ready = False
        if self._webui_reloading:
            self._update_status("Restarting Forge…", NB["accent"])
            self.progress_panel.set_phase(ProgressPanel.PHASE_RESTARTING)
        else:
            self._update_status("Starting Forge…", NB["accent"])
            self.progress_panel.set_phase(ProgressPanel.PHASE_STARTING)
        try:
            self._refresh_hidden_progress()
        except Exception:
            pass

        threading.Thread(target=self._reader_thread, daemon=True).start()
        threading.Thread(target=self._watchdog_thread, daemon=True).start()
        self.after(0, self._update_tray_menu)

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
                chunk = self.process.stdout.read(16384)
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
                    elif ord(ch) == 8:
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
        try:
            if self.process is not None and self.process.poll() is not None:
                self.after(0, self._on_process_ended)
        except Exception:
            self.after(0, self._on_process_ended)

    def _watchdog_thread(self):
        if not self.process:
            return
        self.process.wait()
        self.after(0, self._on_process_ended)

    def _restart_flag_path(self) -> Path:
        """Forge writes tmp/restart then os._exit(0) when Restart is used in the WebUI."""
        root = Path(self.root_var.get().strip() if hasattr(self, "root_var") else self.cfg.get("forge_root", ""))
        return root / "tmp" / "restart"

    def _consume_restart_flag(self) -> bool:
        """Return True if Forge requested a restart (and clear the flag file)."""
        flag = self._restart_flag_path()
        try:
            if flag.is_file():
                try:
                    flag.unlink()
                except Exception:
                    pass
                return True
        except Exception:
            pass
        return False

    def _on_process_ended(self):
        if not self._is_running:
            return
        code = self.process.returncode if self.process else "?"
        # WebUI "Restart" creates tmp/restart then exits with code 0
        wants_restart = self._consume_restart_flag()

        was_starting = (
            self.progress_panel._phase == ProgressPanel.PHASE_STARTING
            or (isinstance(code, int) and code not in (0, None) and not self.progress_panel._phase == ProgressPanel.PHASE_READY)
        )
        self._is_running = False
        self._stop_reader.set()
        self.pid_var.set("")
        self.process = None
        try:
            f = getattr(self, "_stdout_log_file", None)
            if f is not None:
                f.close()
            self._stdout_log_file = None
        except Exception:
            pass

        if wants_restart:
            self._log("↻  Forge requested restart — starting again…", "accent")
            self._log("   (WebUI reload — browser will not be opened again)", "dim")
            self._update_status("Restarting Forge…", NB["accent"])
            # Existing browser tab shows the reload screen; do not --autolaunch a new one
            self._suppress_autolaunch = True
            self._webui_reloading = True
            self._forge_ready = False
            self.progress_panel.set_phase(ProgressPanel.PHASE_RESTARTING)
            try:
                self._refresh_hidden_progress()
            except Exception:
                pass
            try:
                self.start_btn.configure(state="disabled")
                self.stop_btn.configure(state="disabled")
                self.restart_btn.configure(state="disabled")
            except Exception:
                pass
            self.after(0, self._update_tray_menu)
            self.after(1200, self._start)
            return

        self._forge_ready = False
        self._webui_reloading = False
        self._log(f"■  Process exited (code {code})", "warn" if code else "success")
        self._update_status(f"Stopped · exit {code}", NB["text_muted"])
        self.start_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")
        self.restart_btn.configure(state="disabled")
        self.after(0, self._update_tray_menu)
        try:
            self._refresh_hidden_progress()
        except Exception:
            pass
        if self.minimize_console_var.get():
            if was_starting or (isinstance(code, int) and code != 0):
                self.progress_panel.set_phase(
                    ProgressPanel.PHASE_STOPPED,
                    detail=f"Exited early (code {code}) — uncheck Hide console to see the log",
                )
            else:
                self.progress_panel.set_phase(ProgressPanel.PHASE_STOPPED)

    def _stop(self):
        if not self.process or self.process.poll() is not None:
            return
        self._log("■  Stopping…", "warn")
        self._update_status("Stopping…", NB["warning"])
        self._stop_reader.set()
        # Menu will fully unlock Start once process exit sets _is_running False;
        # nudge refresh now and again shortly after.
        self.after(0, self._update_tray_menu)
        self.after(800, self._update_tray_menu)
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

    def _tray_running(self) -> bool:
        """True only while the Forge child process is still alive."""
        try:
            if self.process is not None and self.process.poll() is None:
                return True
        except Exception:
            pass
        return bool(self._is_running)

    def _build_tray_menu(self):
        """Build a fresh tray menu so enabled states match current process state."""

        def on_show(icon, item):
            self.after(0, self._restore_from_tray)

        def on_start(icon, item):
            self.after(0, self._start)

        def on_stop(icon, item):
            self.after(0, self._stop)

        def on_restart(icon, item):
            self.after(0, self._restart)

        def on_browser(icon, item):
            self.after(0, self._open_browser)

        def on_quit(icon, item):
            self.after(0, self._quit_from_tray)

        # Callables are re-evaluated when the menu is shown (and after update_menu)
        def en_start(item):
            return not self._tray_running()

        def en_stop(item):
            return self._tray_running()

        def en_restart(item):
            return self._tray_running()

        return pystray.Menu(
            pystray.MenuItem("Show Launcher", on_show, default=True),
            pystray.MenuItem("Start Forge Neo", on_start, enabled=en_start),
            pystray.MenuItem("Stop", on_stop, enabled=en_stop),
            pystray.MenuItem("Restart", on_restart, enabled=en_restart),
            pystray.MenuItem("Open WebUI", on_browser),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Quit", on_quit),
        )

    def _update_tray_menu(self):
        """Refresh tray item enablement after Start/Stop/exit."""
        icon = getattr(self, "_tray_icon", None)
        if icon is None:
            return
        try:
            icon.menu = self._build_tray_menu()
            if hasattr(icon, "update_menu"):
                icon.update_menu()
        except Exception:
            pass

    def _create_tray(self):
        icon_img = load_pil_icon(64) or make_nebula_icon_image(64)
        menu = self._build_tray_menu()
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

    def _stop_tray(self):
        """Tear down the pystray icon so it cannot keep pythonw alive."""
        icon = getattr(self, "_tray_icon", None)
        self._tray_icon = None
        if icon is None:
            return
        try:
            icon.visible = False
        except Exception:
            pass
        try:
            icon.stop()
        except Exception:
            pass

    def _kill_forge_tree(self):
        """Ensure the Forge child process tree is gone on quit."""
        proc = getattr(self, "process", None)
        if proc is None:
            return
        try:
            if proc.poll() is not None:
                return
        except Exception:
            return
        pid = getattr(proc, "pid", None)
        try:
            self._stop_reader.set()
        except Exception:
            pass
        if pid and sys.platform == "win32":
            try:
                subprocess.run(
                    ["taskkill", "/PID", str(pid), "/T", "/F"],
                    capture_output=True,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                    timeout=10,
                )
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
        else:
            try:
                proc.terminate()
                proc.wait(timeout=3)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
        self.process = None
        self._is_running = False

    def _quit_from_tray(self):
        # pystray invokes this from its own thread — bounce to Tk, then hard-exit
        try:
            self.after(0, lambda: self._on_close(force=True))
        except Exception:
            self._on_close(force=True)

    def _on_close(self, force: bool = False):
        if getattr(self, "_shutting_down", False):
            return
        if self._is_running and not force:
            if not messagebox.askyesno(
                "Forge Neo is running",
                "Forge Neo is still running.\n\nStop it and quit?",
            ):
                return
        self._shutting_down = True
        try:
            self._persist()
        except Exception:
            pass
        try:
            if self._poll_job:
                self.after_cancel(self._poll_job)
        except Exception:
            pass
        self._poll_job = None
        try:
            self._stop_reader.set()
        except Exception:
            pass
        # Always kill Forge on quit so it cannot hold GPU/ports and confuse relaunch
        self._kill_forge_tree()
        self._stop_tray()
        try:
            ThemedPopup.dismiss_active()
        except Exception:
            pass
        try:
            self.destroy()
        except Exception:
            pass
        # pystray / worker threads can keep pythonw.exe alive with no window.
        # That makes the next double-click look like the app "opens and closes".
        try:
            os._exit(0)
        except Exception:
            sys.exit(0)


def _crash_log(msg: str) -> None:
    """Write startup/shutdown errors next to the script (pythonw has no console)."""
    try:
        path = resource_path("nebula_launcher_crash.log")
        with open(path, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S") + "  " + msg + "\n")
    except Exception:
        pass


def main():
    try:
        os.chdir(resource_path())
    except Exception as e:
        _crash_log(f"chdir failed: {e!r}")

    app = None
    try:
        app = NebulaLauncher()
    except Exception as e:
        import traceback
        tb = traceback.format_exc()
        _crash_log("startup failed:\n" + tb)
        try:
            root = tk.Tk()
            root.withdraw()
            messagebox.showerror(
                "Nebula Launcher — startup error",
                f"The launcher failed to start:\n\n{e}\n\n"
                f"Details were written to:\nnebula_launcher_crash.log",
            )
            root.destroy()
        except Exception:
            pass
        return

    try:
        app.mainloop()
    except Exception as e:
        import traceback
        _crash_log("mainloop error:\n" + traceback.format_exc())
    finally:
        try:
            if app is not None and not getattr(app, "_shutting_down", False):
                app._stop_tray()
                app._kill_forge_tree()
        except Exception as e:
            _crash_log(f"shutdown cleanup: {e!r}")
        # Always leave a clean process after the UI has run. Unexpected mainloop
        # end is logged; intentional quit sets _shutting_down in _on_close.
        if app is not None:
            if not getattr(app, "_shutting_down", False):
                _crash_log("mainloop ended without normal shutdown")
            try:
                os._exit(0)
            except Exception:
                pass


if __name__ == "__main__":
    main()
