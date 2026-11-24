@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
cd /d "C:\Users\User\Documents\football_model"
if not exist logs\archive mkdir logs\archive
if exist logs\daily.log (
    for %%A in (logs\daily.log) do (
        if %%~zA GTR 1048576 (
            move /y logs\daily.log "logs\archive\daily_%date:~-4%-%date:~3,2%.log" >nul
        )
    )
)
"C:\Users\User\AppData\Local\Python\pythoncore-3.14-64\python.exe" data_odds_auto.py fetch >> logs\daily.log 2>&1
"C:\Users\User\AppData\Local\Python\pythoncore-3.14-64\python.exe" football.py update --retrain >> logs\daily.log 2>&1
