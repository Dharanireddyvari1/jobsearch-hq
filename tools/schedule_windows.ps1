# Schedule the morning job fetch on Windows (Task Scheduler). Run once from the jobsearch-hq folder:
#   powershell -ExecutionPolicy Bypass -File tools\schedule_windows.ps1            # every day at 6:00 AM
#   powershell -ExecutionPolicy Bypass -File tools\schedule_windows.ps1 -At 5:30   # another time
#   powershell -ExecutionPolicy Bypass -File tools\schedule_windows.ps1 -Remove    # stop it
# Results: runs\<date>\index.md and one file per role (runs\<date>\ai.md ...). Log: runs\daily_log.txt
# If the computer is asleep or off at that time, it runs as soon as you next sign in.
param([string]$At = "6:00", [switch]$Remove)
$Name = "JobSearch Morning Fetch"
if ($Remove) {
    Unregister-ScheduledTask -TaskName $Name -Confirm:$false -ErrorAction SilentlyContinue
    Write-Host "Removed '$Name'."
    exit 0
}
$Repo = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Py = (Get-Command py -ErrorAction SilentlyContinue).Source
$PyArgs = "-3 -X utf8 -I"
if (-not $Py) { $Py = (Get-Command python -ErrorAction SilentlyContinue).Source; $PyArgs = "-X utf8 -I" }
if (-not $Py) { Write-Error "Python not found. Install it from python.org (tick 'Add to PATH'), then run this again."; exit 1 }
$Cmd = "/c cd /d `"$Repo`" && (if not exist runs mkdir runs) && `"$Py`" $PyArgs tools\daily.py > runs\daily_log.txt 2>&1"
$Action = New-ScheduledTaskAction -Execute "cmd.exe" -Argument $Cmd -WorkingDirectory $Repo
$Trigger = New-ScheduledTaskTrigger -Daily -At $At
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 3) -DontStopIfGoingOnBatteries -AllowStartIfOnBatteries
Register-ScheduledTask -TaskName $Name -Action $Action -Trigger $Trigger -Settings $Settings -Description "Fetches the top 50 jobs for each role (jobsearch-hq tools\daily.py)" -Force | Out-Null
Write-Host "Scheduled '$Name' every day at $At."
Write-Host "Runs: $Py $PyArgs tools\daily.py   in $Repo"
Write-Host "Test it now:  Start-ScheduledTask -TaskName '$Name'   (results in runs\<date>\index.md)"
