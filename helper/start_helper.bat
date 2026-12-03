@echo off
setlocal
cd /d "%~dp0"
echo === Ulo Helper ===

set "PY="
py -3 --version >nul 2>&1
if not errorlevel 1 set "PY=py -3"
if defined PY goto have_python
python --version >nul 2>&1
if not errorlevel 1 set "PY=python"
if defined PY goto have_python

echo.
echo Python nahi mila. Pehle Python install karo:
echo   https://www.python.org/downloads/
echo Install karte waqt "Add python.exe to PATH" wale box ko tick karna.
echo Phir yeh file dobara double-click karo.
pause
exit /b 1

:have_python
if exist ".venv\Scripts\python.exe" goto have_venv
echo Pehli baar setup: ek chhota virtual environment ban raha hai...
%PY% -m venv .venv
if errorlevel 1 goto fail

:have_venv
echo Zaroori packages check ho rahe hain (pehli baar 1-2 minute lagte hain)...
".venv\Scripts\python.exe" -m pip install --quiet --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto fail
echo.
".venv\Scripts\python.exe" ulo_helper.py
echo.
echo Helper band ho gaya.
pause
exit /b 0

:fail
echo.
echo Setup mein error aaya. Upar ka lal text padho, ya uska screenshot bhejo.
pause
exit /b 1
