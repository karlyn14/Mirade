@echo off
cd /d "%~dp0"
rem Starts MIRADE on this computer and opens it in your browser. Close this window to stop it.
py -3.11 scripts\serve_live.py
