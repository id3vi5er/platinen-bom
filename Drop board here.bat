@echo off
rem Drag a .kicad_pcb onto this file: makes the page next to the board and opens it. Needs Python 3.8 or newer.
if "%~1"=="" (echo Please drag a .kicad_pcb file onto this file. & pause & exit /b 1)
pushd "%~dp0"
python -m platinen_bom "%~f1" --open || pause
popd
