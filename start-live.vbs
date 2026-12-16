' Starts the 026 live supervisor hidden (no console window).
' Put a shortcut to this in the Windows Startup folder (Win+R -> shell:startup)
' so the fleet refreshes automatically every time you log in.
Set fso = CreateObject("Scripting.FileSystemObject")
folder = fso.GetParentFolderName(WScript.ScriptFullName)
Set sh = CreateObject("WScript.Shell")
sh.CurrentDirectory = folder
' 0 = hidden window, False = don't wait
sh.Run "cmd /c python live\supervisor.py", 0, False
' A005 live feed: a second instance prints "already running" and exits 0, so this is safe next to the desktop app.
sh.Run "cmd /c python -m agents.A005_Market_Data_Intelligence.cli run", 0, False
