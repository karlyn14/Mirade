@echo off
cd /d "%~dp0"
py -3.11 scripts\build_dashboard_data.py
py -3.11 scripts\build_attribution_data.py
py -3.11 scripts\serve_live.py