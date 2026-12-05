@echo off
chcp 65001 >nul
setlocal
rem Собрать и сразу поставить программу на ЭТОТ компьютер.
rem Чтобы получить установщик для другого компьютера — installer.bat.
set "MC_LOG=%~dp0build.log"
echo Сборка MultiConverter %date% %time% > "%MC_LOG%"
echo [MultiConverter] Подробный журнал: %MC_LOG%

rem Если приложение открыто, файлы заняты — закрываем
taskkill /im MultiConverter.exe /f >nul 2>nul

call "%~dp0_build_exe.bat" "%LOCALAPPDATA%\Programs"
if errorlevel 1 goto fail

echo [MultiConverter] Создаю ярлыки на рабочем столе и в меню Пуск...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$exe = Join-Path $env:LOCALAPPDATA 'Programs\MultiConverter\MultiConverter.exe'; $ws = New-Object -ComObject WScript.Shell; foreach ($d in @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'))) { $s = $ws.CreateShortcut((Join-Path $d 'MultiConverter.lnk')); $s.TargetPath = $exe; $s.WorkingDirectory = Split-Path $exe; $s.IconLocation = $exe; $s.Save() }" >>"%MC_LOG%" 2>&1

echo.
echo [MultiConverter] Готово! Версия %MC_VER%: %MC_APPDIR%\MultiConverter.exe
echo Ярлык есть на рабочем столе и в меню Пуск.
echo Пункты в контекстном меню Проводника: в приложении Сервис - Пункты в контекстном меню.
start "" "%MC_APPDIR%\MultiConverter.exe"
timeout /t 15
exit /b 0

:fail
echo.
echo [MultiConverter] Сборка не удалась. Последние строки журнала:
powershell -NoProfile -Command "Get-Content -LiteralPath $env:MC_LOG -Tail 25 -Encoding UTF8"
pause
exit /b 1
