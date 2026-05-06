@echo off
REM run_app.bat - Run Stocklytics Flask app with virtual environment

echo Activating virtual environment...
call .venv\Scripts\activate.bat

echo Starting Flask app...
echo.
echo Access the app at: http://localhost:5000
echo Sector Search: http://localhost:5000/
echo Geopolitics: http://localhost:5000/geopolitics
echo.
echo Press Ctrl+C to stop the server
echo.

python run.py

pause
