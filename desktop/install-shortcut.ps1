# Creates "026" shortcuts on the Desktop and in the Start menu. Re-run any time; it overwrites.
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$sh = New-Object -ComObject WScript.Shell
foreach ($dir in [Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs')) {
  $lnk = $sh.CreateShortcut((Join-Path $dir '026.lnk'))
  $lnk.TargetPath = Join-Path $here 'node_modules\electron\dist\electron.exe'
  $lnk.Arguments = "`"$here`""
  $lnk.WorkingDirectory = $here
  $lnk.IconLocation = Join-Path $here 'icon.ico'
  $lnk.Description = '026 Intelligence Engine OS'
  $lnk.Save()
  "created $($lnk.FullName)"
}
