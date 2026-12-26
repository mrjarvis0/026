<# Lets Windows wake this laptop for big economic news, so A006 reads the result even when 026 is closed or the laptop sleeps.

  .\live\install-macro-task.ps1 -Show      only lists the times, changes nothing
  .\live\install-macro-task.ps1            makes the task "026 macro news" for the next 60 days; needed once, it renews itself (bootstrap/wake.py)
  .\live\install-macro-task.ps1 -Remove    takes it away

It starts nine minutes before each release that was measured to move a market, reads public pages for up to half an hour, and ends.
It runs as you, without administrator rights and without a password, so you must be signed in (a locked screen is fine). It places no order.
A laptop that is switched off is not woken; the result is then read at the next start (A006 looks back ten days). #>
param([switch]$Show, [switch]$Remove)
$ErrorActionPreference = 'Stop'
$name = '026 macro news'
$root = Split-Path -Parent $PSScriptRoot
$record = Join-Path $root 'data\macro\wake.json'      # what Windows has; the app shows it, and without it nothing is renewed
if ($Remove) {
  Unregister-ScheduledTask -TaskName $name -Confirm:$false
  if (Test-Path $record) { Remove-Item $record }
  "Removed: $name"; exit 0
}

$python = & python -c "import sys; print(sys.executable)"     # the program itself: the shortcut in WindowsApps is not reliable in a task
if (-not $python -or -not (Test-Path $python)) { throw 'Python was not found.' }
Push-Location $root
try { $list = @(& $python -m bootstrap.wake times | ConvertFrom-Json | ForEach-Object { $_ }) } finally { Pop-Location }
if ($list.Count -eq 0) { throw 'No such release in the calendar. Start 026 once, or run  python -m agents.A006_Macro_Econ_Intelligence.cli poll' }
$at = { ([DateTimeOffset]::Parse($_.start, [Globalization.CultureInfo]::InvariantCulture)).LocalDateTime }
$list | ForEach-Object { '{0:ddd dd MMM yyyy HH:mm}  {1}' -f (& $at), ($_.titles -join ' + ') }
if ($Show) { "`n$($list.Count) time(s). Nothing was changed."; exit 0 }

$hidden = Join-Path (Split-Path $python) 'pythonw.exe'
if (Test-Path $hidden) { $python = $hidden }
$action = New-ScheduledTaskAction -Execute $python -Argument '-m bootstrap.relays.a006' -WorkingDirectory $root
$triggers = $list | ForEach-Object { New-ScheduledTaskTrigger -Once -At (& $at) }
$settings = New-ScheduledTaskSettingsSet -WakeToRun -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 45) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName $name -Action $action -Trigger $triggers -Settings $settings -Description 'Reads public economic results for 026 (A006). No orders.' -Force | Out-Null
Push-Location $root
try { & $python -m bootstrap.wake installed } finally { Pop-Location }
"`nReady: '$name' with $($list.Count) time(s). It renews its times by itself every seven days; remove it with -Remove."
