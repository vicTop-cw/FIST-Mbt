@echo off
REM FIST-Mbt event consumer - user-level startup (no admin needed).
REM Placed in shell:startup folder; runs hidden via wscript or directly.
REM Lock-based overlap guard is in event_consumer_runner.ps1 (pidfile).
REM This .bat is the thin launcher; the runner owns logging + lock + loop.
set ROOT=E:\IDEProjects\AI\FIST-Mbt
set LOGDIR=%ROOT%\temp\event_consumer
if not exist "%LOGDIR%" mkdir "%LOGDIR%"
REM Launch the PowerShell runner (hidden window via start /min + wscript-style)
start "" /min pwsh -NoProfile -WindowStyle Hidden -File "%ROOT%\scripts\event_consumer_runner.ps1"