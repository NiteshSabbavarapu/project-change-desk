#!/usr/bin/env bash
# Run ONCE on a fresh Ubuntu 24.04 EC2 server (as the ubuntu user, with sudo).
# Installs nginx + Python, fetches the code and prepares the service.
# The secrets file backend/.env is NOT created here; it is copied separately.
set -euo pipefail

REPO_URL="${1:?usage: server-setup.sh <git repo url>}"

sudo apt-get update -y
sudo apt-get install -y nginx python3-venv python3-pip git

sudo useradd --system --home /srv/change-desk --shell /usr/sbin/nologin changedesk || true
sudo mkdir -p /srv/change-desk/frontend-dist
sudo chown -R ubuntu:ubuntu /srv/change-desk

git clone "$REPO_URL" /srv/change-desk/app
python3 -m venv /srv/change-desk/venv
/srv/change-desk/venv/bin/pip install --quiet --upgrade pip
/srv/change-desk/venv/bin/pip install --quiet -r /srv/change-desk/app/backend/requirements.txt

sudo cp /srv/change-desk/app/deploy/change-desk.service /etc/systemd/system/
sudo cp /srv/change-desk/app/deploy/nginx.conf /etc/nginx/sites-available/change-desk
sudo ln -sf /etc/nginx/sites-available/change-desk /etc/nginx/sites-enabled/change-desk
sudo rm -f /etc/nginx/sites-enabled/default
sudo systemctl daemon-reload
sudo systemctl enable change-desk
echo "Setup complete. Next: copy backend/.env, then run deploy/release.sh"
