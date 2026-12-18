' devco_patrol_cron_hidden.vbs
' Launches the moonbit 5-project DevEco patrol cron with NO console window.
' Same shape as seekmoon_patrol_hidden.vbs: WshShell.Run cmd, 0 -> window style 0
' (vbHide) creates the console already hidden, so no black window ever flashes.
' 3rd arg True = wait, so the scheduled task stays "running" for the whole run.
Set WshShell = CreateObject("WScript.Shell")
cmd = "powershell.exe -NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File ""E:\IDEProjects\AI\FIST-Mbt\scripts\devco_patrol_cron_wrapper.ps1"""
WshShell.Run cmd, 0, True
