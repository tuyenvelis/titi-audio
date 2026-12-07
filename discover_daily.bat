@echo off
rem Chay titi discover moi sang (Windows Task Scheduler) - CHI dua vao Bilibili, khong goi YouTube API.
rem Ket qua: data\discover\<ngay>_<gio>.md (+ .json), log: data\discover\logs\<ngay>_<gio>.log
rem Sau do chay titi iq daily (tu khoa + doi thu, chi de bao cao). Ket qua: data\iq\<ngay>.md, log: data\iq\logs\
rem Them tham so: --auto 1 (tu chay titi go cho truyen cao diem nhat, dung o DUYET 1), --keywords "tu_khoa1,tu_khoa2", --window-days 3
setlocal
cd /d "%~dp0"
if not exist "data\discover\logs" mkdir "data\discover\logs"
if not exist "data\iq\logs" mkdir "data\iq\logs"
for /f %%i in ('powershell -NoProfile -Command "Get-Date -Format yyyy-MM-dd_HHmm"') do set STAMP=%%i
set PYTHONIOENCODING=utf-8
rem Claude Code (claude -p) cho buoc gan key / kiem the loai, da ket, chu ky truyen
set "PATH=%USERPROFILE%\.local\bin;%PATH%"
".venv\Scripts\python.exe" -m titi discover %* > "data\discover\logs\%STAMP%.log" 2>&1
set RC=%ERRORLEVEL%
rem Truyen chu tieng Anh tren Reddit (titi discover reddit) -> data\discover\text\<ngay>_<gio>_reddit.md
".venv\Scripts\python.exe" -m titi discover reddit > "data\discover\logs\%STAMP%_reddit.log" 2>&1
".venv\Scripts\python.exe" -m titi iq daily > "data\iq\logs\%STAMP:~0,10%.log" 2>&1
endlocal & exit /b %RC%
