# Standalone .exe (вариант A) — запись задачи

## Цель
Запуск «Конечной таблицы» на корпоративном ПК с урезанными правами: AppLocker/WDAC
режет `.bat/.cmd/.ps1/.sh`, нет прав ставить Python / вести `.venv`. Нужен self-contained
`.exe`, двойной клик, ярлык. Обновления — раз-в-неделю через ИТ (ручная подмена файла).

## Решения (зафиксированы пользователем)
- **Вариант A** — self-contained exe через PyInstaller (не Docker, не venv).
- **Сборка**: GitHub Actions `windows-latest` (основной) + `build.bat` на дуал-буте (запасной).
- **Обновления**: ручная подмена одного файла; автообновление/`update.bat` — вне скоупа.
- **Конфиг**: всё в `config.json` рядом с приложением (включая UNC-путь к реестру).
- **Язык ответов**: русский.

## Архитектура путей (`app/config.py`)
- `app_dir()` — каталог exe при `sys.frozen` (`Path(sys.executable).parent`), иначе корень
  репозитория. Держит `config.json`, `Конечная таблица.xlsm`, `data/`, `output/`.
- `bundle_dir()` — `_MEIPASS` при frozen (внутрь упакованы `templates/`, `static/`), иначе корень.
- Относительные пути в config.json резолвятся от `app_dir()`.
- Env-перекрытия: `KONECHNAYA_*` (плюс `HOST`/`PORT` без префикса); `KONECHNAYA_CONFIG` — путь к
  альтернативному config-файлу.
- `registry_path` читает openpyxl; `link_target` — цель `[1]Реестр заказов` для Excel, по умолчанию
  выводится из `registry_path` (`to_file_url`), можно переопределить.

## Сборка (PyInstaller)
- `planner.spec`: entry `run.py`, onefile, `collect_submodules` для uvicorn/multipart/openpyxl/
  starlette/fastapi/pydantic/app; `datas` = `templates/`, `static/`. Данные (шаблон, registry,
  spravochnik, config, output) — рядом с exe, не внутри.
- `build.bat`: venv `.venv` → pip install → `pyinstaller planner.spec` → стейдж `dist-pack/`.
- CI: тег `v*` → `.github/workflows/build.yml` → артефакт `planner-windows` + GitHub release.

## Раскладка целевой папки
`planner.exe` + `Конечная таблица.xlsm` + `config.json` + `data/` + `output/` (+ `version.json`).
`output/` пишется без UAC (user-writable).

## Статус
- [x] `app/config.py` — единый резолв путей (frozen/dev) + config.json + env-override.
- [x] `config.json` в корне (dev-значения).
- [x] Рефакторинг `main`/`service`/`registry`/`spravochnik` на `config.*`.
- [x] `run.py` — точка входа (uvicorn + single-instance + браузер).
- [x] Смоук: `service.generate` + e2e_validate + HTTP `/api/generate` (7 строк, 200).
- [x] `planner.spec` — PyInstaller-спека.
- [x] Smoke-сборка PyInstaller (Linux onefile): старт, статика, генерация — 200.
- [ ] `.github/workflows/build.yml` — CI на windows-latest.
- [ ] `build.bat` — сборка на дуал-буте.
- [ ] Commit + push.
