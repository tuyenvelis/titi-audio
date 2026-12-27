@echo off
rem Bat ComfyUI (ban portable NVIDIA) cho Ti Ti Audio: http://127.0.0.1:8188
rem Cai cho khac thi dat bien moi truong COMFY_DIR hoac sua dong duoi.
setlocal
if "%COMFY_DIR%"=="" set "COMFY_DIR=%~dp0engines\ComfyUI_windows_portable"

if not exist "%COMFY_DIR%\python_embeded\python.exe" (
  echo Khong thay ComfyUI o "%COMFY_DIR%". Dat COMFY_DIR hoac sua duong dan trong file nay.
  pause
  exit /b 1
)

curl -s -o nul -m 2 http://127.0.0.1:8188/system_stats
if not errorlevel 1 (
  echo ComfyUI dang chay san o http://127.0.0.1:8188
  ping -n 3 127.0.0.1 >nul
  exit /b 0
)

cd /d "%COMFY_DIR%"
rem RTX 2060 6 GB: SDXL chay duoc o che do mac dinh. Neu bao het VRAM, them --lowvram vao cuoi dong duoi.
start "ComfyUI" "%COMFY_DIR%\python_embeded\python.exe" -s ComfyUI\main.py --windows-standalone-build --listen 127.0.0.1 --port 8188
echo Dang khoi dong ComfyUI... mo http://127.0.0.1:8188 sau khoang 20-40 giay.
endlocal
