<# Lets Windows wake this laptop for big economic news, so A006 reads the result even when 026 is closed or the laptop sleeps.

  .\live\install-macro-task.ps1 -Show      only lists the times, changes nothing
  .\live\install-macro-task.ps1            makes (or renews) the task "026 macro news" for the next 60 days
  .\live\install-macro-task.ps1 -Remove    takes it away

It starts nine minutes before each release that was measured to move a market, reads public pages for up to half an hour, and ends.
It runs as you, without administrator rights and without a password, so you must be signed in (a locked screen is fine). It places no order.
A laptop that is switched off is not woken; the result is then read at the next start (A006 looks back ten days). #>
param([switch]$Show, [switch]$Remove, [int]$Days = 60)
$ErrorActionPreference = 'Stop'
$name = '026 macro news'
$root = Split-Path -Parent $PSScriptRoot
if ($Remove) { Unregister-ScheduledTask -TaskName $name -Confirm:$false; "Removed: $name"; exit 0 }

$file = Join-Path $root 'data\macro\calendar.json'
if (-not (Test-Path $file)) { throw "No calendar yet: start 026 once, or run  python -m agents.A006_Macro_Econ_Intelligence.cli poll" }
$events = (Get-Content $file -Raw -Encoding UTF8 | ConvertFrom-Json).events
$now = [DateTimeOffset]::Now
$starts = @{}
foreach ($e in $events) {
  $at = [DateTimeOffset]::Parse($e.at, [Globalization.CultureInfo]::InvariantCulture)
  if (-not $e.moves -or -not $e.moves.PSObject.Properties.Name -or $e.group -eq 'minutes') { continue }   # the minutes carry no figure to read
  $start = $at.AddMinutes(-9).LocalDateTime
  if ($at -gt $now.AddMinutes(10) -and $at -lt $now.AddDays($Days)) { $starts[$start] = (@($starts[$start]) + $e.title | Where-Object { $_ }) -join ' + ' }
}
if ($starts.Count -eq 0) { throw 'No such release in the calendar: is it up to date?' }
$list = $starts.GetEnumerator() | Sort-Object Name
$list | ForEach-Object { '{0:ddd dd MMM yyyy HH:mm}  {1}' -f $_.Name, $_.Value }
if ($Show) { "`n$($starts.Count) time(s). Nothing was changed."; exit 0 }

$python = (Get-Command python).Source
$hidden = Join-Path (Split-Path $python) 'pythonw.exe'
if (Test-Path $hidden) { $python = $hidden }
$action = New-ScheduledTaskAction -Execute $python -Argument '-m bootstrap.relays.a006' -WorkingDirectory $root
$triggers = $list | ForEach-Object { New-ScheduledTaskTrigger -Once -At $_.Name }
$settings = New-ScheduledTaskSettingsSet -WakeToRun -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 45) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName $name -Action $action -Trigger $triggers -Settings $settings -Description 'Reads public economic results for 026 (A006). No orders.' -Force | Out-Null
"`nReady: '$name' with $($starts.Count) time(s). Renew it every two months; remove it with -Remove."
