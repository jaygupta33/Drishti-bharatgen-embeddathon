#!/usr/bin/env bash
# Runs ON the EC2 instance (Ubuntu 24.04) as a sudo user. Expects /tmp/drishti_bundle.tgz and /tmp/drishti.env.
set -euo pipefail
sudo apt-get update -qq
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq nginx python3-venv apache2-utils >/dev/null
# 1 GB swap so pip/numpy and the 1 GB micro instance don't run out of memory (uses free EBS space, no extra cost)
if ! swapon --show | grep -q /swapfile; then
  sudo fallocate -l 1G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile >/dev/null && sudo swapon /swapfile
  grep -q /swapfile /etc/fstab || echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null
fi
id drishti >/dev/null 2>&1 || sudo useradd --system --home /opt/drishti --shell /usr/sbin/nologin drishti
sudo systemctl stop drishti 2>/dev/null || true
sudo mkdir -p /opt/drishti
sudo tar -xzf /tmp/drishti_bundle.tgz -C /opt/drishti
sudo install -m 600 /tmp/drishti.env /opt/drishti/.env && rm -f /tmp/drishti.env
sudo python3 -m venv /opt/drishti/.venv
sudo /opt/drishti/.venv/bin/pip install -q --upgrade pip
sudo /opt/drishti/.venv/bin/pip install -q -r /opt/drishti/deploy/requirements.txt
sudo chown -R drishti:drishti /opt/drishti
sudo install -m 644 /opt/drishti/deploy/drishti.service /etc/systemd/system/drishti.service
sudo install -m 644 /opt/drishti/deploy/nginx-drishti.conf /etc/nginx/sites-available/drishti
sudo ln -sf /etc/nginx/sites-available/drishti /etc/nginx/sites-enabled/drishti
sudo rm -f /etc/nginx/sites-enabled/default
sudo systemctl daemon-reload && sudo systemctl enable --now drishti
sudo nginx -t && sudo systemctl enable nginx && sudo systemctl reload nginx
for i in $(seq 1 30); do curl -sf http://127.0.0.1:8765/api/health >/dev/null && break; sleep 1; done
curl -s http://127.0.0.1:8765/api/health | head -c 400; echo
