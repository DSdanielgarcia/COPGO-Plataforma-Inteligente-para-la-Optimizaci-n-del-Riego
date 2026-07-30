@echo off
setlocal EnableExtensions EnableDelayedExpansion

for %%I in ("%~dp0..") do set "PROJECT_ROOT=%%~fI"
set "MODEL_DIR=%PROJECT_ROOT%\modelo"
set "FLUTTER_DIR=%PROJECT_ROOT%\copgo"
set "VENV_DIR=%LOCALAPPDATA%\COPGO\venv"
set /a ERRORS=0
set /a WARNINGS=0

echo ==========================================
echo COPGO USB portability check
echo Project root: %PROJECT_ROOT%
echo Venv local:  %VENV_DIR%
echo ==========================================
echo.

echo [OK] Project root detected

set "PYTHON_COMPATIBLE=0"
for %%V in (3.11 3.12 3.10) do (
    py -%%V -c "import sys" >nul 2>nul
    if not errorlevel 1 (
        echo [OK] Python found: py -%%V
        set "PYTHON_COMPATIBLE=1"
        goto :after_python
    )
)

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python not found
    set /a ERRORS+=1
    goto :after_python
)
for /f "delims=" %%V in ('python --version 2^>^&1') do echo [OK] Python found: %%V
python -c "import sys; raise SystemExit(0 if sys.version_info[:2] in ((3,10),(3,11),(3,12)) else 1)" >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python version must be 3.10, 3.11 or 3.12
    set /a ERRORS+=1
) else (
    set "PYTHON_COMPATIBLE=1"
)
:after_python

where flutter >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Flutter not found in PATH
    set /a ERRORS+=1
) else (
    for /f "delims=" %%F in ('where flutter 2^>nul') do (
        echo [OK] Flutter found: %%F
        goto :after_flutter
    )
)
:after_flutter

where git >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Git not found in PATH
    set /a ERRORS+=1
) else (
    for /f "delims=" %%G in ('where git 2^>nul') do (
        echo [OK] Git found: %%G
        goto :after_git
    )
)
:after_git

if exist "%MODEL_DIR%\requirements.txt" (
    echo [OK] modelo\requirements.txt found
) else (
    echo [ERROR] modelo\requirements.txt not found
    set /a ERRORS+=1
)

if exist "%VENV_DIR%\Scripts\python.exe" (
    echo [OK] local venv exists
) else (
    echo [OK] local venv can be created at %VENV_DIR%
)

if exist "%MODEL_DIR%\venv" (
    echo [WARNING] modelo\venv exists in the USB and can be removed
    set /a WARNINGS+=1
) else (
    echo [OK] modelo\venv is not present in the USB
)

if exist "%MODEL_DIR%\.env" (
    echo [OK] modelo\.env found
) else (
    if exist "%MODEL_DIR%\.env.example" (
        echo [WARNING] modelo\.env not found; setup/run_api will create it from .env.example
        set /a WARNINGS+=1
    ) else (
        echo [ERROR] modelo\.env and modelo\.env.example not found
        set /a ERRORS+=1
    )
)

set "FIREBASE_CREDENTIALS="
if exist "%MODEL_DIR%\.env" (
    for /f "usebackq tokens=1,* delims==" %%A in ("%MODEL_DIR%\.env") do (
        if /I "%%A"=="FIREBASE_CREDENTIALS" set "FIREBASE_CREDENTIALS=%%B"
    )
)
if not defined FIREBASE_CREDENTIALS set "FIREBASE_CREDENTIALS=api/app3-bf300-firebase-adminsdk-fbsvc-48a2b5b1b8.json"

if exist "%MODEL_DIR%\%FIREBASE_CREDENTIALS%" (
    echo [OK] Firebase credentials found: %FIREBASE_CREDENTIALS%
) else (
    echo [ERROR] Firebase credentials not found: %FIREBASE_CREDENTIALS%
    set /a ERRORS+=1
)

if exist "%MODEL_DIR%\data\raw\dataset.csv" (
    echo [OK] dataset.csv found
) else (
    echo [ERROR] modelo\data\raw\dataset.csv not found
    set /a ERRORS+=1
)

if exist "%MODEL_DIR%\models" (
    echo [OK] models folder found
) else (
    echo [ERROR] modelo\models folder not found
    set /a ERRORS+=1
)

for %%M in (
    random_forest_h3_20260517_171821.pkl
    random_forest_h7_20260517_171821.pkl
    random_forest_h14_20260517_171821.pkl
    random_forest_h30_20260517_171821.pkl
    cleaner_20260517_171821.pkl
) do (
    if exist "%MODEL_DIR%\models\%%M" (
        echo [OK] model found: %%M
    ) else (
        echo [ERROR] model missing: %%M
        set /a ERRORS+=1
    )
)

if exist "%FLUTTER_DIR%\pubspec.yaml" (
    echo [OK] copgo\pubspec.yaml found
) else (
    echo [ERROR] copgo\pubspec.yaml not found
    set /a ERRORS+=1
)

if exist "%PROJECT_ROOT%\tools\flutter" (
    echo [WARNING] tools\flutter exists and can be removed
    set /a WARNINGS+=1
)
if exist "%PROJECT_ROOT%\tools\git" (
    echo [WARNING] tools\git exists and can be removed
    set /a WARNINGS+=1
)
if exist "%PROJECT_ROOT%\tools\Git" (
    echo [WARNING] tools\Git exists and can be removed
    set /a WARNINGS+=1
)
if exist "%PROJECT_ROOT%\tools\pub-cache" (
    echo [WARNING] tools\pub-cache exists and can be removed
    set /a WARNINGS+=1
)
if exist "%FLUTTER_DIR%\build" (
    echo [WARNING] copgo\build exists and can be removed
    set /a WARNINGS+=1
)
if exist "%FLUTTER_DIR%\.dart_tool" (
    echo [WARNING] copgo\.dart_tool exists and can be removed
    set /a WARNINGS+=1
)
if exist "%FLUTTER_DIR%\android\.gradle" (
    echo [WARNING] copgo\android\.gradle exists and can be removed
    set /a WARNINGS+=1
)

echo.
echo Running absolute path check...
call "%PROJECT_ROOT%\scripts\check_absolute_paths.bat" --no-pause
echo [OK] absolute path check executed

echo.
echo ==========================================
echo PORTABILITY CHECK RESULT:
if !ERRORS! GTR 0 (
    echo [ERROR] !ERRORS! errors, !WARNINGS! warnings
) else (
    if !WARNINGS! GTR 0 (
        echo [WARNING] 0 errors, !WARNINGS! warnings
    ) else (
        echo [OK] All portability checks passed
    )
)
echo ==========================================
echo.
pause
if !ERRORS! GTR 0 exit /b 1
exit /b 0
