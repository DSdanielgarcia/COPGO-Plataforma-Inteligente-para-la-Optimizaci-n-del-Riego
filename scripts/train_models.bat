@echo off
setlocal EnableExtensions

for %%I in ("%~dp0..") do set "PROJECT_ROOT=%%~fI"
set "MODEL_DIR=%PROJECT_ROOT%\modelo"
set "VENV_DIR=%LOCALAPPDATA%\COPGO\venv"
set "PYTHON_CMD="

echo ==========================================
echo Training COPGO models
echo Project root: %PROJECT_ROOT%
echo Venv local:  %VENV_DIR%
echo ==========================================
echo.

call :find_python || goto :error

if not exist "%MODEL_DIR%\train.py" (
    echo ERROR: train.py was not found in %MODEL_DIR%
    goto :error
)

if not exist "%VENV_DIR%\Scripts\python.exe" (
    echo Creating local Python virtual environment...
    %PYTHON_CMD% -m venv "%VENV_DIR%" || goto :error
) else (
    echo Local virtual environment found.
)

call "%VENV_DIR%\Scripts\activate.bat" || goto :error

if exist "%PROJECT_ROOT%\requirements\requirements_modelo.txt" (
    python -m pip install -r "%PROJECT_ROOT%\requirements\requirements_modelo.txt" || goto :error
) else if exist "%MODEL_DIR%\requirements.txt" (
    python -m pip install -r "%MODEL_DIR%\requirements.txt" || goto :error
) else (
    echo WARNING: No training requirements file was found.
)

cd /d "%MODEL_DIR%" || goto :error
python train.py
goto :end

:find_python
for %%V in (3.11 3.12 3.10) do (
    py -%%V -c "import sys" >nul 2>nul
    if not errorlevel 1 (
        set "PYTHON_CMD=py -%%V"
        echo Python encontrado: py -%%V
        exit /b 0
    )
)

where python >nul 2>nul
if errorlevel 1 (
    echo ERROR: Python no fue encontrado en PATH.
    echo Instala Python 3.10, 3.11 o 3.12 en la PC.
    exit /b 1
)
python -c "import sys; raise SystemExit(0 if sys.version_info[:2] in ((3,10),(3,11),(3,12)) else 1)" >nul 2>nul
if errorlevel 1 (
    python --version
    echo ERROR: COPGO requiere Python 3.10, 3.11 o 3.12.
    exit /b 1
)
for /f "delims=" %%V in ('python --version 2^>^&1') do echo Python encontrado: %%V
set "PYTHON_CMD=python"
exit /b 0

:error
echo.
echo Training failed. Review the message above.
echo.
pause
exit /b 1

:end
pause
exit /b 0
