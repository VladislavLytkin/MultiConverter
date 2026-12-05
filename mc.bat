@echo off
chcp 65001 >nul
rem Командная строка:  mc main.py -t pdf   |   mc C:\path\project -t pdf --landscape   |   mc --engines
call "%~dp0_env.bat"
if errorlevel 1 exit /b 1
"%MC_PY%" "%MC_ROOT%app.py" --cli %*
