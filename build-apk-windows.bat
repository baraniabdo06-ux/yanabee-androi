@echo off
setlocal
for /f "delims=" %%P in ('wsl wslpath -a "%~dp0" 2^>nul') do set "WSL_PROJECT=%%P"
if not defined WSL_PROJECT (
  echo WSL/Ubuntu is not installed or not available.
  echo Open PowerShell as Administrator and run: wsl --install -d Ubuntu
  pause
  exit /b 1
)
wsl bash -lc "mkdir -p ~/yanabee-build && cp -a '%WSL_PROJECT%'/./. ~/yanabee-build/ && cd ~/yanabee-build && bash setup-android-wsl.sh && bash build-android-wsl.sh"
if errorlevel 1 (
  echo APK build failed. Review the error above.
  pause
  exit /b 1
)
echo Build finished. APK is in the project's bin folder inside Ubuntu.
pause
