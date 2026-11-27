@echo off
setlocal EnableExtensions
rem =====================================================================
rem  Banner-Set-Generator aktualisieren
rem  Holt die neueste Version von GitHub (Branch "main").
rem  Formate und Einstellungen liegen im Browser und bleiben erhalten.
rem  Mit Git: "git pull". Ohne Git: Download der neuesten Version als ZIP.
rem =====================================================================

rem Sich selbst nach %TEMP% kopieren und von dort laufen lassen, damit das
rem Update dieser Datei den laufenden Vorgang nicht stoert.
if /i not "%~1"=="--run" (
  copy /y "%~f0" "%TEMP%\bsg-update.bat" >nul
  "%TEMP%\bsg-update.bat" --run "%~dp0."
)

cd /d "%~2" 2>nul
if errorlevel 1 goto :keinordner
title Banner-Set-Generator aktualisieren
set "REPO_URL=https://github.com/Dinosbs/offer-images"
echo.
echo   Banner-Set-Generator - Update
echo   =============================
echo   Ordner: %CD%
echo.

rem Laufenden Bildtausch-Dienst beenden, damit danach die neue Version startet
curl -s -m 3 -X POST http://127.0.0.1:47815/api/shutdown >nul 2>&1

where git >nul 2>&1
if errorlevel 1 goto :ohnegit
if not exist ".git" goto :ohnegit

rem ---------------------------------------------------------------- Git
echo   Suche nach Updates ...
git fetch --quiet origin main
if errorlevel 1 (
  echo.
  echo   [FEHLER] Keine Verbindung zu GitHub. Internet/VPN pruefen und erneut versuchen.
  goto :fertig
)
for /f "delims=" %%b in ('git rev-parse --abbrev-ref HEAD 2^>nul') do set "BRANCH=%%b"
if /i not "%BRANCH%"=="main" (
  echo   Wechsle auf den Branch main ...
  git checkout --quiet main 2>nul || git checkout --quiet -b main origin/main
)
for /f "delims=" %%i in ('git rev-parse HEAD 2^>nul') do set "LOCAL=%%i"
for /f "delims=" %%i in ('git rev-parse origin/main') do set "REMOTE=%%i"
if "%LOCAL%"=="%REMOTE%" (
  echo   Du hast bereits die neueste Version.
  goto :version
)

git diff --quiet HEAD -- 2>nul
if errorlevel 1 goto :lokal
git merge --ff-only --quiet origin/main
if errorlevel 1 goto :lokal
echo   Update installiert.
goto :version

:lokal
echo.
echo   Achtung: Folgende Dateien wurden in diesem Ordner veraendert:
git status --short --untracked-files=no
echo.
echo   Sie werden durch die neue Version ersetzt.
echo   Exportierte Bilder, Projekte und eigene Dateien bleiben erhalten.
choice /c JN /m "  Fortfahren"
if errorlevel 2 goto :abbruch
git reset --hard --quiet origin/main
if errorlevel 1 (
  echo   [FEHLER] Update fehlgeschlagen.
  goto :fertig
)
echo   Update installiert.

:version
echo.
echo   Aktuelle Version:
git log -1 --format="    %%cd  %%s" --date=format:"%%d.%%m.%%Y %%H:%%M"
goto :starten

rem ------------------------------------------------------- ohne Git (ZIP)
:ohnegit
echo   Git ist hier nicht verfuegbar - lade die neueste Version als ZIP ...
set "TMPZ=%TEMP%\bsg-update.zip"
set "TMPD=%TEMP%\bsg-update"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -UseBasicParsing -Uri '%REPO_URL%/archive/refs/heads/main.zip' -OutFile '%TMPZ%'; if (Test-Path '%TMPD%') { Remove-Item -Recurse -Force '%TMPD%' }; Expand-Archive -Path '%TMPZ%' -DestinationPath '%TMPD%' -Force"
if errorlevel 1 (
  echo.
  echo   [FEHLER] Download fehlgeschlagen. Internet/VPN pruefen oder manuell laden:
  echo   %REPO_URL%
  goto :fertig
)
for /d %%d in ("%TMPD%\*") do xcopy "%%d\*" "%CD%\." /e /y /q /i >nul
if errorlevel 1 (
  echo   [FEHLER] Dateien konnten nicht kopiert werden. Ist die HTML-Datei noch geoeffnet?
  goto :fertig
)
echo   Update installiert.

rem -------------------------------------------------------------- Ende
:starten
echo.
choice /c JN /m "  Banner-Tool jetzt starten"
if errorlevel 2 goto :fertig
if not exist "%CD%\Banner-Tool starten.bat" goto :nurtool
start "" /min cmd /c ""%CD%\Banner-Tool starten.bat""
goto :fertig
:nurtool
start "" "%CD%\banner-set-generator.html"
goto :fertig

:keinordner
echo   [FEHLER] Ordner nicht gefunden: "%~2"
goto :fertig

:abbruch
echo   Abgebrochen - nichts geaendert.

:fertig
echo.
pause
exit /b
