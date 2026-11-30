@echo off
rem d1-2B beyinli canli dunya / live world with the d1-2B brain
rem Gerekirse / if needed: set LLAMA_SERVER=C:\llama.cpp\llama-server.exe  ve  set AJAN_MODEL=%~dp0models\d1-2B-Q8_0.gguf
cd /d "%~dp0"
start "" python -m http.server 8765 --bind 127.0.0.1
timeout /t 2 >nul
start "" "http://127.0.0.1:8765/index.html#canli"
python canli.py L2
