# Registers a Windows Task Scheduler job that runs the daily headless outreach on weekdays.
# Usage (PowerShell, from this folder):
#   powershell -ExecutionPolicy Bypass -File .\schedule_daily.ps1            # default 10:30
#   powershell -ExecutionPolicy Bypass -File .\schedule_daily.ps1 11:15      # custom time
# Remove later with:  Unregister-ScheduledTask -TaskName LinkedInOutreach -Confirm:$false
param([string]$At = "10:30")
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$bat = Join-Path $dir "run_daily.bat"
$action   = New-ScheduledTaskAction -Execute $bat -WorkingDirectory $dir
$trigger  = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At $At
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun -AllowStartIfOnBatteries `
            -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 2)
Register-ScheduledTask -TaskName "LinkedInOutreach" -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null
Write-Host "Scheduled 'LinkedInOutreach' Mon-Fri at $At (plus a random start delay set in config.yaml)."
Write-Host "Logs: $dir\logs   |   If login expires you'll find NEEDS_LOGIN.txt in $dir"