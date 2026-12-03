#!/bin/bash
# Ulo — One-Shot Installer (Mac/Linux)
set -e

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${YELLOW}=== Ulo Installer ===${NC}"
echo ""

echo "Step 1/6 — Checking Docker..."
if ! command -v docker &> /dev/null; then
    echo -e "${RED}Docker is not installed.${NC}"
    echo "Please install Docker Desktop first: https://www.docker.com/products/docker-desktop/"
    exit 1
fi
if ! docker info &> /dev/null; then
    echo -e "${RED}Docker is installed but not running.${NC}"
    echo "Please open Docker Desktop, wait for it to fully start, then run this script again."
    exit 1
fi
echo -e "${GREEN}✓ Docker is ready${NC}"
echo ""

echo "Step 2/6 — Setting up environment file..."
if [ ! -f .env ]; then
    cp .env.example .env
    RANDOM_PASSWORD=$(openssl rand -hex 12)
    RANDOM_KEY=$(openssl rand -hex 16)
    if [[ "$OSTYPE" == "darwin"* ]]; then
        sed -i '' "s/change_this_to_a_strong_password/${RANDOM_PASSWORD}/" .env
        sed -i '' "s/change_this_to_a_random_secret_key/${RANDOM_KEY}/" .env
    else
        sed -i "s/change_this_to_a_strong_password/${RANDOM_PASSWORD}/" .env
        sed -i "s/change_this_to_a_random_secret_key/${RANDOM_KEY}/" .env
    fi

    read -p "Apne assistant ka naam do (Enter dabao 'Ulo' rakhne ke liye): " CUSTOM_NAME
    CUSTOM_NAME=${CUSTOM_NAME:-Ulo}
    if [[ "$OSTYPE" == "darwin"* ]]; then
        sed -i '' "s/ASSISTANT_NAME=Ulo/ASSISTANT_NAME=${CUSTOM_NAME}/" .env
    else
        sed -i "s/ASSISTANT_NAME=Ulo/ASSISTANT_NAME=${CUSTOM_NAME}/" .env
    fi

    echo -e "${GREEN}✓ Created .env — assistant name: ${CUSTOM_NAME}${NC}"
    echo "  (n8n login: admin / ${RANDOM_PASSWORD} — saved in .env if you forget)"
else
    echo -e "${GREEN}✓ .env already exists, keeping it as-is${NC}"
fi
echo ""

echo "Step 3/6 — Checking WhatsApp login..."
mkdir -p fastapi_service/session_data
if [ ! -f fastapi_service/session_data/whatsapp_session.json ]; then
    echo -e "${YELLOW}WhatsApp is not linked yet.${NC}"
    read -p "Link WhatsApp now? A QR code will open in your browser. (y/n): " do_whatsapp
    if [[ "$do_whatsapp" == "y" || "$do_whatsapp" == "Y" ]]; then
        if ! python3 -c "import playwright" &> /dev/null; then
            echo "Installing Playwright on your machine (one-time)..."
            pip3 install playwright --quiet
            playwright install chromium
        fi
        python3 setup_whatsapp_login.py
    else
        echo "Skipping — you can run 'python3 setup_whatsapp_login.py' anytime later."
    fi
else
    echo -e "${GREEN}✓ WhatsApp already linked${NC}"
fi
echo ""

echo "Step 4/6 — Building and starting all services (this can take a few minutes)..."
docker compose up -d --build
echo -e "${GREEN}✓ All containers started${NC}"
echo ""

echo "Step 5/6 — Waiting for services to be ready..."
sleep 10
TRIES=0
until curl -s http://127.0.0.1:8000/health > /dev/null; do
    TRIES=$((TRIES+1))
    if [ "$TRIES" -ge 24 ]; then
        echo -e "${RED}FastAPI did not start after about 2 minutes.${NC}"
        echo "Run:  docker compose logs fastapi_service --tail 50"
        exit 1
    fi
    echo "  ...still starting, waiting 5 more seconds"
    sleep 5
done
echo -e "${GREEN}✓ FastAPI is responding${NC}"

echo "Downloading the local AI model (llama3.2:3b, ~2GB, one-time)..."
docker exec ulo_ollama ollama pull llama3.2:3b
echo -e "${GREEN}✓ Language model downloaded${NC}"

echo "Downloading the local vision model (moondream, ~1.7GB, one-time — powers the general vision-agent)..."
docker exec ulo_ollama ollama pull moondream
echo -e "${GREEN}✓ Vision model downloaded${NC}"
echo ""

echo "Step 6/6 — Running final checks..."
HEALTH=$(curl -s http://127.0.0.1:8000/health)
echo "  FastAPI: $HEALTH"
echo ""
echo -e "${GREEN}=== Setup Complete! ===${NC}"
echo ""
echo "n8n dashboard:  http://127.0.0.1:5678"
echo "FastAPI health: http://127.0.0.1:8000/health"
echo ""
echo "Now open  http://127.0.0.1:8000/  in Chrome to start using it. (Do not double-click ulo_interface.html - it only works when opened from that address.)"
echo ""
echo "To stop later:  docker compose down"
echo "To start again: docker compose up -d"
