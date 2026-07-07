@echo off
rem Installe un guetteur invisible qui reveille Clawdy quand l'app de
rem bureau Claude s'ouvre (ne lance PAS la mascotte au demarrage de Windows)
python "%~dp0installer_demarrage_auto.py"
echo.
pause
