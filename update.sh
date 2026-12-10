#!/usr/bin/env bash
# Обновление Line_calculation из GitHub: git pull + зависимости + перезапуск сервера.
set -euo pipefail
cd "$(dirname "$0")"

PORT="${UPDATE_PORT:-8000}"

if ! command -v git >/dev/null 2>&1; then
  echo "[ошибка] git не найден в PATH. Установите git и повторите." >&2
  exit 1
fi

echo "[update] Забираю последние изменения с GitHub (origin/main)..."
if ! git pull --ff-only; then
  echo "[ошибка] git pull не удался. Вероятно, есть локальные изменения или расхождение с origin/main." >&2
  echo "         Разберитесь вручную (git status / git stash) и повторите." >&2
  exit 1
fi

if [ ! -x ".venv/bin/python" ]; then
  echo "[update] виртуальное окружение отсутствует — создаю .venv..."
  python3 -m venv .venv
fi

echo "[update] Обновляю зависимости из requirements.txt..."
.venv/bin/python -m pip install --quiet --disable-pip-version-check -r requirements.txt

echo "[update] Перезапускаю сервер на порту ${PORT}..."
pids=$(ss -tulpn 2>/dev/null | awk -v pat=":${PORT}$" '$5 ~ pat' | grep -oE 'pid=[0-9]+' | cut -d= -f2 | sort -u || true)
if [ -n "$pids" ]; then
  echo "[update] Останавливаю старый процесс (PID: $pids)"
  for p in $pids; do kill "$p" 2>/dev/null || true; done
  sleep 1
fi

mkdir -p output
nohup .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port "$PORT" --log-level info > output/server.log 2>&1 &

ok=0
for _ in 1 2 3 4 5 6 7 8 9 10; do
  if curl -fsS -o /dev/null "http://127.0.0.1:${PORT}/"; then
    ok=1
    break
  fi
  sleep 1
done

if [ "$ok" = "1" ]; then
  echo "[update] Готово. Сервер работает: http://127.0.0.1:${PORT}  (лог: output/server.log)"
else
  echo "[предупреждение] Сервер не отвечает на http://127.0.0.1:${PORT}. Проверьте output/server.log" >&2
  exit 1
fi
