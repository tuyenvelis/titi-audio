@echo off
rem KHO DANG - mo giao dien kho dang (hang cho, gio dang video dai, lich Short). Nhay dup de mo.
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
set "PATH=%USERPROFILE%\.local\bin;%PATH%"
".venv\Scripts\python.exe" -m titi kho
