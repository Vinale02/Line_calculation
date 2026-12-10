@echo off
setlocal
echo [stop] Останавливаю сервер на порту 8000...
set "FOUND=0"
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":8000" ^| findstr "LISTENING"') do (
    taskkill /F /PID %%a >nul 2>&1
    set "FOUND=1"
)
if "%FOUND%"=="1" (
    echo Сервер остановлен.
) else (
    echo Сервер не запущен - порт 8000 свободен.
)
pause
