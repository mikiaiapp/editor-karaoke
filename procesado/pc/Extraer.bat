@echo off
setlocal
title Karaoke Miki - extraer canciones
pushd "%~dp0" || goto error
set "BASE=%LOCALAPPDATA%\KaraokeMiki"
set "UV=%BASE%\uv\uv.exe"
set "PY=%BASE%\venv\Scripts\python.exe"
set "UV_PYTHON_INSTALL_DIR=%BASE%\python"
set "UV_CACHE_DIR=%BASE%\cache"
set "HF_HOME=%BASE%\modelos\hf"
set "TORCH_HOME=%BASE%\modelos\torch"
set PYTHONUTF8=1
set HF_HUB_DISABLE_SYMLINKS_WARNING=1
set PYTHONDONTWRITEBYTECODE=1
if exist "%BASE%\instalado-1.txt" goto extraer

echo Primera vez: se instalan las herramientas en %BASE% (varios GB, solo esta vez).
if not exist "%BASE%\uv" mkdir "%BASE%\uv"
if not exist "%UV%" powershell -NoProfile -Command "$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue'; Invoke-WebRequest https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-pc-windows-msvc.zip -OutFile $env:BASE\uv.zip; Expand-Archive $env:BASE\uv.zip $env:BASE\uv -Force; Remove-Item $env:BASE\uv.zip" || goto error
if not exist "%PY%" "%UV%" venv --python 3.11 "%BASE%\venv" || goto error
set "TORCH=https://download.pytorch.org/whl/cpu"
set "NVIDIA="
where nvidia-smi >nul 2>nul && set "TORCH=https://download.pytorch.org/whl/cu124" && set "NVIDIA=nvidia-cublas-cu12 nvidia-cudnn-cu12==9.*"
"%UV%" pip install --python "%PY%" torch==2.5.1 torchaudio==2.5.1 --index-url %TORCH% || goto error
"%UV%" pip install --python "%PY%" -r requisitos.txt %NVIDIA% || goto error
"%PY%" extraer.py --preparar || goto error
echo ok> "%BASE%\instalado-1.txt"

:extraer
"%PY%" extraer.py %*
if errorlevel 1 goto error
echo.
pause
popd
exit /b 0

:error
echo.
echo Algo ha fallado. Revisa los mensajes de arriba.
pause
popd
exit /b 1
