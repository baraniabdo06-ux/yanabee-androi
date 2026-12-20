@echo off
chcp 65001 >nul
cd /d "%~dp0"
py -m pip install --upgrade pip
py -m pip install -r requirements.txt
py -m PyInstaller --noconfirm --clean --windowed --name "الينابيع النقية" --add-data "app\assets;app\assets" app\main.py
 echo.
echo انتهى البناء إن لم تظهر أخطاء. افحص مجلد dist.
pause
