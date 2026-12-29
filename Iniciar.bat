@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3 -m venv .venv
    if errorlevel 1 goto falha
)
".venv\Scripts\python.exe" -c "import openpyxl, xlrd" >nul 2>nul
if errorlevel 1 (
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 goto falha
)
".venv\Scripts\python.exe" -m busca_olist
if errorlevel 1 goto falha
exit /b 0

:falha
echo Confira a instalacao do Python com Tcl/Tk e as instrucoes no README.md.
pause
exit /b 1
