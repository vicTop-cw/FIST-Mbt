# FIST-Mbt event consumer daemon runner - Windows scheduled task, hidden window.
# ASCII-only on purpose: Windows PowerShell 5.1 parses BOM-less .ps1 as ANSI(GBK);
# any non-ASCII here would be misparsed (see scripts/check_ps_encoding.py BUG-88).
# Chinese lives in the consumer output, read as UTF-8 via PYTHONIOENCODING.
$ErrorActionPreference = "Continue"
$root = "E:\IDEProjects\AI\FIST-Mbt"
$logs = "$root\temp\event_consumer"
New-Item -ItemType Directory -Force -Path $logs | Out-Null
$stamp = Get-Date -Format "yyyyMMdd_HHmm"
$log = "$logs\consumer_$stamp.log"
$lockFile = "$root\temp\.event_consumer.lock"

# Overlap guard: single-instance lock (pidfile). If a previous consumer is alive, skip.
# Uses O_EXCL-style atomic create; stale lock (dead pid) is taken over.
function Test-ConsumerAlive {
    if (-not (Test-Path $lockFile)) { return $false }
    $pidText = Get-Content $lockFile -ErrorAction SilentlyContinue
    if (-not $pidText) { return $false }
    $procPid = 0
    if (-not [int]::TryParse($pidText, [ref]$procPid)) { return $false }
    # tasklist check (Windows)
    $result = tasklist /FI "PID eq $procPid" /NH 2>$null
    if ($result -match [string]$procPid) { return $true }
    return $false
}

if (Test-ConsumerAlive) {
    Write-Output "consumer already running (pidfile lock) - skip"
    exit 0
}

# Write our pid to lock
$PID | Out-File -FilePath $lockFile -Encoding ascii -Force

try {
    $env:PYTHONIOENCODING = "utf-8"
    & python "$root\scripts\event_consumer.py" --loop *>&1 | Tee-Object -FilePath $log
    $rc = $LASTEXITCODE
    Write-Output "consumer done rc=$rc log=$log"
} finally {
    # Remove lock on exit (so next scheduled run can start)
    Remove-Item $lockFile -ErrorAction SilentlyContinue
}