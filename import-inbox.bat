@echo off
rem Manga-factory: import pictures delivered into inboxssets and inbox\shots.
rem Options: -Case lmx-liver  -Lock  -DryRun
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\import-inbox.ps1" %*
pause
