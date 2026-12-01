@echo off
title CSV-приёмник
cd /d "%~dp0"
if not exist "csv_hub.py" cd /d "%~dp0.."
if not exist "csv" mkdir "csv"
start "CSV-приёмник" /min python csv_hub.py
timeout /t 2 /nobreak >nul
start "" "http://127.0.0.1:8765"
exit
