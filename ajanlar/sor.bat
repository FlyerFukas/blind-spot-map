@echo off
chcp 65001 >nul
"%~dp0.venv-ajan\Scripts\python.exe" "%~dp0sor.py" %*
