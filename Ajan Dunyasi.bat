@echo off
rem Kayitli sonuclari tarayicida acar / Opens the recorded results in the browser
cd /d "%~dp0"
start "" http://127.0.0.1:8765/index.html
python -m http.server 8765 --bind 127.0.0.1
