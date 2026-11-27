@echo off
setlocal
rem =====================================================================
rem  Banner-Tool starten
rem  1. startet den Bildtausch-Dienst (Python, ohne Fenster im Hintergrund)
rem  2. oeffnet den Banner-Set-Generator im Browser
rem  Laeuft der Dienst schon, beendet sich der zweite Start von selbst.
rem =====================================================================
cd /d "%~dp0"
set "SCRIPT=%~dp0offer_bildtausch.py"
set "TOOL=%~dp0banner-set-generator.html"

where pythonw >nul 2>&1
if not errorlevel 1 goto :pythonw
where pyw >nul 2>&1
if not errorlevel 1 goto :pyw
where python >nul 2>&1
if not errorlevel 1 goto :python
echo.
echo   Python wurde nicht gefunden - der Banner-Set-Generator startet
echo   ohne Backend-Anbindung (Export funktioniert trotzdem).
timeout /t 6 >nul
goto :tool

:pythonw
start "" pythonw "%SCRIPT%" --server
goto :tool

:pyw
start "" pyw -3 "%SCRIPT%" --server
goto :tool

:python
start "Bildtausch-Dienst" /min python "%SCRIPT%" --server

:tool
start "" "%TOOL%"
exit /b
