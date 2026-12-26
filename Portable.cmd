@echo off
rem Guarda los datos junto al programa. Desde entonces, todos los .cmd usan esa carpeta.
if not exist "%~dp0datos\" mkdir "%~dp0datos"
if not exist "%~dp0datos\" (
  echo No se puede escribir en esta carpeta.
  pause
  exit /b 1
)
call "%~dp0Iniciar.cmd" %*
exit /b %errorlevel%
