@echo off
rem Общий шаг: окружение + PyInstaller. Вызывается из build.bat и installer.bat.
rem   call _build_exe.bat "<папка, куда положить MultiConverter\>"
rem После успеха: MC_VER — версия, MC_APPDIR — папка с готовой программой.
set "MC_DISTDIR=%~1"
call "%~dp0_env.bat"
if errorlevel 1 exit /b 1

echo [MultiConverter] Ставлю PyInstaller...
set "TRIES=0"
:pyi
"%MC_PY%" -m pip install --disable-pip-version-check --retries 10 --timeout 60 -q pyinstaller >>"%MC_LOG%" 2>&1
if not errorlevel 1 goto pyi_ok
set /a TRIES+=1
if %TRIES% GEQ 4 exit /b 1
echo [MultiConverter] Сеть подвела, повторяю загрузку PyInstaller (%TRIES%/3)...
timeout /t 5 >nul
goto pyi
:pyi_ok

"%MC_PY%" "%MC_ROOT%installer\make_version.py" "%MC_WORK%" >>"%MC_LOG%" 2>&1
if errorlevel 1 exit /b 1
set /p MC_VER=<"%MC_WORK%\version.txt"

echo [MultiConverter] Собираю программу %MC_VER% (пара минут)...
"%MC_PY%" -m PyInstaller --noconfirm --clean --windowed --name MultiConverter ^
  --icon "%MC_ROOT%assets\icon.ico" ^
  --version-file "%MC_WORK%\version_info.txt" ^
  --add-data "%MC_ROOT%assets;assets" ^
  --collect-submodules markdown ^
  --collect-submodules pygments ^
  --collect-all pypdfium2 --collect-all pypdfium2_raw ^
  --hidden-import win32timezone ^
  --exclude-module tkinter ^
  --workpath "%MC_WORK%\build" --specpath "%MC_WORK%" --distpath "%MC_DISTDIR%" ^
  "%MC_ROOT%app.py" >>"%MC_LOG%" 2>&1
if errorlevel 1 exit /b 1
set "MC_APPDIR=%MC_DISTDIR%\MultiConverter"
exit /b 0
