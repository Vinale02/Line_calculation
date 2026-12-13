#!/usr/bin/env bash
# Запуск генератора «Конечная таблица» на Linux.
#
#   ./start.sh              foreground: сервер в терминале (Ctrl-C — стоп), открывает браузер
#   ./start.sh --daemon     фоновый сервер + лог; стоп — ./stop.sh
#
# Переменные окружения:
#   HOST     адрес сервера, по умолчанию 127.0.0.1 (0.0.0.0 — доступ по LAN)
#   PORT     порт сервера, по умолчанию 8000
#   RELOAD=1 автоперезагрузка при правках (разработка)
#
# Флаги: -d/--daemon   -b/--no-browser   -r/--reload   -h/--help
set -euo pipefail
cd "$(dirname "$0")"

HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-8000}"
DAEMON=0
BROWSER=1
RELOAD="${RELOAD:-0}"

usage() {
  cat <<'USAGE'
Запуск генератора «Конечная таблица».

  ./start.sh              foreground (Ctrl-C — стоп), открывает браузер
  ./start.sh --daemon     фоновый сервер + лог; стоп — ./stop.sh
  ./start.sh -b           то же, но не открывать браузер

Переменные окружения:
  HOST      адрес сервера (по умолчанию 127.0.0.1; 0.0.0.0 — доступ по LAN)
  PORT      порт сервера (по умолчанию 8000)
  RELOAD=1  автоперезагрузка при правках (разработка)

Флаги: -d/--daemon   -b/--no-browser   -r/--reload   -h/--help
USAGE
}

while [ $# -gt 0 ]; do
  case "$1" in
    -d|--daemon)     DAEMON=1 ;;
    -b|--no-browser) BROWSER=0 ;;
    -r|--reload)     RELOAD=1 ;;
    -h|--help)       usage; exit 0 ;;
    *) echo "[ошибка] неизвестный аргумент: $1" >&2; usage; exit 1 ;;
  esac
  shift
done

PY=".venv/bin/python"
ARGS=(app.main:app --host "$HOST" --port "$PORT")
if [ "$RELOAD" = "1" ]; then ARGS+=(--reload); fi
if [ "$HOST" = "0.0.0.0" ] || [ "$HOST" = "::" ]; then
  BURL="http://127.0.0.1:${PORT}/"
else
  BURL="http://${HOST}:${PORT}/"
fi

open_browser() {
  [ "$BROWSER" = "1" ] || return 0
  if command -v xdg-open >/dev/null 2>&1; then
    xdg-open "$BURL" >/dev/null 2>&1 &
  elif command -v open >/dev/null 2>&1; then
    open "$BURL" >/dev/null 2>&1 &
  fi
}

port_busy() { ss -tulpn 2>/dev/null | awk -v p=":${PORT}$" '$5 ~ p' | grep -q .; }

if [ "$DAEMON" = "1" ]; then
  if port_busy; then
    echo "[run] Порт ${PORT} уже занят — возможно, сервер запущен (стоп: ./stop.sh)" >&2
  fi
  mkdir -p output
  nohup "$PY" -m uvicorn "${ARGS[@]}" --log-level info > output/server.log 2>&1 &
  echo "[run] Сервер в фоне: ${BURL}   (лог: output/server.log, стоп: ./stop.sh)"
  ok=0
  for _ in 1 2 3 4 5 6 7 8 9 10; do
    curl -fs -o /dev/null "$BURL" && { ok=1; break; }
    sleep 1
  done
  open_browser
  [ "$ok" = "1" ] || echo "[предупреждение] Сервер не отвечает на ${BURL}. См. output/server.log" >&2
  exit 0
fi

echo "[run] Сервер: ${BURL}   (Ctrl-C — остановка)"
( sleep 1; open_browser ) &
exec "$PY" -m uvicorn "${ARGS[@]}"
