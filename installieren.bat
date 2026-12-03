@echo off
rem Einmalige Einrichtung auf einem Windows-Laptop. Doppelklick auf diese Datei im Ordner "dartscorer".
cd /d "%~dp0"
title Dart-Scorer einrichten
echo === Dart-Scorer einrichten ===
echo.
where py >nul 2>nul
if %errorlevel% neq 0 (
  echo Python fehlt. Wird jetzt ueber winget installiert ...
  winget install -e --id Python.Python.3.13 --accept-source-agreements --accept-package-agreements
  echo.
  echo Python wurde installiert. Bitte dieses Fenster schliessen und installieren.bat noch einmal starten.
  pause
  exit /b
)
where git >nul 2>nul
if %errorlevel% neq 0 (
  echo Git fehlt. Wird jetzt ueber winget installiert ...
  winget install -e --id Git.Git --accept-source-agreements --accept-package-agreements
)
echo.
echo Installiere die Python-Pakete (Kameras, Erkennung, Ton) ...
py -3 -m pip install --upgrade pip
py -3 -m pip install -r requirements.txt
echo.
echo Lege die Verknuepfung "Dart-Scorer" auf dem Desktop an ...
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Dart-Scorer.lnk'); $s.TargetPath='%~dp0start.bat'; $s.WorkingDirectory='%~dp0'; $s.Save()"
echo.
echo Fertig! Ab jetzt einfach "Dart-Scorer" auf dem Desktop doppelklicken.
pause
