@echo off
cd /d "%~dp0"
python -m PyInstaller --onefile --windowed --name ImageShift-3.1 --icon logo.png --add-data "logo.png;." --distpath . --workpath work/build31 --specpath . --noconfirm app.py

