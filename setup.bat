@echo off
cd /d "%~dp0"
python -c "import sys; sys.exit(sys.version_info < (3, 12))" 2>nul
if errorlevel 1 (
    echo Python 3.12 or newer is needed. Install it from https://www.python.org/downloads/
    echo and tick "Add python.exe to PATH", then run setup.bat again.
    pause
    exit /b 1
)
python -m pip install -r requirements.txt
if errorlevel 1 (
    echo Installation failed. Check your internet connection and the message above.
    pause
    exit /b 1
)
if not exist "%ProgramFiles%\VideoLAN\VLC\libvlc.dll" (
    echo.
    echo VLC is not in its usual folder. Install the 64-bit version from https://www.videolan.org/vlc/
    echo If it is installed somewhere else, set VLC_PATH in a .env file. See SETUP.md.
    pause
)
call run.bat
