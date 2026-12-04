#!/usr/bin/env bash
# Run from your own machine to ship the latest pushed code.
#   deploy/release.sh ubuntu@<server-address> <path-to-ssh-key>
# 1. builds the React app locally   2. copies it to the server
# 3. on the server: pull code, install packages, migrate, restart
set -euo pipefail

SERVER="${1:?usage: release.sh ubuntu@host key.pem}"
KEY="${2:?usage: release.sh ubuntu@host key.pem}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

# Empty VITE_API_BASE_URL = the site calls /api on its own address.
(cd "$ROOT/frontend" && VITE_API_BASE_URL= npm run build)

rsync -az --delete -e "ssh -i $KEY" "$ROOT/frontend/dist/" "$SERVER:/srv/change-desk/frontend-dist/"

ssh -i "$KEY" "$SERVER" 'bash -s' <<'REMOTE'
set -euo pipefail
cd /srv/change-desk/app
git pull --ff-only
/srv/change-desk/venv/bin/pip install --quiet -r backend/requirements.txt
cd backend
/srv/change-desk/venv/bin/python manage.py migrate --noinput
/srv/change-desk/venv/bin/python manage.py collectstatic --noinput
/srv/change-desk/venv/bin/python manage.py seed
sudo chown -R changedesk:changedesk /srv/change-desk/app/backend/staticfiles
sudo chmod 640 /srv/change-desk/app/backend/.env
sudo chown ubuntu:changedesk /srv/change-desk/app/backend/.env
sudo systemctl restart change-desk
sudo nginx -t && sudo systemctl reload nginx
sleep 2
systemctl is-active change-desk
REMOTE
echo "Released."
