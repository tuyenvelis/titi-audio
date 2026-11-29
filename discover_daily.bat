@echo off
rem Chay titi discover moi sang (Windows Task Scheduler). Ket qua: data\discover\<ngay>.md, log: data\discover\logs\
rem Sau do chay titi iq daily (doi thu + tu khoa theo data\iq\watch.json). Ket qua: data\iq\<ngay>.md, log: data\iq\logs\
setlocal
cd /d "%~dp0"
if not exist "data\discover\logs" mkdir "data\discover\logs"
if not exist "data\iq\logs" mkdir "data\iq\logs"
for /f %%i in ('powershell -NoProfile -Command "Get-Date -Format yyyy-MM-dd"') do set TODAY=%%i
set PYTHONIOENCODING=utf-8
rem Them --auto 1 de tu chay titi go cho truyen cao diem nhat (dung o DUYET 1).
".venv\Scripts\python.exe" -m titi discover %* > "data\discover\logs\%TODAY%.log" 2>&1
set RC=%ERRORLEVEL%
".venv\Scripts\python.exe" -m titi iq daily > "data\iq\logs\%TODAY%.log" 2>&1
endlocal & exit /b %RC%
