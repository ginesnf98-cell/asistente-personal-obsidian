@echo off
rem Arranca el bot y lo reinicia si se cae. Ejecutar desde la carpeta del proyecto.
cd /d %~dp0
:loop
python -m asistente
echo Bot caido. Reiniciando en 10 segundos...
timeout /t 10 /nobreak
goto loop
