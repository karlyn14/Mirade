@echo off
cd /d "%~dp0"
py -3.11 scripts\build_dashboard_data.py
start "" http://127.0.0.1:8000/welcome.html
py -3.11 -m http.server 8000 --bind 127.0.0.1 --directory dashboard
py -3.11 scripts\build_attribution_data.py