"""FastAPI web app for the Конечная таблица generator."""
import json
import os
import uuid
from datetime import date

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import service

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATES_DIR = os.path.join(BASE_DIR, "templates")
STATIC_DIR = os.path.join(BASE_DIR, "static")
GENERATED_DIR = os.path.join(BASE_DIR, "output", "generated")

app = FastAPI(title="Конечная таблица — генератор недельного плана")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

os.makedirs(GENERATED_DIR, exist_ok=True)


@app.get("/")
def index():
    return FileResponse(os.path.join(TEMPLATES_DIR, "index.html"))


@app.post("/api/generate")
async def generate(
    source: UploadFile = File(...),
    week_start: str = Form(...),
    week_end: str = Form(...),
    to_days: str = Form(default="{}"),
):
    try:
        ws = date.fromisoformat(week_start)
        we = date.fromisoformat(week_end)
    except ValueError:
        raise HTTPException(status_code=400, detail="Неверный формат дат (ожидается ГГГГ-ММ-ДД)")
    if ws > we:
        raise HTTPException(status_code=400, detail="Дата начала позже даты окончания")

    try:
        to_days_map = json.loads(to_days) if to_days else {}
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Неверный формат to_days")

    if not source.filename or not source.filename.lower().endswith((".xlsx", ".xlsm")):
        raise HTTPException(status_code=400, detail="Ожидается файл исходной таблицы (.xlsx/.xlsm)")

    try:
        source_bytes = await source.read()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Не удалось прочитать файл: {exc}")

    try:
        preview, xlsm_bytes, skipped, renames = service.generate(
            source_bytes, ws, we, to_days_map,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Ошибка генерации: {exc}")

    token = uuid.uuid4().hex
    path = os.path.join(GENERATED_DIR, f"{token}.xlsm")
    with open(path, "wb") as f:
        f.write(xlsm_bytes)

    return {
        "preview": preview,
        "download_token": token,
        "skipped_source_lines": skipped,
        "line_renames": renames,
        "week_start": ws.isoformat(),
        "week_end": we.isoformat(),
    }


@app.get("/api/download")
def download(token: str):
    path = os.path.join(GENERATED_DIR, f"{token}.xlsm")
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="Файл не найден или истёк")
    return FileResponse(
        path,
        media_type="application/vnd.ms-excel.sheet.macroEnabled.12",
        filename="Конечная таблица.xlsm",
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
