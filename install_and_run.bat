@echo off
echo Installing Python packages...
python -m pip install --upgrade pip
python -m pip install streamlit==1.28.1 requests==2.31.0 pandas==2.1.1

echo Starting application...
python -m streamlit run app.py

pause