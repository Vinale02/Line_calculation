@echo off
rem Standalone Windows build (dual-boot fallback). Requires Python on PATH.
setlocal
cd /d "%~dp0"

echo === Planner: building standalone exe ===

if not exist .venv (
  python -m venv .venv
)
call .venv\Scripts\activate.bat

python -m pip install --upgrade pip
pip install -r requirements.txt
pip install pyinstaller

pyinstaller planner.spec --noconfirm
if errorlevel 1 (
  echo BUILD FAILED
  exit /b 1
)

if not exist dist-pack\output mkdir dist-pack\output
copy /y dist\planner.exe dist-pack\ >nul
if exist config.json copy /y config.json dist-pack\ >nul
if exist "Конечная таблица.xlsm" copy /y "Конечная таблица.xlsm" dist-pack\ >nul
if not exist dist-pack\data mkdir dist-pack\data
xcopy /y /i /q data\ dist-pack\data\ >nul

if exist planner-windows.zip del planner-windows.zip
powershell -NoProfile -Command "Compress-Archive -Path 'dist-pack\*' -DestinationPath 'planner-windows.zip' -Force"

echo.
echo === Done: dist-pack\planner.exe  +  planner-windows.zip ===
endlocal
