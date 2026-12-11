@echo off
rem Takes the demo site (demo\demo_site.py) down until a key is pressed: it answers HTTP 503,
rem UpWatch marks the "Magazin demo" monitor DOWN and sends the alerts; then the site comes back UP.
chcp 65001 >nul
cd /d "%~dp0"

curl -s -o nul http://127.0.0.1:8765/ || (echo Site-ul demo nu ruleaza. Porneste-l cu start.bat. & pause & exit /b 1)

type nul > demo\site_down.flag
echo.
echo  Site-ul demo este acum CAZUT (raspunde HTTP 503).
echo  In 30-60 de secunde monitorul "Magazin demo" devine DOWN si pleaca alertele.
echo.
echo  Apasa o tasta ca site-ul sa functioneze din nou...
pause >nul

del demo\site_down.flag
echo  Site-ul demo functioneaza din nou. In 30-60 de secunde monitorul revine UP si pleaca alerta de revenire.
pause
