#!/usr/bin/env bash
# Остановка сервера «Конечная таблица» на порту ${PORT:-8000}.
set -euo pipefail
cd "$(dirname "$0")"

PORT="${PORT:-8000}"

pids=$(ss -tulpn 2>/dev/null | awk -v pat=":${PORT}$" '$5 ~ pat' \
       | grep -oE 'pid=[0-9]+' | cut -d= -f2 | sort -u || true)

if [ -n "$pids" ]; then
  echo "[stop] Останавливаю процесс(ы) на порту ${PORT}:"
  echo "$pids" | sed 's/^/  PID /'
  for p in $pids; do kill "$p" 2>/dev/null || true; done
  sleep 1
  echo "Остановлено."
else
  echo "[stop] Порт ${PORT} свободен — сервер не запущен."
fi
