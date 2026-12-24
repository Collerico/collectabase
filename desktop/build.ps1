# Portable Windows build.
# Requirements on the build machine: Python 3.14 (or 3.13) and Node.js.
# Run from anywhere:  powershell -ExecutionPolicy Bypass -File desktop\build.ps1

[CmdletBinding()]
param(
    [switch]$SkipFrontend,
    [switch]$SkipTests,
    [switch]$BuildInstaller,
    [string]$IsccPath = ""
)

$ErrorActionPreference = "Stop"
$Root = Split-Path $PSScriptRoot -Parent
$Venv = Join-Path $Root ".build\venv"
$Python = Join-Path $Venv "Scripts\python.exe"

function Invoke-Python([string[]]$Command, [string[]]$Arguments) {
    $exe = $Command[0]
    $prefix = @()
    if ($Command.Length -gt 1) {
        $prefix = $Command[1..($Command.Length - 1)]
    }
    & $exe @prefix @Arguments
}

function Find-Python {
    foreach ($candidate in @("py -3.14", "py -3.13", "python")) {
        $parts = $candidate.Split(" ")
        try {
            $version = Invoke-Python $parts @("-c", "import sys; print('.'.join(str(x) for x in sys.version_info[:2]))") 2>$null
            if ($version -and ([version]$version -ge [version]"3.13")) {
                return $parts
            }
        } catch {}
    }
    throw "Python 3.13+ not found. Install it from python.org and enable the 'py' launcher."
}

Write-Host "== Collectabase portable build =="
Write-Host "Repository: $Root"

$pythonCmd = Find-Python
Write-Host "Using Python: $($pythonCmd -join ' ')"

if (-not (Test-Path $Python)) {
    Write-Host "Creating build virtual environment..."
    Invoke-Python $pythonCmd @("-m", "venv", $Venv)
}

& $Python -m pip install --upgrade pip | Out-Null
Write-Host "Installing backend dependencies..."
& $Python -m pip install -r (Join-Path $Root "backend\requirements.txt")
Write-Host "Installing PyInstaller..."
& $Python -m pip install "pyinstaller>=6.10" pystray pillow

if (-not $SkipFrontend) {
    Write-Host "Building frontend..."
    Push-Location (Join-Path $Root "frontend")
    try {
        npm ci
        npm run build
    } finally {
        Pop-Location
    }
}

if (-not (Test-Path (Join-Path $Root "frontend\dist\index.html"))) {
    throw "frontend\dist is missing. Run without -SkipFrontend."
}

Write-Host "Packaging with PyInstaller..."
Push-Location $Root
try {
    & $Python -m PyInstaller --noconfirm --clean "desktop\collectabase.spec"
} finally {
    Pop-Location
}

$Output = Join-Path $Root "dist\Collectabase"
if (-not (Test-Path (Join-Path $Output "Collectabase.exe"))) {
    throw "Build finished without dist\Collectabase\Collectabase.exe"
}

Write-Host "Creating portable ZIP..."
$Zip = Join-Path $Root "dist\Collectabase-portable.zip"
if (Test-Path $Zip) { Remove-Item $Zip -Force }
Compress-Archive -Path $Output -DestinationPath $Zip

Write-Host ""
Write-Host "Done:"
Write-Host "  Folder : $Output"
Write-Host "  Zip    : $Zip"

if ($BuildInstaller) {
    $Iscc = $IsccPath
    if (-not $Iscc) {
        $candidates = @(
            (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe"),
            (Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"),
            (Join-Path $env:ProgramFiles "Inno Setup 6\ISCC.exe")
        )
        foreach ($candidate in $candidates) {
            if (Test-Path $candidate) { $Iscc = $candidate; break }
        }
        if (-not $Iscc) {
            $found = Get-Command ISCC.exe -ErrorAction SilentlyContinue
            if ($found) { $Iscc = $found.Source }
        }
    }
    if (-not (Test-Path $Iscc)) {
        throw "Inno Setup 6 not found. Pass -IsccPath '<full path to ISCC.exe>' or reinstall Inno Setup 6."
    }
    Write-Host "Building installer..."
    Push-Location $Root
    try {
        & $Iscc "desktop\collectabase.iss"
    } finally {
        Pop-Location
    }
    $Setup = Join-Path $Root "dist\CollectabaseSetup-1.1.1.exe"
    if (Test-Path $Setup) {
        Write-Host "  Setup  : $Setup"
    }
}
Write-Host ""
Write-Host "Smoke test:"
Write-Host "  powershell -ExecutionPolicy Bypass -File desktop\..\Collectabase-Windows-Test.ps1 -AppExe `"$Output\Collectabase.exe`" -DataDir `"$env:LOCALAPPDATA\Collectabase`""
