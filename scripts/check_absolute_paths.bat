@echo off
setlocal EnableExtensions

for %%I in ("%~dp0..") do set "ROOT=%%~fI"
set "COPGO_ROOT=%ROOT%"
set "NO_PAUSE=0"
if /I "%~1"=="--no-pause" set "NO_PAUSE=1"

echo ==========================================
echo Checking hardcoded paths and URLs
echo Project root: %ROOT%
echo ==========================================
echo.
echo Searching only project source/config/documentation files...
echo Ignoring tools, venv, build, Gradle, Dart cache, git, node modules and generated files.
echo.

powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$root=$env:COPGO_ROOT; " ^
  "$allowedExt=@('.py','.dart','.yaml','.yml','.json','.env','.example','.txt','.md','.bat','.ps1','.properties','.gradle','.kts'); " ^
  "$allowedNames=@('Dockerfile','dockerfile','.env','.env.example','.dockerignore','dockignore.dockerignore'); " ^
  "$patterns=@('C:\\Users','Documents\\app2','Documents\\modelo','C:\\flutter','C:\\src\\flutter','C:\\Program Files\\Git','C:\\Program Files\\Android','C:\\Android','/mnt/','/home/'); " ^
  "$critical=$false; " ^
  "$files=Get-ChildItem -Path $root -Recurse -File -Force -ErrorAction SilentlyContinue | Where-Object { " ^
  "  $rel=$_.FullName.Substring($root.Length).TrimStart('\','/'); " ^
  "  $relNorm=$rel -replace '/','\'; " ^
  "  $ignored = $relNorm -match '(^|\\)(venv|__pycache__|\.git|build|\.dart_tool|\.gradle|node_modules|\.idea|\.vscode)(\\|$)' -or " ^
  "             $relNorm -match '^tools\\' -or " ^
  "             $relNorm -match '^copgo\\android\\.gradle\\' -or " ^
  "             $relNorm -match '^copgo\\ios\\Flutter\\' -or " ^
  "             $relNorm -match '^copgo\\macos\\Flutter\\' -or " ^
  "             $relNorm -match '^copgo\\windows\\flutter\\ephemeral\\' -or " ^
  "             $relNorm -match '^Arduino\\libraries\\'; " ^
  "  if ($ignored) { return $false } " ^
  "  $name=$_.Name; $ext=$_.Extension; " ^
  "  ($allowedExt -contains $ext) -or ($allowedNames -contains $name) " ^
  "}; " ^
  "$matches=$files | Select-String -Pattern $patterns -ErrorAction SilentlyContinue; " ^
  "if ($matches) { " ^
  "  Write-Host 'Matches found:'; " ^
  "  foreach ($m in $matches) { " ^
  "    $rel=$m.Path.Substring($root.Length).TrimStart('\','/'); " ^
  "    $note=''; " ^
  "    if ($rel -match '(^|\\)(README(\.md|\.txt)?|.*\.md|.*\.txt|\.env\.example|check_absolute_paths\.bat)$') { $note='  [example/documentation/self-check]' } else { $critical=$true } " ^
  "    Write-Host ($rel + ':' + $m.LineNumber + ': ' + $m.Line.Trim() + $note); " ^
  "  } " ^
  "  if (-not $critical) { Write-Host ''; Write-Host 'OK: Matches are examples/documentation/self-check only.' } " ^
  "  else { Write-Host ''; Write-Host 'WARNING: Review critical matches above.' } " ^
  "} else { " ^
  "  Write-Host 'OK: No critical absolute paths found in project source/config files.'; " ^
  "} " ^
  "Write-Host ''; Write-Host 'Check completed.'"

echo.
if "%NO_PAUSE%"=="0" pause
exit /b 0
