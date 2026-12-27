@echo off
setlocal
cd /d "%~dp0"
title ACE SWAPPING PRO - Instalador de cabeca e cabelo

echo ================================================
echo   ACE SWAPPING PRO - Preparacao do Python
echo ================================================
echo.

set "PYTHON_EXE="
where py >nul 2>nul
if not errorlevel 1 (
  py -3.10 -c "import struct,sys; assert struct.calcsize('P')*8==64" >nul 2>nul
  if not errorlevel 1 for /f "delims=" %%P in ('py -3.10 -c "import sys; print(sys.executable)"') do set "PYTHON_EXE=%%P"
)

if not defined PYTHON_EXE (
  if exist "%LocalAppData%\Programs\Python\Python310\python.exe" (
    "%LocalAppData%\Programs\Python\Python310\python.exe" -c "import struct,sys; assert sys.version_info[:2]==(3,10) and struct.calcsize('P')*8==64" >nul 2>nul
    if not errorlevel 1 set "PYTHON_EXE=%LocalAppData%\Programs\Python\Python310\python.exe"
  )
)

if not defined PYTHON_EXE (
  echo Python 3.10 x64 nao encontrado. Baixando instalador oficial...
  set "PY_INSTALLER=%TEMP%\python-3.10.11-amd64.exe"
  powershell -NoProfile -ExecutionPolicy Bypass -Command "Invoke-WebRequest -UseBasicParsing 'https://www.python.org/ftp/python/3.10.11/python-3.10.11-amd64.exe' -OutFile '%TEMP%\python-3.10.11-amd64.exe'"
  if errorlevel 1 (
    echo ERRO: nao foi possivel baixar o Python. Verifique sua internet.
    pause
    exit /b 1
  )
  echo Instalando Python 3.10 de 64 bits para este usuario...
  start /wait "" "%TEMP%\python-3.10.11-amd64.exe" /quiet InstallAllUsers=0 PrependPath=1 Include_launcher=1 Include_test=0
  if errorlevel 1 (
    echo ERRO: instalacao do Python falhou.
    pause
    exit /b 1
  )
  if exist "%LocalAppData%\Programs\Python\Python310\python.exe" set "PYTHON_EXE=%LocalAppData%\Programs\Python\Python310\python.exe"
)

if not defined PYTHON_EXE (
  echo ERRO: Python 3.10 x64 nao foi localizado apos a instalacao.
  pause
  exit /b 1
)

echo Python encontrado:
"%PYTHON_EXE%" --version
echo.
echo Agora serao instaladas as dependencias e os modelos do GHOST 2.0.
echo O download dos modelos pode ocupar varios GB.
echo.
"%PYTHON_EXE%" setup_ghost_cpu.py
if errorlevel 1 (
  echo.
  echo A instalacao do GHOST falhou. Leia o erro acima.
  pause
  exit /b 1
)

echo.
echo Instalacao concluida.
pause
