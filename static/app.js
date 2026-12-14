"use strict";

const LINES = ["K4S1", "K4S2", "K4S3", "Кранц", "Hop1", "K1S1", "K1S2"];

function fmt(d) {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

function workingDays(startStr, endStr) {
  const days = [];
  const d = new Date(startStr + "T00:00:00");
  const e = new Date(endStr + "T00:00:00");
  if (d > e) return days;
  while (d <= e) {
    const wd = d.getDay();
    if (wd >= 1 && wd <= 5) days.push(fmt(d));
    d.setDate(d.getDate() + 1);
  }
  return days;
}

function buildToGrid() {
  const start = document.getElementById("week_start").value;
  const end = document.getElementById("week_end").value;
  const days = workingDays(start, end);
  const grid = document.getElementById("to-grid");
  grid.innerHTML = "";
  if (days.length === 0) {
    grid.textContent = "В выбранной неделе нет рабочих дней.";
    return;
  }
  const header = document.createElement("div");
  header.className = "to-row to-header";
  header.appendChild(document.createElement("span")).className = "to-line";
  header.appendChild(document.createElement("span")).className = "to-line";
  header.firstChild.textContent = "Линия";
  for (const day of days) {
    const cell = document.createElement("span");
    cell.className = "to-day";
    cell.textContent = day.slice(8) + "." + day.slice(5, 7);
    header.appendChild(cell);
  }
  grid.appendChild(header);

  for (const line of LINES) {
    const row = document.createElement("div");
    row.className = "to-row";
    const label = document.createElement("span");
    label.className = "to-line";
    label.textContent = line;
    row.appendChild(label);
    for (const day of days) {
      const cell = document.createElement("label");
      cell.className = "to-day";
      const cb = document.createElement("input");
      cb.type = "checkbox";
      cb.dataset.line = line;
      cb.dataset.day = day;
      cell.appendChild(cb);
      row.appendChild(cell);
    }
    grid.appendChild(row);
  }
}

function getToDays() {
  const map = {};
  document.querySelectorAll('#to-grid input[type=checkbox]:checked').forEach(cb => {
    const line = cb.dataset.line;
    (map[line] = map[line] || []).push(cb.dataset.day);
  });
  return map;
}

function setStatus(msg, isError) {
  const el = document.getElementById("status");
  el.textContent = msg || "";
  el.className = "status" + (isError ? " error" : "");
}

function renderPreview(preview) {
  const body = document.getElementById("preview-body");
  body.innerHTML = "";
  for (const plan of preview) {
    const card = document.createElement("div");
    card.className = "line-card";
    const h = document.createElement("h3");
    h.textContent = plan.line;
    card.appendChild(h);

    if (plan.rows.length === 0) {
      const empty = document.createElement("p");
      empty.className = "empty";
      empty.textContent = "Нет заказов — область данных очищена.";
      card.appendChild(empty);
    } else {
      const table = document.createElement("table");
      table.className = "plan-table";
      const thead = document.createElement("thead");
      thead.innerHTML = "<tr><th>Дата</th><th>SKU</th><th>План</th><th>Примечание</th></tr>";
      table.appendChild(thead);
      const tbody = document.createElement("tbody");
      for (const r of plan.rows) {
        const tr = document.createElement("tr");
        tr.dataset.kind = r.kind;
        const day = document.createElement("td");
        day.textContent = r.kind === "reosnastka" || r.kind === "to" ? "" : r.day.slice(8) + "." + r.day.slice(5, 7);
        const sku = document.createElement("td");
        if (r.kind === "reosnastka") sku.textContent = "ПЕРЕОСНАСТКА";
        else if (r.kind === "to") sku.textContent = "ТО";
        else sku.textContent = r.sku || "";
        const planCell = document.createElement("td");
        planCell.textContent = r.kind === "order" || r.kind === "continuation" ? String(r.plan) : "";
        const note = document.createElement("td");
        note.textContent = r.note || "";
        tr.appendChild(day); tr.appendChild(sku); tr.appendChild(planCell); tr.appendChild(note);
        tbody.appendChild(tr);
      }
      table.appendChild(tbody);
      card.appendChild(table);
    }

    if (plan.overflow && plan.overflow.length > 0) {
      const warn = document.createElement("div");
      warn.className = "overflow";
      const items = plan.overflow
        .map(o => `${o.sku} (${o.plan_date || "—"}): ${o.plan}`)
        .join(", ");
      warn.textContent = `Не помещаются в неделю (обработайте вручную): ${items}`;
      card.appendChild(warn);
    }
    body.appendChild(card);
  }
  document.getElementById("preview").hidden = false;
}

async function generate() {
  const source = document.getElementById("source").files[0];
  if (!source) { setStatus("Выберите файл исходной таблицы.", true); return; }
  const week_start = document.getElementById("week_start").value;
  const week_end = document.getElementById("week_end").value;
  if (!week_start || !week_end) { setStatus("Укажите начало и конец недели.", true); return; }

  const fd = new FormData();
  fd.append("source", source);
  fd.append("week_start", week_start);
  fd.append("week_end", week_end);
  fd.append("to_days", JSON.stringify(getToDays()));

  setStatus("Генерация…");
  document.getElementById("download").hidden = true;
  try {
    const resp = await fetch("/api/generate", { method: "POST", body: fd });
    const data = await resp.json();
    if (!resp.ok) {
      setStatus(data.detail || "Ошибка генерации.", true);
      return;
    }
    renderPreview(data.preview);
    const notes = [];
    const renames = Object.entries(data.line_renames || {});
    if (renames.length) {
      notes.push(`распознанные линии: ${renames.map(([from, to]) => `${from} → ${to}`).join(", ")}`);
    }
    if (data.skipped_source_lines && data.skipped_source_lines.length) {
      notes.push(`пропущенные линии вне шаблона: ${data.skipped_source_lines.join(", ")}`);
    }
    setStatus(notes.length ? `Готово. ${notes.join("; ")}.` : "Готово.");
    const dl = document.getElementById("download");
    dl.href = "/api/download?token=" + encodeURIComponent(data.download_token);
    dl.hidden = false;
  } catch (err) {
    setStatus("Ошибка сети: " + err.message, true);
  }
}

document.getElementById("week_start").addEventListener("change", buildToGrid);
document.getElementById("week_end").addEventListener("change", buildToGrid);
document.getElementById("generate").addEventListener("click", generate);
buildToGrid();
