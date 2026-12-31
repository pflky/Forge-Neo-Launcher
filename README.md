# Forge Neo Launcher

<p align="center">
  <img width="762" alt="Forge Neo Launcher" src="https://github.com/user-attachments/assets/1ff80e85-e3b7-403d-a248-51429fbf4533" />
</p>

A standalone, themed GUI launcher for **[Stable Diffusion WebUI Forge Neo](https://github.com/Haoming02/sd-webui-forge-classic/tree/neo)**.

The Forge process runs **inside** this window — no separate terminal. Layout, colors, and fonts follow a Nebula-inspired design with additional theme presets and user customization options.

---

## Features

- **Embedded console** — full Forge log stream in-app (including generation progress lines)
- **Hide console mode** — compact status view with progress bar, steps, speed, and generation time
- **Start / Stop / Restart / Open UI / Tray** — process control without leaving the launcher
- **Update Forge** — download the latest `neo` branch commit and merge into your install
  - **Quick Update** — replace Forge files only; models, outputs, venv, and local data stay put
  - **Clean install & Backup** — delete `venv`, back up config files, then update and start Forge
- **Themes** — Nebula (default), Dark, Light, Nord, Obsidian, and more; persistent **Custom** theme via the color editor
- **Fonts** — separate UI and console font family/size controls
- **System tray** — minimize to tray, tray menu (Start / Stop / Restart / Open WebUI / Update Forge / Quit)
- **Launch options** — Start Forge on launch, Minimize to tray on launch, Hide console
- **Collapsible Launch Settings** — path and `COMMANDLINE_ARGS` behind a single accordion
- **Config persistence** — path, args, preferences, geometry, and theme saved next to the launcher

---

## Requirements

- **Windows**
- **Python 3.10+** (the same install you use for Forge is fine)
- Forge Neo folder with `launch.py` (and preferably a `venv`)

## System tray (optional)

To enable system tray functionality, go to to the same folder as the program, right click to open a CMD window and run this command:
```bat
pip install pystray Pillow
```
Then run Forge Neo Launcher and you can use ⬇ Tray or enable Minimize to tray on start.


## Setup

1. Copy these files into your **Forge Neo root** (next to `launch.py`):

   | File | Purpose |
   |------|---------|
   | `ForgeLauncher.pyw` | Main launcher |
   | `nebula_icon.ico` | Taskbar / window icon |
   | `favicon-32x32.png` | Fallback icon + tray |
   | `nebula_icon_64.png` | Higher-res tray asset |

2. Double-click **`ForgeLauncher.pyw`**.

3. Confirm the Forge folder path, adjust **COMMANDLINE_ARGS** if needed, then click **Start**.

Default args:

```text
--autolaunch --theme dark --no-prompt-history --reserve-vram 2 --disable-sage
```

---

## Updating Forge

<p align="center">
  <img width="762" alt="Update Forge dialog" src="https://github.com/user-attachments/assets/a27f9dae-b91f-4d0c-86c9-92ffa2708567" />
</p>


Use **Update Forge** (main window or system tray). The dialog shows the latest GitHub commit when online.

| Option | What it does |
|--------|----------------|
| **Quick Update** | Stops Forge if running, downloads the latest `neo` commit zip, merges into your install folder (existing matching files are replaced). **Models, outputs, venv, extensions data, and other local files are left alone.** |
| **Clean install & Backup** | Stops Forge, deletes `venv`, renames `config.json` / `ui-config.json` / `styles.csv` to `*.backup` (replacing any older backups of those files), downloads and merges the latest commit, then starts Forge so it can finish setup. **Models, outputs, and other local data are left alone.** Asks for confirmation before running. |

**If something breaks after an update**

1. Manually delete the `venv` folder and `config.json` / `ui-config.json` if needed, then start Forge so it can recreate a clean environment.
2. Check that installed **extensions** are compatible with the current Forge Neo version.

---

## System tray

After installing `pystray` and `Pillow`:

- Use the **Tray** button, or enable **Minimize to tray on launch**
- Tray menu: Start, Stop, Restart, Open WebUI, Update Forge, Quit
  
  Unavailable actions are dimmed based on whether Forge is running

---

## Themes, colors, and fonts

| Action | How |
|--------|-----|
| Switch preset | Theme dropdown, or right-click → theme name |
| Edit colors | Right-click → **Color…** (includes progress bar colors and **Hide accent bars**) |
| Custom theme | Saving color changes stores a single **Custom** theme in the config |
| Fonts | Right-click → **Font…** — UI font (left) and Console font (right) |

---

## Config

`ForgeLauncher.config` is created next to the launcher. It stores:

- Forge root path and `COMMANDLINE_ARGS`
- Theme, custom colors, font settings
- Launch checkboxes (Start on launch, tray on launch, hide console)
- Window geometry and UI preferences

---

## Icons

| File | Used for |
|------|----------|
| `nebula_icon.ico` | Windows taskbar / title bar |
| `favicon-32x32.png` | Fallback window icon + tray |
| `nebula_icon_64.png` | Tray / larger surfaces |

**Note:** File Explorer may still show the default Python icon for `.pyw` files (Windows file-association limit). While the app is running, the taskbar uses the Nebula icon. For a custom icon on the file itself, create a shortcut and set its icon to `nebula_icon.ico`.

---

## Behavior notes

- Prefers `venv\Scripts\python.exe -u launch.py …` when a venv is present  
- Sets `VIRTUAL_ENV` / `PATH` like an activated venv  
- `PYTHONUNBUFFERED=1` with a non-blocking pipe reader so the log stays live  
- **Stop** ends the full process tree (`taskkill /T` on Windows)  
- WebUI **Restart** from inside Forge is detected so the launcher does not stay stuck in a stopped state or open an extra browser tab on reload  
- Console right-click: **Clear console**, **Copy console to clipboard**  
- Text fields support themed cut / copy / paste / select all / undo

---

## License

Use and modify freely with your Forge Neo setup. Forge Neo itself remains under its own upstream license.
