@echo off
chcp 65001 >nul
rem Запуск из исходников, без сборки .exe (удобно, пока дорабатываешь код)
call "%~dp0_env.bat"
if errorlevel 1 (
    pause
    exit /b 1
)
start "" "%MC_VENV%\Scripts\pythonw.exe" "%MC_ROOT%app.py" %*
