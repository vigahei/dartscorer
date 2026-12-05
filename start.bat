@echo off
rem Doppelklick: holt die neueste Version und startet den Dart-Scorer (Windows).
cd /d "%~dp0"
title Dart-Scorer
echo Suche nach Updates ...
git pull --ff-only
if errorlevel 1 echo Update nicht moeglich (kein Internet?) - starte die vorhandene Version.
echo.
rem Einmalig: Verknuepfung "Dart Scorer" mit Icon auf den Desktop legen
if not exist ".icon_gesetzt" (
  powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Dart Scorer.lnk');$s.TargetPath='%~dp0start.bat';$s.WorkingDirectory='%~dp0';$s.IconLocation='%~dp0web\icon\icon.ico';$s.Save()" >nul 2>nul && echo.>".icon_gesetzt"
)
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 -m pip install -q -r requirements.txt >nul 2>nul
  py -3 app.py %*
) else (
  python -m pip install -q -r requirements.txt >nul 2>nul
  python app.py %*
)
echo.
echo Dart-Scorer beendet.
pause
