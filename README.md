<img width="896" height="552" alt="image" src="https://github.com/user-attachments/assets/3cd40e48-6681-4b85-9ea0-175e4520b1ea" />





# Nebula Forge Neo Launcher

Standalone Nebula themed GUI launcher for **Stable Diffusion WebUI Forge Neo**.

The Forge console runs **inside** this window — no separate terminal.

## Setup

1. Copy these files into your Forge Neo root (next to `launch.py`):

   - `NebulaForgeLauncher.pyw`
   - `nebula_icon.ico` (taskbar icon)
   - `favicon-32x32.png` (fallback / tray)

2. Double-click `NebulaForgeLauncher.pyw`.

3. Confirm the folder path, set `COMMANDLINE_ARGS` (e.g. `--uv --port 7860`), click **▶ Start**.

Forge log lines appear in the embedded console. Generation progress shows there as well when the console is minimized.

## Icons

| File | Used for |
|------|----------|
| `nebula_icon.ico` | Windows taskbar / title bar (`iconbitmap`) |
| `favicon-32x32.png` | Fallback window icon + tray |

**Note:** Explorer still shows the default Python icon for `.pyw` files (that is an OS file-association limit). While the app is running, the taskbar uses the Nebula icon. For a custom icon on the file itself, create a Windows shortcut and set its icon to `nebula_icon.ico`.

## System tray (optional)

To enable system tray functionality, go to to the same folder as the program, right click to open a CMD window and run this command:

```bat
pip install pystray Pillow
```

Then run Forge Neo Launcher and you can use **⬇ Tray** or enable **Minimize to tray on start**.

## Config

`nebula_launcher_config.json` is created next to the launcher (path, args, preferences, geometry).

## Behavior notes

- Uses `venv\Scripts\python.exe -u launch.py …` when a venv is present
- Sets `VIRTUAL_ENV` / PATH like activating the venv
- `PYTHONUNBUFFERED=1` + binary pipe reader so the log stays live and the pipe never blocks Forge
- **Stop** uses `taskkill /T` to end the whole process tree

