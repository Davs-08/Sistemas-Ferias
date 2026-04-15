$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$startupDir = [Environment]::GetFolderPath("Startup")
$startupVbsPath = Join-Path $startupDir "SistemaFeriasAutoStart.vbs"
$startScriptPath = Join-Path $projectRoot "start_system.ps1"

if (-not (Test-Path $startScriptPath)) {
  throw "Nao encontrei $startScriptPath"
}

$vbsContent = @"
Set shell = CreateObject("WScript.Shell")
shell.Run "powershell.exe -ExecutionPolicy Bypass -File ""$startScriptPath""", 0, False
"@

Set-Content -Path $startupVbsPath -Value $vbsContent -Encoding ASCII
