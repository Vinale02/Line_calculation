# Проект

## Проект概述
Генератор недельного плана производства гофриленного картона («Конечная таблица»).
Берёт недельные заказы из исходной таблицы, разбивает их по дням с учётом лимитов
производственной линии и дней ТО, заполняет шаблон `Конечная таблица.xlsm` и
возвращает предпросмотр + файл на скачивание. Пользователь — планировщик цеха.

## 技术与运行环境
- Python 3.14.10, виртуальное окружение `.venv`.
- Зависимости: `openpyxl` 3.1.5, `fastapi` 0.166.0, `uvicorn` 0.56.0, `python-multipart` 0.0.34.
- Платформа: разработка под Linux; целевой развёртывание — Windows (UNC-путь к реестру), self-contained `planner.exe` (PyInstaller), данные рядом с exe.

## 常用命令
| 用途 | 命令 |
|---|---|
| Установка | `.venv/bin/pip install -r requirements.txt` (Python 3.14) |
| Запуск | `.venv/bin/python run.py` — uvicorn + браузер, host/port из `config.json` |
| Запуск (разработка) | `.venv/bin/python -m uvicorn app.main:app --reload` |
| Сборка (exe) | `pyinstaller planner.spec --noconfirm` → `dist/planner.exe` |
| Деплой | тег `v*` → CI `windows-latest` → `planner-windows.zip` + GitHub Release |
| Тест/валидация | `.venv/bin/python scripts/e2e_validate.py` |

## 架构概览
Поток данных: исходный `.xlsx` → `parser` → `registry` (итоги по заказу) →
`split` (разбивка по дням) → `template_writer` (запись в шаблон) → `.xlsm` + предпросмотр.

- `app/parser.py` — чтение исходной таблицы (`data_only=True`), построение `Order` по листа-линиям.
- `app/lines.py` — сопоставление имён листов исходной таблицы листам шаблона.
- `app/registry.py` — справочник заказов; `total_for(sku)` даёт «Всего по заказу».
- `app/spravochnik.py` — лимиты и категория «А»; хранилище `data/spravochnik.json` (редактируемый), `load()/save()`.
- `app/split.py` — `split_line(orders, line, limits, TO_DAYS, WEEK_START, WEEK_END) -> LinePlan`; ядро разбивки.
- `app/template_writer.py` — `write_line`/`clear_line`; detect_scheme, слияния, VLOOKUP, ИТОГО, шапка.
- `app/service.py` — оркестрация `generate(...) -> (preview, xlsm_bytes, skipped, line_renames)`.
- `app/config.py` — единый источник путей/настроек: `config.json` рядом с приложением, резолв от `app_dir()` (frozen — каталог exe) / `bundle_dir()` (templates, static).
- `app/main.py` — FastAPI: `POST /api/generate`, `GET /api/download`, статика и `templates/index.html`.
- `run.py` — точка входа: uvicorn + single-instance (bind сокета) + автооткрытие браузера.

## 项目规范真源
- Согласованная спецификация: `.agent/workflow/konechnaya-tablica-app.md`.
- Отдельного `CONTRIBUTING`/lint-конфига нет — 待确认.

## 不变量与红线
- **VBA обязательна**: шаблон грузится и сохраняется с `keep_vba=True`; потеря `vbaProject.bin` — дефект.
- **Формат вывода зафиксирован** («Форматы зафиксированы») — не менять структуру колонок/合并/ИТОГО.
- **Переполнение (overflow) не пишется в вывод** — только перечисляется в предпросмотре для ручной обработки.
- Округление плана — 2 знака (`_round_plan`).
- Размещение заказа — от его даты в исходной таблице, с зажимом в неделю; избыток переносится на последующие рабочие дни.
- Линии Кранц/Hop1 без заказов — область данных очищается (шапка/штамп/подписи сохраняются).
- **Лист исходной таблицы может называться иначе, чем лист шаблона** — последняя линия приходит как «НОР1» вместо «Hop1»; имена разрешаются через `app/lines.resolve` (нормализация + таблица алиасов) до `split`/`write_line`.

## 文档与过程记录位置
- Долговременная спецификация: `.agent/workflow/konechnaya-tablica-app.md`.
-过程记录: `.agent/workflow/` (для длинных задач — отдельный `PROGRESS-<task>.md`).

## 外部依赖
- Реестр заказов (прод): `V:\Планы-графики производства\Планы производства\Реестр заказов.xlsx`, лист «Реестр заказов», ключ в столбце A.
- Реестр (разработка): `data/test_registry.xlsx`.
- Конфиг: `config.json` рядом с приложением (пути шаблона/реестра, порт, output). Env-перекрытия `KONECHNAYA_*` (плюс `HOST`/`PORT`); `KONECHNAYA_CONFIG` — путь к альтернативному config-файлу.

## 分支与交付策略
- Репозиторий: GitHub `Vinale02/Line_calculation`, ветка `main`, remote `origin`.
- **Поставка по умолчанию — сразу commit + push после изменений**, без отдельного запроса пользователя (правило пользователя).

## 已知限制与环境注意事项
- Standalone-упаковка: PyInstaller onefile (`planner.exe`), данные рядом с exe. Сборка — CI `windows-latest` (тег `v*`) → `planner-windows.zip` в Releases, либо `build.bat` на дуал-буте. Docker отложен. Деплой/обновление — распаковать zip на ПК, затем подменять один `planner.exe`.
- Ручное редактирование ячеек в UI отложено; поддерживаются только генерация по неделе и дни ТО.
- Переключение реестра между прод-путём `V:\...` и `data/test_registry.xlsx` — через `registry_path` в `config.json` (или env `KONECHNAYA_REGISTRY`).
- Валидация e2e ограничена 5 линиями с данными (`K4S1..K1S2`); Кранц/Hop1 проверяются как очищаемые.
