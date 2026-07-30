@echo off
setlocal EnableExtensions

for %%I in ("%~dp0..") do set "PROJECT_ROOT=%%~fI"
set "FLUTTER_DIR=%PROJECT_ROOT%\copgo"

echo ==========================================
echo Run COPGO Flutter app against local API
echo Project root: %PROJECT_ROOT%
echo ==========================================
echo.

call :check_flutter || goto :error
call :check_git || goto :error

if not exist "%FLUTTER_DIR%\pubspec.yaml" (
    echo ERROR: pubspec.yaml was not found in %FLUTTER_DIR%
    goto :error
)

echo Available IPv4 addresses:
ipconfig | findstr /i "IPv4"
echo.
echo For Android emulator you can enter: 10.0.2.2
echo For a physical phone, enter the PC IPv4 on the same WiFi.
echo.

set /p PC_IP=Enter API host IP: 
set "PC_IP=%PC_IP: =%"
if "%PC_IP%"=="" (
    echo ERROR: No IP was entered.
    goto :error
)

set "API_BASE_URL=http://%PC_IP%:8000"

cd /d "%FLUTTER_DIR%" || goto :error

echo.
echo Using API_BASE_URL=%API_BASE_URL%
echo.
echo Running flutter pub get...
call flutter pub get
if errorlevel 1 goto :error

echo.
echo Running Flutter app...
call flutter run --dart-define=API_BASE_URL=%API_BASE_URL%
if errorlevel 1 goto :error
goto :end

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

:error
echo.
echo Flutter local run failed. Review the message above.
echo.
pause
exit /b 1

:end
pause
exit /b 0
