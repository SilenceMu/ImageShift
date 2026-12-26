@echo off
cd /d "%~dp0.."
python -m PyInstaller --onefile --windowed --name ImageShift-3.1 --icon assets/logo.png --add-data "assets/logo.png;assets" --distpath . --workpath work/build31 --specpath . --noconfirm windows/app.py
