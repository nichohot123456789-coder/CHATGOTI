@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo Python Launcher nao encontrado. Instale Python 3.10 x64 e marque Add Python to PATH.
  pause
  exit /b 1
)
py -3.10 -c "import struct,sys; print('Python',sys.version); assert struct.calcsize('P')*8==64" 
if errorlevel 1 (
  echo E necessario Python 3.10 de 64 bits.
  pause
  exit /b 1
)
py -3.10 setup_ghost_cpu.py
if errorlevel 1 (
  echo.
  echo A instalacao falhou. Confira a mensagem acima.
  pause
  exit /b 1
)
echo.
echo Instalacao da troca de cabeca/cabelo concluida.
pause
