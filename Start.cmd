@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
if exist ".venv\Scripts\python.exe" goto check
where py >nul 2>&1
if errorlevel 1 goto python
py -3 -m venv .venv
if not errorlevel 1 goto check
:python
python -m venv .venv
if errorlevel 1 goto missing
:check
".venv\Scripts\python.exe" -c "import sys; assert sys.version_info >= (3,10)" || goto missing
".venv\Scripts\python.exe" -c "from PIL import Image" 2>nul
if errorlevel 1 (
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto err
)
".venv\Scripts\python.exe" app.py
if errorlevel 1 goto err
exit /b
:missing
echo Please install Python 3.11 or 3.12 with pip and venv from python.org, then retry.
:err
pause
exit /b 1
