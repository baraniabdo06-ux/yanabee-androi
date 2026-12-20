@echo off
chcp 65001 >nul
py -m pip install -r requirements.txt
py app\main.py
pause
