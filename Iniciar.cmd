@echo off
setlocal
cd /d "%~dp0"
if not defined LEXMON_SINPAUSA title LexMon
if not exist "lexmon.py" goto incompleto
if not exist "interfaz\index.html" goto incompleto
set "PY=py -3"
%PY% -c "import sys,sqlite3; sys.exit(sys.version_info < (3,10))" >nul 2>&1
if not errorlevel 1 goto ejecutar
set "PY=python"
%PY% -c "import sys,sqlite3; sys.exit(sys.version_info < (3,10))" >nul 2>&1
if not errorlevel 1 goto ejecutar
echo No se puede usar Python 3.10 o posterior en este equipo.
echo.
echo  - Si no esta instalado: https://www.python.org/downloads/windows/
echo  - Si ya lo esta, puede bloquearlo una directiva (AppLocker, WDAC o GPO).
echo    Pruebalo con:  py -3 --version
if not defined LEXMON_SINPAUSA pause
exit /b 1
:incompleto
echo Extrae TODO el ZIP antes de ejecutar LexMon.
if not defined LEXMON_SINPAUSA pause
exit /b 1
:ejecutar
%PY% -B -u lexmon.py %*
set "RC=%errorlevel%"
if not "%RC%"=="0" if not defined LEXMON_SINPAUSA pause
exit /b %RC%
