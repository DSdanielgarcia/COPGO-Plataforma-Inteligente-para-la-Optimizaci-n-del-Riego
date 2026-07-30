@echo off
setlocal EnableExtensions

for %%I in ("%~dp0..") do set "PROJECT_ROOT=%%~fI"
set "MODEL_DIR=%PROJECT_ROOT%\modelo"
set "FLUTTER_DIR=%PROJECT_ROOT%\copgo"
set "VENV_DIR=%LOCALAPPDATA%\COPGO\venv"
set "PYTHON_CMD="

echo ==========================================
echo COPGO setup for Windows
echo Project root: %PROJECT_ROOT%
echo Venv local:  %VENV_DIR%
echo ==========================================
echo.

call :find_python || goto :error
call :check_flutter || goto :error
call :check_git || goto :error

if not exist "%MODEL_DIR%" (
    echo ERROR: modelo folder not found: %MODEL_DIR%
    goto :error
)

if not exist "%FLUTTER_DIR%\pubspec.yaml" (
    echo ERROR: pubspec.yaml was not found in %FLUTTER_DIR%
    goto :error
)

cd /d "%MODEL_DIR%" || goto :error
call :ensure_env_file || goto :error
call :check_firebase_credentials || goto :error

if not exist "%VENV_DIR%\Scripts\python.exe" (
    echo Creating local Python virtual environment...
    %PYTHON_CMD% -m venv "%VENV_DIR%" || goto :error
) else (
    echo Local virtual environment found.
)

call "%VENV_DIR%\Scripts\activate.bat" || goto :error
echo Using venv Python:
python -c "import sys; print(sys.executable)" || goto :error

python -m pip install --upgrade pip || goto :error
python -m pip install -r "%MODEL_DIR%\requirements.txt" || goto :error

cd /d "%FLUTTER_DIR%" || goto :error
echo.
echo Running flutter pub get...
call flutter pub get
if errorlevel 1 goto :error

echo.
echo Setup completed successfully.
echo.
pause
exit /b 0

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
    echo Instala una version compatible y agrega python al PATH.
    exit /b 1
)
for /f "delims=" %%V in ('python --version 2^>^&1') do echo Python encontrado: %%V
set "PYTHON_CMD=python"
exit /b 0

:check_flutter
where flutter >nul 2>nul
if errorlevel 1 (
    echo ERROR: Flutter no fue encontrado en PATH.
    echo Instala Flutter en la PC y agrega flutter\bin al PATH.
    exit /b 1
)
for /f "delims=" %%F in ('where flutter 2^>nul') do (
    echo Flutter encontrado en:
    echo %%F
    exit /b 0
)
exit /b 0

:check_git
where git >nul 2>nul
if errorlevel 1 (
    echo ERROR: Git no fue encontrado en PATH.
    echo Instala Git en la PC y asegurate de que git este disponible en PATH.
    exit /b 1
)
for /f "delims=" %%G in ('where git 2^>nul') do (
    echo Git encontrado en:
    echo %%G
    exit /b 0
)
exit /b 0

:ensure_env_file
if exist ".env" (
    echo modelo\.env found.
    exit /b 0
)

if exist ".env.example" (
    echo modelo\.env not found. Creating it from modelo\.env.example...
    copy /y ".env.example" ".env" >nul || exit /b 1
    echo modelo\.env created.
    exit /b 0
)

echo ERROR: modelo\.env was not found and modelo\.env.example is missing.
exit /b 1

:check_firebase_credentials
set "FIREBASE_CREDENTIALS="
for /f "usebackq tokens=1,* delims==" %%A in (".env") do (
    if /I "%%A"=="FIREBASE_CREDENTIALS" set "FIREBASE_CREDENTIALS=%%B"
)
if not defined FIREBASE_CREDENTIALS set "FIREBASE_CREDENTIALS=api/app3-bf300-firebase-adminsdk-fbsvc-48a2b5b1b8.json"

if exist "%FIREBASE_CREDENTIALS%" (
    echo Firebase credentials found:
    echo %MODEL_DIR%\%FIREBASE_CREDENTIALS%
    exit /b 0
)

echo ERROR: Firebase credentials not found:
echo %MODEL_DIR%\%FIREBASE_CREDENTIALS%
echo Make sure FIREBASE_CREDENTIALS in modelo\.env points to an existing file.
exit /b 1

:error
echo.
echo Setup failed. Review the message above.
echo.
pause
exit /b 1
