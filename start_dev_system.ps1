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

$backendCommand = "Set-Location '$backendDir'; `$env:FRONTEND_DEV_URL='http://127.0.0.1:5173'; & '$python' -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload"
$frontendCommand = "Set-Location '$frontendDir'; npm run dev -- --host 0.0.0.0 --port 5173"

Start-Process powershell.exe -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $backendCommand
Start-Process powershell.exe -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $frontendCommand

Write-Host "Modo desenvolvimento iniciado."
Write-Host "Frontend com atualizacao automatica: http://127.0.0.1:5173"
Write-Host "Backend API: http://127.0.0.1:8000"
Write-Host "Abrindo pelo :8000, o backend redireciona para o frontend em modo dev."
Write-Host "No layout, as alteracoes aparecem imediatamente ao salvar."
Write-Host "No backend, salve o arquivo e atualize a pagina."
