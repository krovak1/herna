@echo off
REM Herna je primarne pro Linux (Proton). Na Windows jde jen prohlizet knihovnu.
cd /d "%~dp0"
python -c "import PyQt6.QtWidgets" 2>nul || python -m pip install -r requirements.txt
python herna.py %*
