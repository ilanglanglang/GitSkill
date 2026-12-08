@echo off
setlocal
cd /d "%~dp0"
set "PY=%~dp0runtime\python.exe"
if not exist "%PY%" (
  echo Twins is not installed. Run install.cmd first.
  pause
  exit /b 1
)
echo.
echo Paste a video link (Bilibili / Douyin / YouTube / TikTok) and press Enter.
echo.
set /p "LINK=Link: "
if "%LINK%"=="" exit /b 1
"%PY%" -I -X utf8 -u -B "%~dp0tools\url_import.py" "%LINK%" "%~dp0downloads"
echo.
pause
