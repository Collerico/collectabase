<#
Collectabase Windows smoke test
Runs on Windows 11 with PowerShell 5.1 or pwsh 7+.

Contract assumed for the desktop build:
  Collectabase.exe --data-dir <dir> --port <n> --no-browser
  <dir>\instance.json -> {"port": 1337, "url": "http://127.0.0.1:1337"} written at startup
  GET  /api/health          -> JSON with status/version
  GET  /api/settings/info   -> JSON with db_size_bytes, total_items
  POST /api/system/shutdown -> 200 and the process exits within 10 s

Usage:
  powershell -ExecutionPolicy Bypass -File .\Collectabase-Windows-Test.ps1 `
      -AppExe "C:\Program Files\Collectabase\Collectabase.exe" `
      -DataDir "$env:LOCALAPPDATA\Collectabase"

Optional:
  -Installer <setup.exe>  print SHA-256 and size
  -SkipPortFallback       skip the occupied-port test
#>

[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$AppExe,
    [Parameter(Mandatory = $false)][string]$DataDir = "$env:LOCALAPPDATA\Collectabase",
    [Parameter(Mandatory = $false)][string]$Installer = "",
    [Parameter(Mandatory = $false)][int]$DefaultPort = 1337,
    [Parameter(Mandatory = $false)][int]$TimeoutSec = 40,
    [Parameter(Mandatory = $false)][switch]$SkipPortFallback
)

$ErrorActionPreference = "Stop"
$script:Failures = 0
$script:Checks = 0
$LogPath = Join-Path $env:TEMP ("collectabase-test-" + (Get-Date -Format "yyyyMMdd-HHmmss") + ".log")

function Log([string]$Message) {
    $line = "[{0}] {1}" -f (Get-Date -Format "HH:mm:ss"), $Message
    Write-Host $line
    Add-Content -Path $LogPath -Value $line
}

function Check([string]$Name, [bool]$Condition, [string]$Detail = "") {
    $script:Checks++
    if ($Condition) {
        Log ("PASS  " + $Name + $(if ($Detail) { "  ($Detail)" } else { "" }))
    } else {
        $script:Failures++
        Log ("FAIL  " + $Name + $(if ($Detail) { "  ($Detail)" } else { "" }))
    }
}

function Get-Health([int]$Port) {
    try {
        return Invoke-RestMethod -Uri ("http://127.0.0.1:$Port/api/health") -TimeoutSec 5
    } catch { return $null }
}

function Get-Info([int]$Port) {
    try {
        return Invoke-RestMethod -Uri ("http://127.0.0.1:$Port/api/settings/info") -TimeoutSec 15
    } catch { return $null }
}

function Read-Instance([string]$Dir) {
    $path = Join-Path $Dir "instance.json"
    if (-not (Test-Path $path)) { return $null }
    try { return Get-Content -Raw -Path $path | ConvertFrom-Json } catch { return $null }
}

function Wait-Ready([string]$Dir, [int]$FallbackPort) {
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    while ((Get-Date) -lt $deadline) {
        $instance = Read-Instance $Dir
        $port = if ($instance -and $instance.port) { [int]$instance.port } else { $FallbackPort }
        $health = Get-Health $port
        if ($health) { return [pscustomobject]@{ Port = $port; Health = $health } }
        Start-Sleep -Milliseconds 800
    }
    return $null
}

function Wait-Exit($Process, [int]$Seconds) {
    $deadline = (Get-Date).AddSeconds($Seconds)
    while ((Get-Date) -lt $deadline) {
        if ($Process.HasExited) { return $true }
        Start-Sleep -Milliseconds 300
    }
    return $Process.HasExited
}

function Stop-App($Process, [int]$Port) {
    try {
        Invoke-RestMethod -Method Post -Uri ("http://127.0.0.1:$Port/api/system/shutdown") -Headers @{ "X-Collectabase-Desktop" = "shutdown" } -TimeoutSec 10 | Out-Null
    } catch {
        Log "Shutdown endpoint did not answer: $($_.Exception.Message)"
    }
    if (-not (Wait-Exit $Process 12)) {
        Log "Process still alive after shutdown request; killing it for cleanup."
        try { $Process.Kill() } catch {}
        return $false
    }
    return $true
}

function Port-Free([int]$Port) {
    try {
        $client = New-Object System.Net.Sockets.TcpClient
        $client.Connect("127.0.0.1", $Port)
        $client.Close()
        return $false
    } catch { return $true }
}

Log "Collectabase Windows smoke test"
Log "AppExe : $AppExe"
Log "DataDir: $DataDir"
Log "Log    : $LogPath"

