@echo off
setlocal
cd /d "%~dp0"
echo === ACE SWAPPING PRO - instalacao e compilacao ===
where py >nul 2>nul
if errorlevel 1 (
  echo Python nao encontrado. Instale Python 3.10 x64 em https://www.python.org/downloads/release/python-31011/
  echo Marque "Add Python to PATH" durante a instalacao.
  pause
  exit /b 1
)
py -3.10 -m venv .venv
if errorlevel 1 goto erro
call .venv\Scripts\activate
python -m pip install --upgrade pip setuptools wheel
if errorlevel 1 goto erro
pip install -r requirements.txt
if errorlevel 1 goto erro
pip install pyinstaller
if errorlevel 1 goto erro
pyinstaller --noconfirm --clean --windowed --name "ACE SWAPPING PRO" --collect-all insightface --collect-all onnxruntime --collect-all cv2 --collect-all imageio_ffmpeg app.py
if errorlevel 1 goto erro
copy /Y setup_ghost_cpu.py "dist\ACE SWAPPING PRO\setup_ghost_cpu.py" >nul
copy /Y requirements-ghost-cpu.txt "dist\ACE SWAPPING PRO\requirements-ghost-cpu.txt" >nul
copy /Y INSTALAR_CABECA_CPU.bat "dist\ACE SWAPPING PRO\INSTALAR_CABECA_CPU.bat" >nul
copy /Y ghost_video.py "dist\ACE SWAPPING PRO\ghost_video.py" >nul
echo.
echo PRONTO: dist\ACE SWAPPING PRO\ACE SWAPPING PRO.exe
echo Na primeira execucao, o modelo de IA sera baixado automaticamente.
pause
exit /b 0
:erro
echo.
echo Ocorreu um erro. Confira a mensagem acima.
pause
exit /b 1
