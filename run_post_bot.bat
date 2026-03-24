@echo off
REM ============================================================
REM Post University Bot - Quick Launcher
REM Double-click this file to launch without VS Code
REM ============================================================

setlocal
cd /d "%~dp0"

echo.
echo ========================================
echo   Post University Bot - Starting...
echo ========================================
echo.

REM Prefer project virtual environment for consistent dependencies
if exist ".venv\Scripts\python.exe" (
    set "PYTHON_EXE=.venv\Scripts\python.exe"
) else (
    where python >nul 2>&1
    if errorlevel 1 (
        echo [ERROR] Python not found.
        echo.
        echo Install Python or create project venv first.
        echo Recommended: python -m venv .venv
        echo.
        pause
        exit /b 1
    )
    set "PYTHON_EXE=python"
)

if not exist "config_post.txt" (
    echo [ERROR] config_post.txt not found in this folder.
    echo.
    pause
    exit /b 1
)

if not exist "apply_post_playwright.py" (
    echo [ERROR] apply_post_playwright.py not found in this folder.
    echo.
    pause
    exit /b 1
)

echo Using Python: %PYTHON_EXE%
echo.

REM Run GUI launcher first, fall back to CLI launcher if needed
"%PYTHON_EXE%" post_gui_launcher.py

if errorlevel 1 (
    echo.
    echo [WARN] GUI launcher failed, falling back to CLI launcher...
    "%PYTHON_EXE%" post_launcher.py
)

if errorlevel 1 (
    echo.
    echo ========================================
    echo   Launcher exited with an error
    echo ========================================
    echo.
    pause
    exit /b 1
)

endlocal