if (-not (Test-Path $AppExe)) {
    Check "application exists" $false $AppExe
    Log "RESULT: FAILED ($script:Failures/$script:Checks)"
    exit 2
}
Check "application exists" $true

if ($Installer) {
    if (Test-Path $Installer) {
        $hash = (Get-FileHash -Algorithm SHA256 -Path $Installer).Hash
        $size = [math]::Round((Get-Item $Installer).Length / 1MB, 1)
        Log "Installer SHA-256: $hash ($size MB)"
    } else {
        Check "installer exists" $false $Installer
    }
}

New-Item -ItemType Directory -Force -Path $DataDir | Out-Null
Check "data directory writable" (Test-Path $DataDir)

# 1. First launch
$process = Start-Process -FilePath $AppExe -ArgumentList @("--data-dir", $DataDir, "--port", "$DefaultPort", "--no-browser") -PassThru
$ready = Wait-Ready $DataDir $DefaultPort
Check "server becomes ready" ($null -ne $ready) $(if ($ready) { "port $($ready.Port)" } else { "timeout ${TimeoutSec}s" })
if (-not $ready) {
    try { $process.Kill() } catch {}
    Log "RESULT: FAILED ($script:Failures/$script:Checks)"
    exit 1
}

$port = $ready.Port
Check "health reports a version" ($null -ne $ready.Health.version) "$($ready.Health.version)"
Check "database is reachable" ($null -ne $ready.Health.database) "$($ready.Health.database)"

$info = Get-Info $port
Check "settings info available" ($null -ne $info)
if ($info) {
    Check "storage size is measured" ([int]$info.db_size_bytes -gt 0) "$($info.db_size_bytes) bytes"
    Check "database size label is present" ([bool]$info.db_size) "$($info.db_size)"
}

# 2. A second launch must not keep a second server
$second = Start-Process -FilePath $AppExe -ArgumentList @("--data-dir", $DataDir, "--port", "$DefaultPort", "--no-browser") -PassThru
Start-Sleep -Seconds 5
$alive = -not $second.HasExited
Check "second launch does not keep a second server" (-not $alive) $(if ($alive) { "second process still running" } else { "exited" })
if ($alive) { try { $second.Kill() } catch {} }

# 3. Shutdown endpoint
Check "shutdown stops the process" (Stop-App $process $port)
Check "port is free after shutdown" (Port-Free $port)

# 4. Restart keeps data and configuration
$process2 = Start-Process -FilePath $AppExe -ArgumentList @("--data-dir", $DataDir, "--port", "$DefaultPort", "--no-browser") -PassThru
$ready2 = Wait-Ready $DataDir $DefaultPort
Check "server restarts" ($null -ne $ready2)
if ($ready2) {
    $info2 = Get-Info $ready2.Port
    Check "database persisted" ($null -ne $info2 -and [int]$info2.db_size_bytes -gt 0)
    if ($info -and $info2) {
        Check "collection unchanged after restart" ([int]$info2.total_items -eq [int]$info.total_items) ("before " + $info.total_items + ", after " + $info2.total_items)
    }
    Check "instance.json is stable" ((Read-Instance $DataDir) -ne $null)
    Stop-App $process2 $ready2.Port | Out-Null
}

# 5. Occupied default port
if (-not $SkipPortFallback) {
    $listener = New-Object System.Net.Sockets.TcpListener([System.Net.IPAddress]::Loopback, $DefaultPort)
    try {
        $listener.Start()
        $busy = Start-Process -FilePath $AppExe -ArgumentList @("--data-dir", $DataDir, "--port", "$DefaultPort", "--no-browser") -PassThru
        $readyBusy = Wait-Ready $DataDir $DefaultPort
        Check "server starts when default port is busy" ($null -ne $readyBusy)
        if ($readyBusy) {
            Check "fallback port differs from the busy one" ($readyBusy.Port -ne $DefaultPort) "port $($readyBusy.Port)"
            Stop-App $busy $readyBusy.Port | Out-Null
        } else {
            try { $busy.Kill() } catch {}
        }
    } finally {
        try { $listener.Stop() } catch {}
    }
}

Check "no Collectabase process left behind" (-not (Get-Process -Name "Collectabase" -ErrorAction SilentlyContinue))

$result = if ($script:Failures -eq 0) { "PASSED" } else { "FAILED" }
Log "RESULT: $result ($script:Failures failed / $script:Checks checks)"
Write-Host ""
Write-Host "Report: $LogPath"
exit $(if ($script:Failures -eq 0) { 0 } else { 1 })
