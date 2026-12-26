@echo off
rem .kicad_pcb auf diese Datei ziehen: erzeugt bom\bestueckung.html neben der Platine und oeffnet sie
if "%~1"=="" (echo Bitte eine .kicad_pcb auf diese Datei ziehen. & pause & exit /b 1)
python "%~dp0erzeugen.py" "%~1" || (pause & exit /b 1)
start "" "%~dp1bom\bestueckung.html"
