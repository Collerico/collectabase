# Portable Windows build

This folder contains the desktop packaging for a local, Docker-free Collectabase on Windows 11. The Stable channel is the supported source; the Beta code can be built the same way but it is not distributed as a Windows package.

## What the build produces

- `dist\Collectabase\Collectabase.exe` — self-contained app with the Python runtime and the built frontend.
- `dist\Collectabase-portable.zip` — the same folder compressed.

The executable creates its data folder on first launch:

- default `%LOCALAPPDATA%\Collectabase`, or the folder passed with `--data-dir`;
- `games.db`, `uploads\`, `backups\`, `instance.json`, `collectabase.log` live there;
- the server listens only on `127.0.0.1`, default port `1337`, and moves to the next free port when busy;
- no Windows service, no autostart, no auto-update. The in-app **Quit** button stops the process. Closing the browser tab alone does not.
- the tray icon offers **Apri Collectabase** and **Esci**; Esci stops the server like the Quit button.

## Requirements on the build machine

- Windows 11
- Python 3.13 or newer (3.14 preferred) with the `py` launcher
- Node.js 20 or newer (26 recommended, same as CI)
- Git

The end user does not need Python, Node or Docker: everything is bundled.

## Build

```powershell
git clone https://github.com/Collerico/collectabase.git
cd collectabase
git switch feat/windows-desktop
powershell -ExecutionPolicy Bypass -File desktop\build.ps1
```

The script creates `.build\venv`, installs the backend requirements plus PyInstaller, builds the frontend with `npm ci && npm run build`, and packages the app. Re-running is incremental except for `npm ci`.

### Installer

With Inno Setup 6 installed (`winget install --id JRSoftware.InnoSetup -e --source winget`):

```powershell
powershell -ExecutionPolicy Bypass -File desktop\build.ps1 -BuildInstaller
```

The setup asks for the mode:

- **Standard**: application in `C:\Program Files\Collectabase`, data in `%LOCALAPPDATA%\Collectabase`.
- **Portable**: application and data in the chosen folder (`<folder>\data`), default `%LOCALAPPDATA%\Programs\Collectabase`. A warning appears when the folder looks like OneDrive.

The uninstaller asks whether to remove the data folder as well. The chosen data folder is written to `collectabase.paths` next to the executable and read by the launcher at every start.

## Run

```powershell
.\dist\Collectabase\Collectabase.exe
```

Useful switches:

```powershell
.\dist\Collectabase\Collectabase.exe --data-dir "D:\Collectabase" --port 1337 --no-browser
.\dist\Collectabase\Collectabase.exe --version
```

## Smoke test

```powershell
powershell -ExecutionPolicy Bypass -File .\Collectabase-Windows-Test.ps1 `
  -AppExe ".\dist\Collectabase\Collectabase.exe" `
  -DataDir "$env:LOCALAPPDATA\Collectabase"
```

The test script checks first launch, health, storage size, single instance, shutdown, persistence after restart and port fallback, then prints the report path.

## Known limits

- Unsigned executable: Windows shows the SmartScreen warning. Building from source is the recommended path for cautious users.
- One modalità per volta: standard and portable installs keep separate data folders. To switch, create a backup in Settings, uninstall or delete the folder, install the other mode, then restore the backup.
- Do not keep `games.db` in a folder synced by OneDrive, Dropbox or similar: SQLite locking conflicts with cloud sync.
- Console fallback images (`backend/static/console-fallbacks`, about 437 MB of PNGs) are included in the package, so the portable folder is large even before compression.
