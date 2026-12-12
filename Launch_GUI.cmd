@echo off
setlocal
cd /d "%~dp0"
py -3.13 -c "import tkinter" >nul 2>&1
if errorlevel 1 goto missing
start "" /b pyw -3.13 -B "%~dp0Launch_GUI.pyw"
exit /b 0
:missing
echo Install Python 3.13 64-bit with Tcl/Tk and the Python Launcher.
echo Then double-click Launch_GUI.pyw or this file again.
echo See docs\GUI.md for the illustrated workflow.
pause
exit /b 1
