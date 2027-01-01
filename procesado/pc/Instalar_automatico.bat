@echo off
setlocal
title Karaoke Miki - activar la extraccion automatica
set "BASE=%LOCALAPPDATA%\KaraokeMiki"
set "PYW=%BASE%\venv\Scripts\pythonw.exe"
set "HERR=%~dp0."
if not exist "%BASE%\instalado-1.txt" echo Ejecuta antes Extraer.bat una vez. & goto fin
echo Parando el vigilante anterior, si lo hay...
echo x> "%BASE%\parar-vigilante"
ping -n 6 127.0.0.1 >nul
if not exist "%BASE%\auto" mkdir "%BASE%\auto"
copy /y "%~dp0extraer.py" "%BASE%\auto\" >nul || goto error
copy /y "%~dp0vigilar.py" "%BASE%\auto\" >nul || goto error
copy /y "%~dp0tramo.py" "%BASE%\auto\" >nul || goto error
copy /y "%~dp0videos.py" "%BASE%\auto\" >nul || goto error
copy /y "%~dp0ultrastar.py" "%BASE%\auto\" >nul || goto error
copy /y "%~dp0letra.py" "%BASE%\auto\" >nul || goto error
copy /y "%~dp0voces.py" "%BASE%\auto\" >nul || goto error
copy /y "%~dp0afinar.py" "%BASE%\auto\" >nul || goto error
del "%BASE%\parar-vigilante"
powershell -NoProfile -Command "$ErrorActionPreference='Stop'; $l=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Startup')+'\KaraokeMiki.lnk'); $l.TargetPath=$env:PYW; $l.Arguments='\"'+$env:BASE+'\auto\vigilar.py\" --herramientas \"'+$env:HERR+'\"'; $l.Save(); Start-Process $l.FullName" || goto error
echo.
echo Listo: se vigila la carpeta Nuevas, ahora y cada vez que inicies sesion.
goto fin
:error
echo Algo ha fallado. Revisa los mensajes de arriba.
:fin
pause
