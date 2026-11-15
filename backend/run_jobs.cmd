@echo off
rem Runs the jobs script once (app/jobs.py). For now it is run by hand; Windows Task Scheduler could run it every 15 minutes.
rem The script adds what each run did to jobs.log itself, next to this file: numbers only, nothing about a student.
rem It starts a new file at 1 MB and keeps the last 5 (15 Nov). Only a crash before it starts lands in jobs-crash.log.
cd /d "%~dp0"
".venv\Scripts\python.exe" -m app.jobs 2>> jobs-crash.log
