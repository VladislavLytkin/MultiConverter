@echo off
chcp 65001 >nul
setlocal
rem Собрать установщик MultiConverter-Setup-<версия>.exe — для другого компьютера.
rem Программа на ЭТОМ компьютере не меняется.
rem С переменной MC_CI=1 ничего не открывает и не ждёт нажатия клавиш.
set "MC_LOG=%~dp0installer.log"
echo Сборка установщика %date% %time% > "%MC_LOG%"
echo [MultiConverter] Подробный журнал: %MC_LOG%

rem Собираем в отдельную папку, чтобы не трогать установленную программу
call "%~dp0_build_exe.bat" "%LOCALAPPDATA%\MultiConverter-dev\dist"
if errorlevel 1 goto fail

call :find_iscc
if defined ISCC goto have_iscc
echo [MultiConverter] Ставлю Inno Setup 6 — бесплатный сборщик установщиков (один раз)...
winget install --id JRSoftware.InnoSetup -e -s winget --scope user --silent --accept-package-agreements --accept-source-agreements >>"%MC_LOG%" 2>&1
call :find_iscc
if defined ISCC goto have_iscc
rem Пакет без установки «для пользователя» — пробуем обычную (может спросить разрешение)
winget install --id JRSoftware.InnoSetup -e -s winget --silent --accept-package-agreements --accept-source-agreements >>"%MC_LOG%" 2>&1
call :find_iscc
if defined ISCC goto have_iscc
echo [MultiConverter] Не получилось поставить Inno Setup автоматически.
echo Поставь его вручную с https://jrsoftware.org/isdl.php и запусти installer.bat снова.
goto fail

:have_iscc
echo [MultiConverter] Упаковываю установщик...
"%ISCC%" /Q "/DMyVersion=%MC_VER%" "/DSourceDir=%MC_APPDIR%" "/DOutDir=%~dp0." "/DIconFile=%~dp0assets\icon.ico" "%~dp0installer\MultiConverter.iss" >>"%MC_LOG%" 2>&1
if errorlevel 1 goto fail
set "SETUP=%~dp0MultiConverter-Setup-%MC_VER%.exe"
if not exist "%SETUP%" goto fail

rem Копия программы для упаковки уже внутри установщика — сама она больше не нужна.
rem Установщики прошлых версий из папки проекта тоже убираем.
if exist "%LOCALAPPDATA%\MultiConverter-dev\dist" rd /s /q "%LOCALAPPDATA%\MultiConverter-dev\dist" >nul 2>nul
for %%F in ("%~dp0MultiConverter-Setup-*.exe") do if /I not "%%~nxF"=="MultiConverter-Setup-%MC_VER%.exe" (
    del /q "%%~F" >nul 2>nul
    echo [MultiConverter] Удалил старый установщик: %%~nxF
)

echo.
echo [MultiConverter] Готово: %SETUP%
echo Этот один файл можно переписать на флешку или отправить — на другом компьютере
echo достаточно его запустить. Python и прочее там не нужны.
if defined MC_CI exit /b 0
explorer /select,"%SETUP%"
timeout /t 20
exit /b 0

:find_iscc
set "ISCC="
for %%P in ("%LOCALAPPDATA%\Programs\Inno Setup 6" "%ProgramFiles(x86)%\Inno Setup 6" "%ProgramFiles%\Inno Setup 6" "%LOCALAPPDATA%\Programs\Inno Setup 7" "%ProgramFiles%\Inno Setup 7" "%ProgramFiles(x86)%\Inno Setup 7") do (
    if not defined ISCC if exist "%%~P\ISCC.exe" set "ISCC=%%~P\ISCC.exe"
)
if not defined ISCC for /f "delims=" %%I in ('where ISCC.exe 2^>nul') do if not defined ISCC set "ISCC=%%I"
exit /b 0

:fail
echo.
echo [MultiConverter] Установщик собрать не удалось. Последние строки журнала:
powershell -NoProfile -Command "Get-Content -LiteralPath $env:MC_LOG -Tail 25 -Encoding UTF8"
if not defined MC_CI pause
exit /b 1
