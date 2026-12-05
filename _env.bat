@echo off
rem Общая подготовка: окружение Python лежит ВНЕ OneDrive (в %LOCALAPPDATA%),
rem чтобы OneDrive не синхронизировал сотни мегабайт библиотек.
set "MC_ROOT=%~dp0"
set "MC_WORK=%LOCALAPPDATA%\MultiConverter-dev"
set "MC_VENV=%MC_WORK%\venv"
set "MC_PY=%MC_VENV%\Scripts\python.exe"
if not defined MC_LOG set "MC_LOG=%MC_WORK%\setup.log"
if not exist "%MC_WORK%" mkdir "%MC_WORK%"
if exist "%MC_PY%" goto deps

echo [MultiConverter] Создаю окружение Python: %MC_VENV%
where py >nul 2>nul
if %errorlevel%==0 (
    py -3 -m venv "%MC_VENV%" >>"%MC_LOG%" 2>&1
) else (
    python -m venv "%MC_VENV%" >>"%MC_LOG%" 2>&1
)
if not exist "%MC_PY%" (
    echo [MultiConverter] Не найден Python 3.10+. Поставь его с python.org или добавь Anaconda в PATH.
    exit /b 1
)

:deps
rem Переустанавливаем зависимости, только если requirements.txt изменился
fc /b "%MC_ROOT%requirements.txt" "%MC_WORK%\requirements.installed" >nul 2>nul
if %errorlevel%==0 exit /b 0
echo [MultiConverter] Ставлю зависимости (первый раз пару минут)...
"%MC_PY%" -m pip install --disable-pip-version-check -q --upgrade pip >>"%MC_LOG%" 2>&1
"%MC_PY%" -m pip install --disable-pip-version-check --retries 10 --timeout 60 -r "%MC_ROOT%requirements.txt" >>"%MC_LOG%" 2>&1
if errorlevel 1 exit /b 1
copy /y "%MC_ROOT%requirements.txt" "%MC_WORK%\requirements.installed" >nul
exit /b 0
