@echo off
rem SDS-07 IT Servis Masasi - Windows icin tek tikla baslatma
setlocal
cd /d "%~dp0"

if exist ".venv\Scripts\python.exe" goto :ready

rem Python'u bul: once "py" baslaticisi, sonra "python"
set "PY="
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>&1 && set "PY=py -3"
if not defined PY python -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>&1 && set "PY=python"
if not defined PY (
  echo.
  echo  Python 3.11 veya daha yenisi bulunamadi.
  echo  https://www.python.org/downloads/ adresinden indirip kurun.
  echo  Kurulumda "Add python.exe to PATH" kutusunu isaretlemeyi unutmayin.
  echo.
  start "" https://www.python.org/downloads/
  pause
  exit /b 1
)

echo Ilk kurulum yapiliyor (internet gerekir, 1-2 dakika surebilir)...
%PY% -m venv .venv || goto :hata
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt || goto :hata

:ready
if not exist "servicedesk.db" (
  echo Demo verisi yukleniyor...
  ".venv\Scripts\python.exe" -m scripts.seed --reset || goto :hata
)
echo.
echo  Uygulama calisiyor: http://localhost:8000
echo  Bu pencere acik kaldigi surece sistem calisir. Kapatmak icin pencereyi kapatin veya Ctrl+C.
echo.
start "" http://localhost:8000
".venv\Scripts\python.exe" -m uvicorn app.main:app --port 8000
pause
exit /b 0

:hata
echo.
echo  Kurulum basarisiz oldu. Internet baglantinizi kontrol edip tekrar deneyin.
echo  Sorun surerse .venv klasorunu silip baslat.bat'i yeniden calistirin.
pause
exit /b 1
