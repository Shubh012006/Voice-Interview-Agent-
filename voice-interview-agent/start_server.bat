@echo off
echo ============================================
echo   Voice Interview Practice Agent
echo ============================================
echo.
echo Starting server...
echo Once ready, open: http://127.0.0.1:7860
echo Press Ctrl+C to stop the server.
echo.
cd /d "%~dp0"
python app.py
pause
