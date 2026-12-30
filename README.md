<img width="762" height="592" alt="image" src="https://github.com/user-attachments/assets/1ff80e85-e3b7-403d-a248-51429fbf4533" />

# Nebula Forge Neo Launcher

Standalone themed GUI launcher for **Stable Diffusion WebUI Forge Neo**.

The Forge console runs **inside** this window — no separate terminal.

## Setup

1. Copy the files into your Forge Neo root (next to `launch.py`):

2. Double-click `ForgeLauncher.pyw`.

3. Confirm the folder path, set `COMMANDLINE_ARGS` (e.g. `--uv --port 7860`), click **▶ Start**.

Forge log lines appear in the embedded console. Generation progress shows there as well when the console is hidden.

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

`ForgeLauncher.config` is created next to the launcher (path, args, preferences, geometry).

## Updating Forge

Simple option that takes the latest commit of Forge, downloads it, and replaces any existing files. After updating with this feature, if you encounter any issues it may be necessary for the user to manually delete the `/venv` folder and `ui-config.json` and `config.json` files from Forge's root folder, then starting Forge so install from scratch. This may not always be necessary, but some Forge updates can be big enough to cause bugs if a fresh install isn't done. 

This is not a pervasive update mechanism, it is merely a simple and quick one that works most of the time. This feature was limited because I didn't want to possibility for the user to lose important files if the program somehow crashed in the process of making changes to the install. 

<img width="762" height="592" alt="image" src="https://github.com/user-attachments/assets/e129da39-3984-4d0e-884d-41d4c0f55143" />


## Behavior notes

- Uses `venv\Scripts\python.exe -u launch.py …` when a venv is present
- Sets `VIRTUAL_ENV` / PATH like activating the venv
- `PYTHONUNBUFFERED=1` + binary pipe reader so the log stays live and the pipe never blocks Forge
- **Stop** uses `taskkill /T` to end the whole process tree

