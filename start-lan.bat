@echo off
rem Manga-factory: start the workbench for everyone on the same network.
rem Options: -Port 8200  -RequireToken  -Rebuild  -OpenFirewall
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start-lan.ps1" %*
pause
