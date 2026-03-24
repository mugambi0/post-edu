@echo off
REM Liberty Bot Web Launcher for Windows
REM This script sets up and launches the Liberty Bot web interface

setlocal enabledelayedexpansion

cls

echo.
echo ╔══════════════════════════════════════════════════════════════════════════╗
echo ║                                                                          ║
echo ║                    🚀 LIBERTY BOT WEB LAUNCHER 🚀                       ║
echo ║                                                                          ║
echo ║                   Modern Browser Interface for Bot Control              ║
echo ║                                                                          ║
echo ╚══════════════════════════════════════════════════════════════════════════╝
echo.

REM Check Python
echo ▶ Checking Python Version...

python --version >nul 2>&1
if errorlevel 1 (
    py --version >nul 2>&1
    if errorlevel 1 (
        color 0C
        echo ❌ Python not found. Please install Python 3.8+
        echo Visit: https://www.python.org/downloads/
        pause
        exit /b 1
    )
    set PYTHON=py
) else (
    set PYTHON=python
)

for /f "tokens=2" %%i in ('%PYTHON% --version 2^>^&1') do set PYTHON_VERSION=%%i

color 0A
echo ✅ Python %PYTHON_VERSION%
color 07
echo.

REM Check config.txt
echo ▶ Checking Configuration...
if not exist config.txt (
    color 0C
    echo ❌ config.txt not found
    pause
    exit /b 1
)
color 0A
echo ✅ config.txt found
color 07
echo.

REM Check templates
echo ▶ Checking Templates...
if not exist templates\index.html (
    color 0C
    echo ❌ templates\index.html not found
    pause
    exit /b 1
)
color 0A
echo ✅ Templates present
color 07
echo.

REM Check dependencies
echo ▶ Checking Dependencies...
%PYTHON% -c "import flask" >nul 2>&1
if errorlevel 1 (
    color 0E
    echo ⚠️  Flask not found, installing requirements...
    color 07
    
    if exist requirements.txt (
        echo    Installing packages (showing pip output)...
        %PYTHON% -m pip install --upgrade pip
        %PYTHON% -m pip install -r requirements.txt
        color 0A
        echo ✅ Dependencies installed
        color 07
    ) else (
        color 0C
        echo ❌ requirements.txt not found
        pause
        exit /b 1
    )
) else (
    color 0A
    echo ✅ All dependencies present
    color 07
)
echo.

REM Start the launcher
echo ▶ Starting Liberty Bot Web Launcher
color 0E
echo ⏳ Starting server...
color 07
echo.
echo Press Ctrl+C to stop the server
echo.

%PYTHON% launch_web.py

pause
