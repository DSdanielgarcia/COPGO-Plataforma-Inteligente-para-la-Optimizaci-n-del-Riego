@echo off
setlocal

echo ==========================================
echo Local IPv4 addresses
echo ==========================================
ipconfig | findstr /i "IPv4"
echo.
echo Use one of these IPs for the mobile app and ESP32 when the API runs locally.
echo The API must be running with scripts\run_api.bat or equivalent.
echo.
pause
exit /b 0
