@echo off
echo Starting Alquiler Finder (Streamlit Dashboard)...

echo Installing requirements (if needed)...
pip install -r dashboard\requirements.txt

echo Starting App...
python -m streamlit run dashboard\app.py

pause
