@echo off
rem Writes one CRITICAL log line (simulated), so the Slack handler (config/slack.py) posts it to SLACK_WEBHOOK_URL.
chcp 65001 >nul
cd /d "%~dp0"

findstr /r /c:"^SLACK_WEBHOOK_URL=." .env >nul || (echo SLACK_WEBHOOK_URL lipseste din .env, mesajul nu ar ajunge in Slack. & pause & exit /b 1)

.venv\Scripts\python.exe manage.py shell -v 0 -c "import logging; logging.getLogger('monitoring.scheduler').critical('SIMULARE: motorul de verificari s-a oprit (baza de date nu raspunde). Monitoarele nu mai sunt verificate.')" || (pause & exit /b 1)

echo.
echo  Log CRITICAL trimis. Verifica in Slack canalul legat de SLACK_WEBHOOK_URL.
echo  Linia apare si in logs\upwatch.log.
pause
