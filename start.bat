@echo off
rem Starts the whole app: Django API + check engine, the React client panel and the demo site.
rem PostgreSQL must already be running (Windows service).
chcp 65001 >nul
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Lipseste mediul Python .venv. Ruleaza: python -m venv .venv  apoi  .venv\Scripts\pip install -r requirements.txt
    pause
    exit /b 1
)
if not exist ".env" (
    echo Lipseste fisierul .env. Copiaza .env.example in .env si completeaza-l.
    pause
    exit /b 1
)
if not exist "frontend\node_modules" (
    echo Instalez dependintele frontendului...
    pushd frontend
    call npm install || (popd & pause & exit /b 1)
    popd
)

echo Pornesc RabbitMQ (Docker)...
docker start rabbitmq >nul 2>&1 || echo RabbitMQ nu a pornit: emailurile raman in coada pana porneste. Vezi README.

echo Aplic migrarile bazei de date...
.venv\Scripts\python.exe manage.py migrate --noinput || (echo Baza de date nu raspunde. Porneste PostgreSQL. & pause & exit /b 1)

start "UpWatch API + verificari (:8000)" cmd /k .venv\Scripts\python.exe manage.py runserver
start "UpWatch worker email" cmd /k .venv\Scripts\python.exe manage.py email_worker
start "UpWatch panou client (:5173)" /d frontend cmd /k npm run dev
start "Site demo (:8765)" cmd /k .venv\Scripts\python.exe demo\demo_site.py

echo Astept pornirea serverelor...
ping -n 7 127.0.0.1 >nul
start "" http://localhost:5173

echo.
echo ================================================================
echo  UpWatch pornit
echo    Panou client : http://localhost:5173
echo    Back office  : http://localhost:8000/backoffice/
echo    Site demo    : http://127.0.0.1:8765/
echo    RabbitMQ     : http://localhost:15672  (guest / guest)
echo.
echo  Monitorul de adaugat in contul de prezentare:
echo    Nume              : Magazin demo
echo    URL               : http://127.0.0.1:8765/
echo    Tip               : HTTP, metoda GET
echo    Cod asteptat      : 200
echo    Interval          : minimul planului (Business 30 s, Pro 60 s, Free 300 s)
echo    Canale de alerta  : bifeaza email / Discord
echo.
echo  Demo cadere: ruleaza simulate_site_down.bat
echo  Oprire: inchide ferestrele deschise.
echo ================================================================
pause
