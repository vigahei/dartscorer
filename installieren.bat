@echo off
rem Einmalige Einrichtung auf einem Windows-PC. Doppelklick auf diese Datei im Ordner "dartscorer".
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
  echo.
  echo Git wurde installiert. Bitte dieses Fenster schliessen und installieren.bat noch einmal starten.
  pause
  exit /b
)
rem Als ZIP heruntergeladen? Dann den Ordner mit GitHub verbinden, damit Updates ankommen.
if not exist ".git" (
  echo Verbinde den Ordner mit GitHub fuer automatische Updates ...
  git init -q
  git remote add origin https://github.com/vigahei/dartscorer.git
  git fetch -q origin main
  if errorlevel 1 (
    echo GitHub nicht erreichbar - Updates gehen erst, wenn das klappt. Der Rest wird trotzdem eingerichtet.
  ) else (
    git checkout -q -f -B main origin/main
    git branch -q --set-upstream-to=origin/main main
    echo Verbunden.
  )
)
echo.
echo Installiere die Python-Pakete (Kameras, Erkennung, Ton, Online-Duell) ...
py -3 -m pip install --upgrade pip
py -3 -m pip install -r requirements.txt
echo.
if not exist ".elevenlabs_key" (
  echo Optional: ElevenLabs-Key fuer neue Spielernamen. Ohne Key einfach Enter druecken.
  py -3 ansagen_erzeugen.py --key-speichern --optional
)
echo.
echo Lege die Verknuepfung "Dart Scorer" mit Icon auf den Desktop ...
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Dart Scorer.lnk'); $s.TargetPath='%~dp0start.bat'; $s.WorkingDirectory='%~dp0'; $s.IconLocation='%~dp0web\icon\icon.ico'; $s.Save()" && echo.>".icon_gesetzt"
echo.
echo Fertig! Ab jetzt einfach "Dart Scorer" auf dem Desktop doppelklicken.
echo Beim ersten Start fragt Windows evtl., ob Python ins Netzwerk darf: "Zulassen" klicken (fuers Handy).
pause
