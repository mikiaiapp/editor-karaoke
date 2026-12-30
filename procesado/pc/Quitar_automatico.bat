@echo off
title Karaoke Miki - quitar la extraccion automatica
echo x> "%LOCALAPPDATA%\KaraokeMiki\parar-vigilante"
powershell -NoProfile -Command "Remove-Item ([Environment]::GetFolderPath('Startup')+'\KaraokeMiki.lnk') -ErrorAction SilentlyContinue"
echo Quitada. Si estaba procesando un video, termina ese y se para.
pause
