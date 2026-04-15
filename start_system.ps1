$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$backendDir = Join-Path $projectRoot "backend"
$logsDir = Join-Path $projectRoot "logs"
$python = Join-Path $projectRoot "venv\Scripts\python.exe"
$serveScript = Join-Path $projectRoot "backend\serve.py"
$stdoutLog = Join-Path $logsDir "server.out.log"
$stderrLog = Join-Path $logsDir "server.err.log"

if (-not (Test-Path $python)) {
  throw "Nao encontrei o Python do ambiente virtual em $python"
}

if (-not (Test-Path $serveScript)) {
  throw "Nao encontrei o arquivo de inicializacao em $serveScript"
}

if (-not (Test-Path $logsDir)) {
  New-Item -ItemType Directory -Path $logsDir | Out-Null
}

$existingConnection = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
if ($existingConnection) {
  exit 0
}

Start-Process `
  -FilePath $python `
  -ArgumentList $serveScript `
  -WorkingDirectory $backendDir `
  -WindowStyle Hidden `
  -RedirectStandardOutput $stdoutLog `
  -RedirectStandardError $stderrLog
