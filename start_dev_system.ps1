$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$backendDir = Join-Path $projectRoot "backend"
$frontendDir = Join-Path $projectRoot "frontend\layout"
$python = Join-Path $projectRoot "venv\Scripts\python.exe"

if (-not (Test-Path $python)) {
  throw "Nao encontrei o Python do ambiente virtual em $python"
}

if (-not (Test-Path (Join-Path $frontendDir "package.json"))) {
  throw "Nao encontrei o frontend em $frontendDir"
}

$backendCommand = "Set-Location '$backendDir'; & '$python' -m uvicorn main:app --host 192.168.20.123 --port 8000 --reload"
$frontendCommand = "Set-Location '$frontendDir'; npm run dev -- --host 192.168.20.123 --port 5173"

Start-Process powershell.exe -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $backendCommand
Start-Process powershell.exe -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $frontendCommand

Write-Host "Modo desenvolvimento iniciado."
Write-Host "Frontend: http://192.168.20.123:5173"
Write-Host "Backend API: http://192.168.20.123:8000"
Write-Host "No frontend, as alteracoes aparecem imediatamente."
Write-Host "No backend, salve o arquivo e atualize a pagina."
