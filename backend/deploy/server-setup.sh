#!/usr/bin/env bash
# One-time setup of a fresh Ubuntu EC2 instance. Run on the server:
#   bash deploy/server-setup.sh
set -euo pipefail

echo "== Installing Docker"
if ! command -v docker >/dev/null; then
  curl -fsSL https://get.docker.com | sudo sh
fi
sudo usermod -aG docker "$USER"

echo "== Adding 2 GB swap (keeps the image build from running out of memory)"
if ! swapon --show | grep -q /swapfile; then
  sudo fallocate -l 2G /swapfile
  sudo chmod 600 /swapfile
  sudo mkswap /swapfile
  sudo swapon /swapfile
  echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null
fi

echo
echo "Done. Log out and back in (so the docker group applies), then:"
echo "  cd ~/app/backend && bash deploy/deploy.sh"
