$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$vbsPath = Join-Path $projectRoot "start_system_hidden.vbs"
$taskName = "SistemaFeriasAutoStart"

if (-not (Test-Path $vbsPath)) {
  throw "Nao encontrei $vbsPath"
}

$action = New-ScheduledTaskAction -Execute "wscript.exe" -Argument "`"$vbsPath`""
$trigger = New-ScheduledTaskTrigger -AtLogOn
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -StartWhenAvailable

Register-ScheduledTask `
  -TaskName $taskName `
  -Action $action `
  -Trigger $trigger `
  -Settings $settings `
  -Description "Inicia o sistema de ferias automaticamente ao entrar no Windows." `
  -Force
