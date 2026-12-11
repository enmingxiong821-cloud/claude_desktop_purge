' _elevate.vbs - relaunch a batch file elevated, preserving simple args.
' usage: wscript //nologo _elevate.vbs "C:\path\install.cmd" "--dry-run"
Set sh = CreateObject("Shell.Application")
If WScript.Arguments.Count = 0 Then WScript.Quit 2
target = WScript.Arguments(0)
args = ""
If WScript.Arguments.Count > 1 Then args = WScript.Arguments(1)
sh.ShellExecute target, args, "", "runas", 1