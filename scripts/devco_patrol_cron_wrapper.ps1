# moonbit 5-project DevEco patrol cron wrapper - Windows scheduled task, hidden window.
# ASCII-only on purpose: Windows PowerShell 5.1 parses BOM-less .ps1 as ANSI(GBK);
# any non-ASCII here would be misparsed (see scripts/check_ps_encoding.py BUG-88).
# The .py owns the pidfile overlap guard (process-liveness based, not time-based);
# this wrapper just pins UTF-8 so the log is faithful and invokes the driver.
$ErrorActionPreference = "Continue"
$root = "E:\IDEProjects\AI\FIST-Mbt"
$logs = "$root\temp\devco_patrol"
New-Item -ItemType Directory -Force -Path $logs | Out-Null
$stamp = Get-Date -Format "yyyyMMdd_HHmm"
$log = "$logs\cron_$stamp.log"

# UTF-8 pinning: console code page here is 936 (gb2312); the .py writes UTF-8 logs.
$env:PYTHONIOENCODING = "utf-8"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8

& python "$root\scripts\devco_patrol_cron.py" *>&1 | Tee-Object -FilePath $log
Write-Output "done rc=$LASTEXITCODE log=$log"
