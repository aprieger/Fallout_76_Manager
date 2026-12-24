@echo off
setlocal
cd /d "%~dp0"
echo Fallout 76 research extraction
echo.
where py >nul 2>nul
if errorlevel 1 (
  echo Python 3.10 or newer is required. Install it from https://www.python.org/downloads/
  pause
  exit /b 1
)
echo Paste or drag the full path to SeventySix.esm, then press Enter.
set /p "esm_path=ESM path: "
echo.
echo Paste or drag the path to SeventySix - Startup.ba2 OR the folder extracted by B.A.E.
set /p "curve_path=Curve source: "
echo.
echo Enter your Fallout 76 version if known, or press Enter to leave it blank.
set /p "game_version=Game version: "
set "esm_path=%esm_path:"=%"
set "curve_path=%curve_path:"=%"
echo.
echo The bundle will be saved beside this script with a unique name.
set "bundle_name=Fallout76-research-%RANDOM%-%RANDOM%.zip"
py -3 extract.py --esm "%esm_path%" --curves "%curve_path%" --out "%~dp0%bundle_name%" --game-version "%game_version%"
if errorlevel 1 (
 echo.
 echo Extraction did not finish. Read the error above.
) else (
 echo.
 echo Before sharing, inspect the generated bundle. It contains game data.
)
pause
endlocal
