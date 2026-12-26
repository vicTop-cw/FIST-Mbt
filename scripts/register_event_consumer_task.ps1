# FIST-Mbt event consumer - Windows scheduled task registration.
# ASCII-only (BUG-88: PS 5.1 parses BOM-less .ps1 as ANSI/GBK).
# Registers a hidden-window scheduled task that runs the consumer daemon runner.
# Run once as Administrator (or with sufficient privileges):
#   pwsh -File scripts\register_event_consumer_task.ps1
# To uninstall:
#   pwsh -File scripts\register_event_consumer_task.ps1 -Uninstall
param(
    [switch]$Uninstall
)

$ErrorActionPreference = "Stop"
# root 由脚本自身位置推导（scripts/ 的父目录），不硬编码本机盘符路径
# （check_hardcoded_paths：当前面不得写出本机身份路径 E:\IDEProjects\AI\FIST-Mbt）。
$root = Split-Path -Parent $PSScriptRoot
$taskName = "FIST-Mbt-EventConsumer"
$runner = "$root\scripts\event_consumer_runner.ps1"
$pythonExe = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $pythonExe) { $pythonExe = "python" }

if ($Uninstall) {
    Write-Output "Uninstalling scheduled task: $taskName"
    Unregister-ScheduledTask -TaskName $taskName -Confirm:$false -ErrorAction SilentlyContinue
    Write-Output "done"
    exit 0
}

# Action: run the runner via PowerShell (hidden window handled by task settings)
$action = New-ScheduledTaskAction -Execute "pwsh.exe" `
    -Argument "-NoProfile -WindowStyle Hidden -File `"$runner`"" `
    -WorkingDirectory $root

# Trigger: at startup + every 5 minutes (daemon resilience; runner's lock prevents overlap)
$triggerStart = New-ScheduledTaskTrigger -AtStartup
$triggerRepeat = New-ScheduledTaskTrigger -Once -At (Get-Date) `
    -RepetitionInterval (New-TimeSpan -Minutes 5) -RepetitionDuration ([TimeSpan]::MaxValue)

# Settings: hidden, no overlap, run whether logged in or not
$settings = New-ScheduledTaskSettingsSet -Hidden -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Hours 0)

# Principal: current user (or SYSTEM if run as admin)
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" `
    -LogonType Interactive -RunLevel Limited

Write-Output "Registering scheduled task: $taskName"
Write-Output "  runner: $runner"
Write-Output "  trigger: at startup + every 5 min (lock prevents overlap)"

# Remove existing task if any (idempotent re-register)
Unregister-ScheduledTask -TaskName $taskName -Confirm:$false -ErrorAction SilentlyContinue

Register-ScheduledTask -TaskName $taskName -Action $action `
    -Trigger @($triggerStart, $triggerRepeat) -Settings $settings `
    -Principal $principal -Description "FIST-Mbt event-driven task orchestration consumer daemon (P0-P4)"

Write-Output "registered. To start now: Start-ScheduledTask -TaskName $taskName"
Write-Output "To check status: Get-ScheduledTask -TaskName $taskName | Get-ScheduledTaskInfo"