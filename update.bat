@echo off
setlocal
cd /d "%~dp0"

set "PORT=8000"

where git >nul 2>nul
if errorlevel 1 (
  echo [ошибка] git не найден в PATH. Установите git и повторите.
  goto :fail
)

echo [update] Забираю последние изменения с GitHub (origin/main)...
git pull --ff-only
if errorlevel 1 (
  echo [ошибка] git pull не удался. Вероятно, есть локальные изменения или расхождение с origin/main.
  echo          Разберитесь вручную (git status / git stash) и повторите.
  goto :fail
)

if not exist ".venv\Scripts\python.exe" (
  echo [update] виртуальное окружение отсутствует — создаю .venv...
  python -m venv .venv
  if errorlevel 1 (
    echo [ошибка] не удалось создать .venv
    goto :fail
  )
)

echo [update] Обновляю зависимости из requirements.txt...
".venv\Scripts\python.exe" -m pip install --quiet --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
  echo [ошибка] не удалось обновить зависимости
  goto :fail
)

echo [update] Перезапускаю сервер на порту %PORT%...
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":%PORT%" ^| findstr "LISTENING"') do (
  taskkill /F /PID %%a >nul 2>nul
)

start "Line_calculation сервер" cmd /c ".venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port %PORT% --log-level info"

timeout /t 2 /nobreak >nul
start "" "http://127.0.0.1:%PORT%/"

echo [update] Готово. Сервер работает: http://127.0.0.1:%PORT%
pause
exit /b 0

:fail
echo.
echo Обновление не завершено. Исправьте ошибку и повторите.
pause
exit /b 1
