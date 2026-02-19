@echo off
echo Запускаємо сервер Minecraft OLX...
py -m uvicorn main:app --reload
pause