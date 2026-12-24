' Starts 026: the desktop app, which brings up T01, A005, A013 and the supervisor by itself.
' (Until 2026-12-16 this file started the old web dashboard, which no longer exists.)
Set fso = CreateObject("Scripting.FileSystemObject")
folder = fso.GetParentFolderName(WScript.ScriptFullName) & "\desktop"
Set sh = CreateObject("WScript.Shell")
sh.CurrentDirectory = folder
sh.Run """" & folder & "\node_modules\electron\dist\electron.exe"" """ & folder & """", 1, False
