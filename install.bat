@echo off
REM Ulo — One-Shot Installer for Windows

echo === Ulo Installer (Windows) ===
echo.

echo Step 1/6 - Checking Docker...
docker --version >nul 2>&1
if errorlevel 1 (
    echo Docker is not installed or not in PATH.
    echo Please install Docker Desktop: https://www.docker.com/products/docker-desktop/
    pause
    exit /b 1
)
docker info >nul 2>&1
if errorlevel 1 (
    echo Docker is installed but not running. Please open Docker Desktop and try again.
    pause
    exit /b 1
)
echo Docker is ready.
echo.

echo Step 2/6 - Setting up environment file...
if not exist .env (
    copy .env.example .env >nul
    echo Created .env from template.
    echo IMPORTANT: Open .env in Notepad now and set your own N8N_PASSWORD,
    echo ULO_API_KEY, and ASSISTANT_NAME before continuing.
    notepad .env
    echo Press any key once you've saved your changes in Notepad...
    pause >nul
) else (
    echo .env already exists, keeping it as-is.
)
echo.

echo Step 3/6 - Checking WhatsApp login...
if not exist fastapi_service\session_data mkdir fastapi_service\session_data
if exist fastapi_service\session_data\whatsapp_session.json goto wa_already_linked

echo WhatsApp is not linked yet.
set /p do_whatsapp="Link WhatsApp now? Needs Python installed. (y/n): "
if /i "%do_whatsapp%"=="y" goto wa_link
echo Skipping. Run "python setup_whatsapp_login.py" anytime later.
goto wa_done

:wa_link
python -c "import playwright" >nul 2>&1
if errorlevel 1 (
    pip install playwright
    playwright install chromium
)
python setup_whatsapp_login.py
goto wa_done

:wa_already_linked
echo WhatsApp already linked.

:wa_done
echo.

echo Step 4/6 - Building and starting all services...
docker compose up -d --build
if errorlevel 1 (
    echo.
    echo ERROR: Building or starting the containers failed. See the red error text above.
    echo Fix that first, then run install.bat again. Nothing else has been changed.
    pause
    exit /b 1
)
echo All containers started.
echo.

echo Step 5/6 - Waiting for services to be ready...
timeout /t 10 /nobreak >nul
set /a tries=0

:waitloop
curl -s http://127.0.0.1:8000/health >nul 2>&1
if not errorlevel 1 goto fastapi_ready
set /a tries+=1
if %tries% GEQ 24 goto fastapi_failed
echo    ...still starting, waiting 5 more seconds
timeout /t 5 /nobreak >nul
goto waitloop

:fastapi_failed
echo.
echo ERROR: FastAPI did not start after about 2 minutes.
echo Run:  docker compose logs fastapi_service --tail 50
echo and check what it says.
pause
exit /b 1

:fastapi_ready
echo FastAPI is responding.

echo Downloading the local AI model (llama3.2:3b, ~2GB)...
docker exec ulo_ollama ollama pull llama3.2:3b
echo Language model downloaded.

echo Downloading the local vision model (moondream, ~1.7GB)...
docker exec ulo_ollama ollama pull moondream
echo Vision model downloaded.
echo.

echo Step 6/6 - Running final checks...
curl -s http://127.0.0.1:8000/health
echo.
echo.
echo === Setup Complete! ===
echo.
echo n8n dashboard:  http://127.0.0.1:5678
echo FastAPI health: http://127.0.0.1:8000/health
echo.
echo Now open  http://127.0.0.1:8000/  in Chrome to start using it. (Do not double-click ulo_interface.html - it only works when opened from that address.)
echo.
pause
