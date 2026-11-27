@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
set "ROOT=%~dp0"
set "LOG=%ROOT%cli\install_log.txt"
set "SDCLI=%ROOT%cli\.build-tools\node_modules\.bin\streamdeck.cmd"
set "PLUGIN=%ROOT%com.insta360.webcam.privacy.mode.sdPlugin"
set "UUID=com.insta360.webcam.privacy.mode"
set "OLDUUID=com.ipm.insta360"
set "PACKAGE=%ROOT%dist\%UUID%.streamDeckPlugin"
set "INSTALL_HELPER=%ROOT%cli\install_package.ps1"
set "SDPLUGINS=%APPDATA%\Elgato\StreamDeck\Plugins"
>"%LOG%" echo Stream Deck Insta360 1.1.3 - packaged installation
>>"%LOG%" echo %DATE% %TIME%
echo [1/5] Checking dependencies and Stream Deck version...
call :dependencies >>"%LOG%" 2>&1
if errorlevel 1 goto :fail
powershell.exe -NoProfile -Command "$p=Get-Process StreamDeck -ErrorAction SilentlyContinue | Select-Object -First 1; if($p -and $p.Path){$f=$p.Path}else{$f=Join-Path $env:ProgramFiles 'Elgato\StreamDeck\StreamDeck.exe'}; if(Test-Path -LiteralPath $f){$v=(Get-Item -LiteralPath $f).VersionInfo; Write-Output ('Stream Deck version: '+$v.FileVersion); if($v.FileMajorPart -lt 7 -or ($v.FileMajorPart -eq 7 -and $v.FileMinorPart -lt 1)){exit 2}}else{Write-Output 'Stream Deck executable not found. Start Stream Deck and retry.'; exit 3}" >>"%LOG%" 2>&1
if errorlevel 1 goto :fail
echo [2/5] Installing official Property Inspector library and validating manifest...
call :install_ui_library >>"%LOG%" 2>&1
if errorlevel 1 goto :fail
call "%SDCLI%" validate "%PLUGIN%" >>"%LOG%" 2>&1
if errorlevel 1 goto :fail
echo [3/5] Building camera CLI...
call "%ROOT%cli\build_exe.bat" --no-pause >>"%LOG%" 2>&1
if errorlevel 1 goto :fail
if not exist "%ROOT%dist\Insta360CLI.exe" goto :fail
echo [4/5] Creating official Stream Deck installer...
call "%SDCLI%" pack "%PLUGIN%" --output "%ROOT%dist" --force >>"%LOG%" 2>&1
if errorlevel 1 goto :fail
if not exist "%PACKAGE%" goto :fail
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%INSTALL_HELPER%" -Mode CheckPackage >>"%LOG%" 2>&1
if errorlevel 1 goto :fail
echo [5/5] Removing previous developer link and installing package...
call :unlink_developer "%UUID%"
if errorlevel 1 goto :fail
echo Confirm installation in Stream Deck when prompted.
echo Waiting for installed files to be verified...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%INSTALL_HELPER%" -Mode Install >>"%LOG%" 2>&1
if errorlevel 1 goto :fail
call :unlink_developer "%OLDUUID%"
if errorlevel 1 (
    echo WARNING: Legacy developer link was left untouched. See install_log.txt.
    >>"%LOG%" echo WARNING: Legacy developer link was left untouched.
)
echo.
echo Installation verified: normal plugin folder, not a junction.
echo The project can now be moved or deleted, except for any CLI EXE you use.
echo Select or keep the CLI executable in its permanent location.
echo Built CLI: "%ROOT%dist\Insta360CLI.exe"
echo Package: "%PACKAGE%"
echo Log: "%LOG%"
pause
exit /b 0
:fail
echo.
echo Installation failed. Output:
type "%LOG%"
echo Send cli\install_log.txt for troubleshooting.
pause
exit /b 1

:unlink_developer
set "CHECK_UUID=%~1"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%INSTALL_HELPER%" -Mode Inspect >>"%LOG%" 2>&1
set "CHECK=%ERRORLEVEL%"
if "%CHECK%"=="1" exit /b 0
if "%CHECK%"=="2" exit /b 0
if not "%CHECK%"=="0" exit /b 1
call "%SDCLI%" stop "%CHECK_UUID%" >>"%LOG%" 2>&1
call "%SDCLI%" unlink "%CHECK_UUID%" >>"%LOG%" 2>&1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%INSTALL_HELPER%" -Mode Inspect >>"%LOG%" 2>&1
set "CHECK=%ERRORLEVEL%"
if "%CHECK%"=="1" exit /b 0
>>"%LOG%" echo Developer link removal was not confirmed. No recursive deletion attempted.
exit /b 1

:dependencies
node -e "process.exit(Number(process.versions.node.split('.')[0]) >= 24 ? 0 : 1)" >nul 2>&1
if errorlevel 1 (
    echo Node.js 24 or newer is required.
    exit /b 1
)
where npm.cmd >nul 2>&1
if errorlevel 1 exit /b 1
if not exist "%SDCLI%" (
    call npm.cmd install --prefix "%ROOT%cli\.build-tools" --no-audit --no-fund @elgato/cli@latest
    if errorlevel 1 exit /b 1
)
call "%SDCLI%" -v
exit /b %ERRORLEVEL%

:install_ui_library
set "SDPI_FILE=%PLUGIN%\ui\sdpi-components.js"
if exist "%SDPI_FILE%" (
    node --check "%SDPI_FILE%" >nul 2>&1
    if not errorlevel 1 exit /b 0
)
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; $out=$env:SDPI_FILE; $tmp=$out+'.download'; try { Invoke-WebRequest -UseBasicParsing -Uri 'https://sdpi-components.dev/releases/v4/sdpi-components.js' -OutFile $tmp -TimeoutSec 60; if((Get-Item -LiteralPath $tmp).Length -lt 10000){throw 'Unexpected SDPI library size'}; Move-Item -LiteralPath $tmp -Destination $out -Force } finally { if(Test-Path -LiteralPath $tmp){Remove-Item -LiteralPath $tmp -Force} }" 
if errorlevel 1 exit /b 1
node --check "%SDPI_FILE%"
exit /b %ERRORLEVEL%
