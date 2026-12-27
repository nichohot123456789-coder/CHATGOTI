@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title ACE SWAPPING PRO - Instalador de cabeca e cabelo

set "PY_INSTALLER=%~dp0python-3.10.11-amd64.exe"
set "PY_LOCAL_INSTALLER=1"
set "PY_LOG=%TEMP%\ace-python-install.log"
set "PYTHON_EXE="

echo ================================================
echo   ACE SWAPPING PRO - Preparacao do Python
echo ================================================
echo.
echo Verificando Python 3.10 de 64 bits...

where py >nul 2>nul
if not errorlevel 1 (
  py -3.10 -c "import struct,sys; assert sys.version_info[:2]==(3,10) and struct.calcsize('P')*8==64" >nul 2>nul
  if not errorlevel 1 for /f "delims=" %%P in ('py -3.10 -c "import sys; print(sys.executable)"') do set "PYTHON_EXE=%%P"
)

if not defined PYTHON_EXE if exist "%LocalAppData%\Programs\Python\Python310\python.exe" (
  "%LocalAppData%\Programs\Python\Python310\python.exe" -c "import struct,sys; assert sys.version_info[:2]==(3,10) and struct.calcsize('P')*8==64" >nul 2>nul
  if not errorlevel 1 set "PYTHON_EXE=%LocalAppData%\Programs\Python\Python310\python.exe"
)

if not defined PYTHON_EXE (
  echo.
  echo Python 3.10 x64 nao encontrado.
  if not exist "%PY_INSTALLER%" (
    set "PY_LOCAL_INSTALLER=0"
    set "PY_INSTALLER=%TEMP%\python-3.10.11-amd64.exe"
    echo O instalador nao esta na pasta. Tentando baixar como alternativa...
    where curl.exe >nul 2>nul
    if errorlevel 1 (
      echo ERRO: curl.exe nao foi encontrado no Windows.
      pause
      exit /b 1
    )
    del /q "%PY_INSTALLER%" >nul 2>nul
    curl.exe --fail --location --retry 3 --retry-delay 2 --connect-timeout 20 --output "%PY_INSTALLER%" "https://www.python.org/ftp/python/3.10.11/python-3.10.11-amd64.exe"
    if errorlevel 1 (
      echo ERRO: falha ao baixar o Python. Verifique a internet e tente novamente.
      pause
      exit /b 1
    )
  ) else (
    echo Usando instalador do Python incluido nesta pasta.
  )
  if not exist "%PY_INSTALLER%" (
    echo ERRO: o instalador nao foi baixado.
    pause
    exit /b 1
  )
  for %%I in ("%PY_INSTALLER%") do if %%~zI LSS 10000000 (
    echo ERRO: o arquivo baixado esta incompleto ou invalido.
    del /q "%PY_INSTALLER%" >nul 2>nul
    pause
    exit /b 1
  )

  echo.
  echo Verificando assinatura digital do instalador...
  powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=Get-AuthenticodeSignature -LiteralPath '%PY_INSTALLER%'; if ($s.Status -ne 'Valid' -or $s.SignerCertificate.Subject -notlike '*Python Software Foundation*') { Write-Error ('Assinatura invalida: ' + $s.Status); exit 1 }"
  if errorlevel 1 (
    echo ERRO: a assinatura do instalador nao foi validada. O arquivo nao sera executado.
    del /q "%PY_INSTALLER%" >nul 2>nul
    pause
    exit /b 1
  )

  echo.
  echo Instalando Python 3.10 x64...
  echo Uma janela de progresso do instalador sera exibida.
  echo Log: "%PY_LOG%"
  del /q "%PY_LOG%" >nul 2>nul
  start /wait "" "%PY_INSTALLER%" /passive InstallAllUsers=0 PrependPath=1 Include_launcher=1 Include_test=0 /log "%PY_LOG%"
  set "INSTALL_EXIT=%ERRORLEVEL%"
  if not "%INSTALL_EXIT%"=="0" if not "%INSTALL_EXIT%"=="3010" (
    echo.
    echo ERRO: instalador do Python retornou codigo %INSTALL_EXIT%.
    echo Consulte o log: "%PY_LOG%"
    if exist "%PY_LOG%" type "%PY_LOG%" | more
    pause
    exit /b 1
  )

  echo.
  echo Confirmando a instalacao...
  where py >nul 2>nul
  if not errorlevel 1 (
    py -3.10 -c "import struct,sys; assert sys.version_info[:2]==(3,10) and struct.calcsize('P')*8==64" >nul 2>nul
    if not errorlevel 1 for /f "delims=" %%P in ('py -3.10 -c "import sys; print(sys.executable)"') do set "PYTHON_EXE=%%P"
  )
  if not defined PYTHON_EXE if exist "%LocalAppData%\Programs\Python\Python310\python.exe" (
    "%LocalAppData%\Programs\Python\Python310\python.exe" -c "import struct,sys; assert sys.version_info[:2]==(3,10) and struct.calcsize('P')*8==64" >nul 2>nul
    if not errorlevel 1 set "PYTHON_EXE=%LocalAppData%\Programs\Python\Python310\python.exe"
  )
)

if not defined PYTHON_EXE (
  echo.
  echo ERRO: Python 3.10 x64 nao foi localizado apos a instalacao.
  echo Consulte o log do instalador: "%PY_LOG%"
  pause
  exit /b 1
)

echo.
echo Python instalado e validado:
"%PYTHON_EXE%" --version
echo Caminho: "%PYTHON_EXE%"
echo.
echo Agora serao instaladas as dependencias e os modelos do GHOST 2.0.
echo O download dos modelos pode ocupar varios GB e tera indicacao de progresso.
echo.
"%PYTHON_EXE%" -u setup_ghost_cpu.py
if errorlevel 1 (
  echo.
  echo A instalacao do GHOST falhou. Leia a mensagem de erro acima.
  pause
  exit /b 1
)

echo.
echo Instalacao concluida.
pause
