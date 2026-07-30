# Stock Price Monitor - local startup (Windows PowerShell)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot\..

New-Item -ItemType Directory -Force -Path data, logs, exports, reports | Out-Null

Write-Host "Starting FastAPI on http://localhost:8907 ..." -ForegroundColor Cyan
$api = Start-Process -PassThru -NoNewWindow -FilePath "python" -ArgumentList "-m", "uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8907"

Start-Sleep -Seconds 3

Write-Host "Starting Streamlit dashboard on http://localhost:8906 ..." -ForegroundColor Cyan
$env:API_BASE_URL = "http://127.0.0.1:8907/api/v1"
$env:API_HEALTH_URL = "http://127.0.0.1:8907/health"
$env:PYTHONPATH = (Get-Location).Path
$ui = Start-Process -PassThru -NoNewWindow -FilePath "python" -ArgumentList "-m", "streamlit", "run", "streamlit_app.py", "--server.port", "8906", "--server.address", "0.0.0.0", "--browser.gatherUsageStats", "false"

Write-Host ""
Write-Host "API docs:  http://localhost:8907/docs" -ForegroundColor Green
Write-Host "Dashboard: http://localhost:8906" -ForegroundColor Green

try {
    Wait-Process -Id $api.Id, $ui.Id
} finally {
    if (!$api.HasExited) { Stop-Process -Id $api.Id -Force -ErrorAction SilentlyContinue }
    if (!$ui.HasExited) { Stop-Process -Id $ui.Id -Force -ErrorAction SilentlyContinue }
}
