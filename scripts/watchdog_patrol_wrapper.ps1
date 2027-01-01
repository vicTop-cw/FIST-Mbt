# FIST-Mbt watchdog patrol wrapper - Windows scheduled task, hidden window.
# ASCII-only on purpose: Windows PowerShell 5.1 parses BOM-less .ps1 as ANSI(GBK);
# any non-ASCII here would be misparsed (see scripts/check_ps_encoding.py BUG-88).
#
# Why this wrapper exists: the AtomCode schedule registers the OS task with the
# bare console executable (atomcode.exe schedule run <id>), so every trigger
# flashes a conhost window; a user closing that window kills the worker, which
# is exactly the "previous worker exited without a terminal record" interrupt
# seen in schedule history. Running it hidden removes both symptoms.
$ErrorActionPreference = "Continue"
$root = "E:\IDEProjects\AI\FIST-Mbt"
$atomcode = "$env:LOCALAPPDATA\AtomCode\atomcode.exe"
$logs = "$root\temp\watchdog_patrol"
New-Item -ItemType Directory -Force -Path $logs | Out-Null
$stamp = Get-Date -Format "yyyyMMdd_HHmm"
$log = "$logs\watchdog_$stamp.log"

& "$atomcode" schedule run 991ceaaa-325c-479c-b521-39dc3201a606 --store "$env:USERPROFILE\.atomcode\schedules" *>&1 | Tee-Object -FilePath $log
Write-Output "done rc=$LASTEXITCODE log=$log"
