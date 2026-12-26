@echo off
cd /d "%~dp0"
echo Starting India Macro ^& Sector Dashboard at http://localhost:8501 ...
echo (Close this window to stop the dashboard.)
python -m streamlit run app\main.py
pause
