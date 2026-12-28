# Collectabase on Windows

Collectabase runs on Windows 11 without Docker. The setup offers two installation modes:

| Mode | Application | Data |
|------|-------------|------|
| Standard | `C:\Program Files\Collectabase` | `%LOCALAPPDATA%\Collectabase` |
| Portable | folder chosen in the wizard (default `%LOCALAPPDATA%\Programs\Collectabase`) | `<folder>\data` |

The installer requests administrator approval. Standard mode installs the application in Program Files; portable mode keeps the application and its data in the folder you choose. Setup adds a Start menu entry and can add a desktop shortcut.

The app serves only on `127.0.0.1`: it starts on port 1337 and moves to the next free port when that one is busy. Stop the server with the **Quit** button in the top-right corner or with the tray icon → **Exit**. Closing the browser tab alone does not stop it.

The data folder contains `games.db`, `uploads\`, `backups\`, `instance.json` and `collectabase.log`. Keep it in a local folder that is not actively synchronized: OneDrive or another sync service can lock files or damage a SQLite database. The installer warns when the chosen path contains “OneDrive”, but it may not detect other synchronized folders. Before uninstalling, copy any backup ZIP you want to keep outside the data folder.

## Unsigned installer

The setup executable is not code-signed. Windows SmartScreen can therefore show “Windows protected your PC”; this warning is expected and does not confirm that the file is safe. Download the installer only from this repository's Releases and compare its SHA-256 with the checksum published next to the download.

The cautious option is to build the installer yourself from this source tree. End users who run the setup do not need Python, Node.js or Inno Setup; those tools are required only for building:

- Windows 11
- Python 3.13 or newer
- Node.js 20 or newer
- Inno Setup 6 (`winget install --id JRSoftware.InnoSetup -e --source winget`)

```powershell
git clone https://github.com/Collerico/collectabase.git
cd collectabase
powershell -ExecutionPolicy Bypass -File desktop\build.ps1 -BuildInstaller
```

The script builds the frontend, bundles the Python runtime and writes `dist\CollectabaseSetup-<version>.exe`.

## Switching between modes

There is no automatic migration between standard and portable installations. To switch:

1. In Settings, create a full backup and copy the backup ZIP to a location outside the app's data folder.
2. Uninstall the current mode. If the uninstaller asks whether to remove the data folder, answer according to the files you still need; the copied backup ZIP is unaffected.
3. Install the other mode.
4. In Settings, restore the backup ZIP.

Standard installations share the application in Program Files, but each Windows user has a separate data folder in `%LOCALAPPDATA%`. There is no multi-user account system.

## Login

Since version 1.2.0 the Windows build includes the optional single-user login. By default the app opens without credentials. To require the login, set the environment variable before starting the app, for example from PowerShell:

```powershell
$env:COLLECTABASE_REQUIRE_LOGIN = "true"
.\Collectabase.exe
```

On the first start with the gate enabled, the app shows a setup page to create the only account; only a salted scrypt hash is stored in `games.db`.

To reset a forgotten password from the installed folder:

```powershell
.\Collectabase.exe --data-dir "<your data folder>" --reset-password
```

This starts a short prompt that asks for a new password, updates the existing account and invalidates all sessions.

## Limitations

- No auto-update and no background service. Start the app from its icon and update it by running a newer setup.
- The package includes the console artwork (about 437 MB of images), which makes the installed folder large.
