@echo off
setlocal EnableExtensions

for %%I in ("%~dp0..") do set "PROJECT_ROOT=%%~fI"

echo ==========================================
echo Checking COPGO Flutter/Git requirements
echo Project root: %PROJECT_ROOT%
echo ==========================================
echo.

call :check_flutter || goto :error
call :check_git || goto :error

echo.
echo Flutter version:
call flutter --version
if errorlevel 1 goto :error

echo.
echo Git version:
git --version
if errorlevel 1 goto :error

echo.
echo Flutter/Git check completed.
pause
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

:error
echo.
echo Flutter/Git check failed. Review the message above.
pause
exit /b 1
