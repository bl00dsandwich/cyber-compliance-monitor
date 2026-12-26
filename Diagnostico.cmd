@echo off
rem Comprueba Python y la conexion con cada fuente. No modifica la vigilancia.
set "LEXMON_SINPAUSA=1"
call "%~dp0Iniciar.cmd" --diagnostico %*
set "RC=%errorlevel%"
pause
exit /b %RC%
