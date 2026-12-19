Write-Host "Starting Kavs Gift Studio Standalone Frontend on http://127.0.0.1:5500 ..." -ForegroundColor Green
& "$PSScriptRoot\myvenv\Scripts\python.exe" -m http.server 5500 -d "$PSScriptRoot\frontend"
