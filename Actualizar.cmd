@echo off
rem Consulta las normas vigiladas sin abrir ventanas. Apto para el Programador de tareas.
rem Codigos: 0 correcto, 1 error de arranque, 2 alguna fuente con error, 3 ya estaba abierto.
set "LEXMON_SINPAUSA=1"
call "%~dp0Iniciar.cmd" --actualizar %*
exit /b %errorlevel%
