$env:DEBUG = "True"
Write-Host "Starting Kavs Gift Studio Backend API server on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
& "$PSScriptRoot\myvenv\Scripts\python.exe" "$PSScriptRoot\backend\manage.py" runserver 127.0.0.1:8000
