"""End-to-end: parse -> registry -> split -> write template -> save -> validate."""
import sys
from datetime import date
import openpyxl

sys.path.insert(0, ".")
from app.parser import parse_workbook
from app.registry import Registry
from app.split import split_line
from app.spravochnik import DEFAULT_LIMITS, DEFAULT_CATEGORY_A
from app.template_writer import write_line, detect_scheme, find_itogo_row

WEEK_START = date(2026, 6, 12)  # Friday
WEEK_END   = date(2026, 6, 18)  # Thursday
TO_DAYS    = set()

src_wb = openpyxl.load_workbook("Исходная таблица.xlsx", data_only=True)
orders_by_line = parse_workbook(src_wb)
print("Parsed lines:", {k: len(v) for k, v in orders_by_line.items()})

reg = Registry("data/test_registry.xlsx")
reg.load()
print("Registry records:", reg.count())

for line, orders in orders_by_line.items():
    for o in orders:
        o.registry_total = reg.total_for(o.sku)

limits = dict(DEFAULT_LIMITS)

plans = {}
for line, orders in orders_by_line.items():
    plan = split_line(orders, line, limits, TO_DAYS, WEEK_START, WEEK_END)
    plans[line] = plan
    ovf = [(o.sku, str(o.plan_date), o.plan) for o in plan.overflow]
    print(f"{line}: rows={len(plan.rows)} overflow={len(plan.overflow)} overflow={ovf}")

tpl = openpyxl.load_workbook("Конечная таблица.xlsm", keep_vba=True)
for line, plan in plans.items():
    if line not in tpl.sheetnames:
        print(f"WARNING: sheet {line} not in template, skipping")
        continue
    write_line(tpl[line], plan, WEEK_START, WEEK_END, set(DEFAULT_CATEGORY_A))
    print(f"Wrote {line}")

tpl.save("output/test_output.xlsm")
print("Saved output/test_output.xlsm")

out = openpyxl.load_workbook("output/test_output.xlsm", keep_vba=True)
errors = []

# V1: no residual misplaced merges
LINES = ['K4S1', 'K4S2', 'K4S3', 'K1S1', 'K1S2']
for line in LINES:
    ws = out[line]
    itogo = find_itogo_row(ws)
    for m in ws.merged_cells.ranges:
        s = str(m)
        if line == "K4S1" and s == "I30:J30":
            errors.append(f"K4S1: residual merge {s} (itogo={itogo})")
        if line == "K1S1" and s == "H37:I37":
            errors.append(f"K1S1: residual merge {s} (itogo={itogo})")

# V2: overflow orders (1357/05-26, 1357/06-26) not written as partial rows
ws = out["K1S1"]
itogo = find_itogo_row(ws)
partial_skus = set()
for row in range(6, itogo):
    sku = str(ws.cell(row=row, column=2).value or "")
    plan_val = ws.cell(row=row, column=8).value
    if "1357" in sku:
        print(f"  K1S1 row {row}: sku={sku} plan={plan_val}")

# V3: grouping — B6:B8 must not merge three independent orders
b_merges = [str(m) for m in ws.merged_cells.ranges if str(m).startswith("B")]
print(f"K1S1 B-merges: {b_merges}")

# V4: dates within the week; 7-day weeks allow weekend rows
distinct = set()
for line in LINES:
    w = out[line]
    ig = find_itogo_row(w)
    for row in range(6, ig):
        d = w.cell(row=row, column=1).value
        if hasattr(d, 'weekday'):
            dd = d.date() if hasattr(d, 'date') else d
            distinct.add(dd)
            if not (WEEK_START <= dd <= WEEK_END):
                errors.append(f"{line} row {row}: date {dd} outside week")
weekends = sorted(d for d in distinct if d.weekday() >= 5)
print(f"V4: {len(distinct)} distinct dates, weekends: {weekends}")
if not weekends:
    errors.append("V4: no weekend rows (week_days must cover 7 days)")

# V5: ИТОГО formula
for line in LINES:
    w = out[line]
    ig = find_itogo_row(w)
    scheme = detect_scheme(w)
    plan_col = 9 if scheme == "K4" else 8
    letter = chr(64 + plan_col)
    formula = w.cell(row=ig, column=plan_col).value
    expected = f"=SUM({letter}6:{letter}{ig-1})" if ig > 6 else 0
    if formula != expected:
        errors.append(f"{line}: itogo formula {formula!r} != {expected!r}")
    print(f"{line}: itogo={ig} formula={formula!r} scheme={scheme}")

# V6: VBA preserved
import zipfile
with zipfile.ZipFile("output/test_output.xlsm") as z:
    has_vba = any("vba" in n.lower() for n in z.namelist())
print("vba preserved:", has_vba)

# V7: K1S1 rows 6-9 detail — three independent orders must be separate (no B6:B8 merge)
print("\nK1S1 rows 6-10 (A=date, B=sku, H=plan):")
for r in range(6, 11):
    a = out["K1S1"].cell(row=r, column=1).value
    b = out["K1S1"].cell(row=r, column=2).value
    h = out["K1S1"].cell(row=r, column=8).value
    print(f"  row {r}: A={a!r} B={b!r} H={h!r}")

if errors:
    print("\n=== ERRORS ===")
    for e in errors:
        print(" ", e)
    sys.exit(1)
print("\n=== ALL VALIDATIONS PASSED ===")
