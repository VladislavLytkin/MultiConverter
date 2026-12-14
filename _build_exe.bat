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
"%MC_PY%" "%MC_ROOT%installer\collect_licenses.py" "%MC_WORK%\licenses" >>"%MC_LOG%" 2>&1
if errorlevel 1 exit /b 1

echo [MultiConverter] Собираю программу %MC_VER% (пара минут)...
"%MC_PY%" -m PyInstaller --noconfirm --clean --windowed --name MultiConverter ^
  --icon "%MC_ROOT%assets\icon.ico" ^
  --version-file "%MC_WORK%\version_info.txt" ^
  --add-data "%MC_ROOT%assets;assets" ^
  --add-data "%MC_WORK%\licenses;licenses" ^
  --collect-submodules markdown ^
  --collect-submodules pygments ^
  --collect-all pypdfium2 --collect-all pypdfium2_raw ^
  --hidden-import win32timezone ^
  --exclude-module tkinter ^
  --exclude-module PySide6.QtQml --exclude-module PySide6.QtQuick ^
  --exclude-module PySide6.QtQuickWidgets --exclude-module PySide6.QtOpenGL ^
  --exclude-module PySide6.QtPositioning ^
  --workpath "%MC_WORK%\build" --specpath "%MC_WORK%" --distpath "%MC_DISTDIR%" ^
  "%MC_ROOT%app.py" >>"%MC_LOG%" 2>&1
if errorlevel 1 exit /b 1
set "MC_APPDIR=%MC_DISTDIR%\MultiConverter"
rem Промежуточные файлы PyInstaller после сборки не нужны
if exist "%MC_WORK%\build" rd /s /q "%MC_WORK%\build" >nul 2>nul

rem Встроенный Chromium везёт перевод служебных сообщений на ~80 языков (~40 МБ).
rem Оставляем английский и русский: для остальных он сам возьмёт английский.
powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-ChildItem -LiteralPath $env:MC_APPDIR -Recurse -Filter *.pak | Where-Object { $_.Directory.Name -eq 'qtwebengine_locales' -and $_.Name -notin @('en-US.pak','ru.pak') } | Remove-Item -Force" >>"%MC_LOG%" 2>&1
exit /b 0
