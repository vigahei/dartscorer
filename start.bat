@echo off
rem Doppelklick: holt die neueste Version und startet den Dart-Scorer (Windows).
cd /d "%~dp0"
title Dart-Scorer
rem Direkt aus der ZIP gestartet? Dann liegt alles nur in einem Temp-Ordner.
echo "%~dp0" | findstr /i /c:"\Temp\" >nul && (
  echo.
  echo  Die App wurde direkt aus der ZIP-Datei gestartet - so geht es nicht.
  echo  1. Fenster schliessen.
  echo  2. ZIP-Datei mit Rechtsklick - "Alle extrahieren" z.B. nach Dokumente entpacken.
  echo  3. Im entpackten Ordner installieren.bat doppelklicken.
  echo.
  pause
  exit /b
)
echo Suche nach Updates ...
git pull --ff-only
if errorlevel 1 echo Update nicht moeglich (kein Internet?) - starte die vorhandene Version.
echo.
rem Einmalig: Verknuepfung "Dart Scorer" mit Icon auf den Desktop legen
if not exist ".icon_gesetzt" (
  powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Dart Scorer.lnk');$s.TargetPath='%~dp0start.bat';$s.WorkingDirectory='%~dp0';$s.IconLocation='%~dp0web\icon\icon.ico';$s.Save()" >nul 2>nul && echo.>".icon_gesetzt"
)
set PY=python
where py >nul 2>nul && set PY=py -3
rem Fehlen Pakete (Kameras, Ton ...)? Dann sichtbar nachinstallieren.
%PY% -c "import cv2, numpy, scipy, pygame, paho.mqtt" >nul 2>nul
if errorlevel 1 (
  echo Installiere fehlende Pakete, das dauert beim ersten Mal ein paar Minuten ...
  %PY% -m pip install -r requirements.txt
  %PY% -c "import pygame" >nul 2>nul || %PY% -m pip install pygame-ce
  echo.
) else (
  %PY% -m pip install -q -r requirements.txt >nul 2>nul
)
%PY% app.py %*
echo.
echo Dart-Scorer beendet.
pause
