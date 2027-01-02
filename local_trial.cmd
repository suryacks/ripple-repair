@echo off
cd /d %~dp0
.venv\Scripts\python.exe -u -m ripple.local_trial %*
