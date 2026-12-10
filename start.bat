@echo off
setlocal
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo [error] Python не найден в PATH. Установите Python 3.11+ и отметьте "Add Python to PATH".
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo [setup] Создаю виртуальное окружение и устанавливаю зависимости...
    python -m venv .venv || goto :fail
    ".venv\Scripts\python.exe" -m pip install --upgrade pip || goto :fail
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :fail
    echo [setup] Готово.
)

echo [run] Запускаю сервер на http://127.0.0.1:8000
start "" /b cmd /c "ping -n 2 127.0.0.1 >nul & start http://127.0.0.1:8000"
".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000

echo.
echo Сервер остановлен.
pause
exit /b 0

:fail
echo [error] Не удалось настроить окружение. Проверьте сообщения выше.
pause
exit /b 1
