#!/usr/bin/env bash
# ============================================================
#  AutoAgent – One-Tap Deploy Script
#  Works on: VPS (Ubuntu/Debian), Termux (Android), macOS
# ============================================================
set -euo pipefail

GREEN='\033[0;32m'; YELLOW='\033[1;33m'; RED='\033[0;31m'; NC='\033[0m'
info()  { echo -e "${GREEN}[INFO]${NC}  $*"; }
warn()  { echo -e "${YELLOW}[WARN]${NC}  $*"; }
error() { echo -e "${RED}[ERROR]${NC} $*" >&2; exit 1; }

# ── Prerequisites check ───────────────────────────────────────────────────────
require() {
  command -v "$1" &>/dev/null || error "'$1' is not installed. Please install it first."
}

info "Checking prerequisites..."
require python3
require pip3

# Optional Docker
DOCKER_AVAILABLE=false
command -v docker &>/dev/null && DOCKER_AVAILABLE=true

# ── Setup .env ────────────────────────────────────────────────────────────────
if [ ! -f ".env" ]; then
  if [ -f ".env.example" ]; then
    cp .env.example .env
    warn ".env created from .env.example"
    warn "Please edit .env with your credentials before first run."
    warn "  nano .env   (or use any text editor)"
  else
    error ".env.example not found. Are you in the repo root directory?"
  fi
else
  info ".env already exists – skipping copy."
fi

# ── Install Python dependencies ───────────────────────────────────────────────
info "Installing Python dependencies..."
pip3 install --quiet --no-cache-dir -r requirements.txt
info "Dependencies installed."

# ── Choose deployment mode ────────────────────────────────────────────────────
if [ "$DOCKER_AVAILABLE" = true ]; then
  info "Docker detected. Starting with Docker Compose..."
  docker compose up -d --build
  info "Container started. Dashboard → http://localhost:8000"
else
  info "Docker not found – starting with uvicorn directly..."
  # Create data dirs
  mkdir -p data/generated_sites
  nohup uvicorn app.main:app --host 0.0.0.0 --port 8000 \
    > data/autoagent.log 2>&1 &
  echo $! > data/autoagent.pid
  info "AutoAgent started (PID $(cat data/autoagent.pid))"
  info "Dashboard → http://localhost:8000"
  info "Logs     → tail -f data/autoagent.log"
  info "Stop     → kill \$(cat data/autoagent.pid)"
fi

echo ""
echo -e "${GREEN}✅  AutoAgent is running!${NC}"
echo "   Open your phone/browser and go to: http://YOUR_SERVER_IP:8000"
echo "   API docs: http://YOUR_SERVER_IP:8000/docs"
