@echo off
rem Chay titi discover moi sang (Windows Task Scheduler). Ket qua: data\discover\<ngay>.md, log: data\discover\logs\
setlocal
cd /d "%~dp0"
if not exist "data\discover\logs" mkdir "data\discover\logs"
for /f %%i in ('powershell -NoProfile -Command "Get-Date -Format yyyy-MM-dd"') do set TODAY=%%i
set PYTHONIOENCODING=utf-8
rem Them --auto 1 de tu chay titi go cho truyen cao diem nhat (dung o DUYET 1).
".venv\Scripts\python.exe" -m titi discover %* > "data\discover\logs\%TODAY%.log" 2>&1
set RC=%ERRORLEVEL%
endlocal & exit /b %RC%
