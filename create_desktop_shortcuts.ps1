$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$desktopPath = [Environment]::GetFolderPath("Desktop")
$wshShell = New-Object -ComObject WScript.Shell

$startShortcutPath = Join-Path $desktopPath "Iniciar Sistema de Ferias.lnk"
$stopShortcutPath = Join-Path $desktopPath "Parar Sistema de Ferias.lnk"

$startTarget = Join-Path $projectRoot "start_system_hidden.vbs"
$stopTarget = "powershell.exe"
$stopArguments = "-ExecutionPolicy Bypass -File `"$projectRoot\stop_system.ps1`""
$iconTarget = Join-Path $env:SystemRoot "System32\shell32.dll"

$startShortcut = $wshShell.CreateShortcut($startShortcutPath)
$startShortcut.TargetPath = $startTarget
$startShortcut.WorkingDirectory = $projectRoot
$startShortcut.Description = "Inicia o sistema de ferias sem abrir terminal."
$startShortcut.IconLocation = "$iconTarget,14"
$startShortcut.Save()

$stopShortcut = $wshShell.CreateShortcut($stopShortcutPath)
$stopShortcut.TargetPath = $stopTarget
$stopShortcut.Arguments = $stopArguments
$stopShortcut.WorkingDirectory = $projectRoot
$stopShortcut.Description = "Para o sistema de ferias."
$stopShortcut.IconLocation = "$iconTarget,28"
$stopShortcut.Save()
