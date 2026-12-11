#!/bin/zsh
export PATH="/usr/local/bin:/opt/homebrew/bin:$PATH"
cd "$(dirname "$0")"
if [[ ! -x .venv/bin/python ]]; then
  echo "Chưa cài môi trường. Xem README.md để chạy các bước cài đặt."
  exit 1
fi
exec .venv/bin/python launch.py
