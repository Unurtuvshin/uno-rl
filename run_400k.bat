@echo off
cd /d "%~dp0"
echo Training 400K games. Works offline. Keep this window open and the PC plugged in.
python -X utf8 repeats_400k.py --hours 3.5 %*
echo.
echo You can close this window now.
pause
