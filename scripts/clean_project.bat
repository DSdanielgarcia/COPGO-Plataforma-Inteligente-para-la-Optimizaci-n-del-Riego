@echo off
setlocal EnableExtensions

for %%I in ("%~dp0..") do set "PROJECT_ROOT=%%~fI"

echo ==========================================
echo COPGO project cleanup
echo Project root: %PROJECT_ROOT%
echo ==========================================
echo.
echo This cleanup removes generated or rebuildable files only:
echo.
echo   tools\flutter
echo   tools\git / tools\Git
echo   tools\pub-cache
echo   modelo\venv
echo   copgo\build
echo   copgo\.dart_tool
echo   copgo\android\.gradle
echo   .gradle
echo   .idea
echo   .vscode
echo   __pycache__ folders
echo   *.pyc, *.tmp, *.log
echo.
echo It does NOT remove source code, models, dataset, assets, Firebase credentials,
echo Arduino files, scripts or README.
echo.
set /p CONFIRM=Are you sure? (Y/N): 
if /I not "%CONFIRM%"=="Y" (
    echo Cleanup cancelled.
    pause
    exit /b 0
)

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$root=[IO.Path]::GetFullPath($env:PROJECT_ROOT); " ^
  "function InRoot([string]$p){ $full=[IO.Path]::GetFullPath($p); return $full.StartsWith($root,[StringComparison]::OrdinalIgnoreCase) } " ^
  "function SizeOf([string]$p){ if(-not (Test-Path -LiteralPath $p)){ return 0 }; $item=Get-Item -LiteralPath $p -Force; if($item.PSIsContainer){ return [int64]((Get-ChildItem -LiteralPath $p -Recurse -Force -File -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum) } return [int64]$item.Length } " ^
  "$targets=@('tools\flutter','tools\git','tools\Git','tools\pub-cache','modelo\venv','copgo\build','copgo\.dart_tool','copgo\android\.gradle','.gradle','.idea','.vscode') | ForEach-Object { Join-Path $root $_ }; " ^
  "$removed=0L; " ^
  "foreach($target in $targets){ if((Test-Path -LiteralPath $target) -and (InRoot $target)){ $size=SizeOf $target; Write-Host ('Removing: ' + $target); Remove-Item -LiteralPath $target -Recurse -Force -ErrorAction SilentlyContinue; $removed += $size } } " ^
  "$cacheDirs=Get-ChildItem -Path $root -Recurse -Force -Directory -ErrorAction SilentlyContinue | Where-Object { $_.Name -eq '__pycache__' }; " ^
  "foreach($dir in $cacheDirs){ if(InRoot $dir.FullName){ $size=SizeOf $dir.FullName; Write-Host ('Removing: ' + $dir.FullName); Remove-Item -LiteralPath $dir.FullName -Recurse -Force -ErrorAction SilentlyContinue; $removed += $size } } " ^
  "$tempFiles=Get-ChildItem -Path $root -Recurse -Force -File -Include *.pyc,*.tmp,*.log -ErrorAction SilentlyContinue | Where-Object { $_.FullName -notmatch '\\modelo\\models\\' }; " ^
  "foreach($file in $tempFiles){ if(InRoot $file.FullName){ $removed += [int64]$file.Length; Write-Host ('Removing: ' + $file.FullName); Remove-Item -LiteralPath $file.FullName -Force -ErrorAction SilentlyContinue } } " ^
  "Write-Host ''; Write-Host ('Approx cleaned: {0:N2} MB' -f ($removed/1MB));"

echo.
echo Cleanup completed.
pause
exit /b 0
