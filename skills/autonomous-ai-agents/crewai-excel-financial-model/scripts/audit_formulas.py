#!/usr/bin/env python3
"""
Standalone Excel formula coverage audit script.
Usage: python3 audit_formulas.py /path/to/file.xlsx

Per-sheet pass/warn/fail verdict. Assumptions sheet is always marked INPUT (0% is correct).
CRITICAL: always filter cell.value is not None before checking data_type — openpyxl
sets data_type='n' on empty cells, which inflates the hardcoded count.
"""
import sys
from pathlib import Path

try:
    import openpyxl
except ImportError:
    print("ERROR: openpyxl not installed. Run: pip install openpyxl")
    sys.exit(1)

# Accept path from argv or use default
EXCEL_PATH = sys.argv[1] if len(sys.argv) > 1 else None
if not EXCEL_PATH:
    print("Usage: python3 audit_formulas.py /path/to/file.xlsx")
    sys.exit(1)

p = Path(EXCEL_PATH)
if not p.exists():
    print(f"ERROR: File not found: {EXCEL_PATH}")
    sys.exit(1)

print(f"Auditing: {p.name} ({p.stat().st_size // 1024} KB)")
print()

wb = openpyxl.load_workbook(str(p), data_only=False)

# Sheets that are intentionally all-hardcoded (input sheets)
INPUT_ONLY_SHEETS = {"Assumptions", "assumptions", "Inputs", "inputs"}

total_f = total_h = 0

for sheet_name in wb.sheetnames:
    ws = wb[sheet_name]

    # CRITICAL: filter cell.value is not None FIRST
    # openpyxl default data_type='n' applies to empty cells too
    formulas = []
    hardcoded = []

    for row in ws.iter_rows():
        for cell in row:
            if cell.value is None:
                continue
            v = str(cell.value)
            if v.startswith("="):
                formulas.append(cell.coordinate)
            elif cell.data_type == "n":
                hardcoded.append(f"{cell.coordinate}={v[:30]}")

    f, h = len(formulas), len(hardcoded)
    total_f += f
    total_h += h
    total = f + h
    pct = (f / total * 100) if total > 0 else 0

    if sheet_name in INPUT_ONLY_SHEETS:
        status = "⚪ INPUT"
        verdict = "correct — input-only sheet"
    elif pct >= 70:
        status = "✅ OK   "
        verdict = ""
    elif pct >= 50:
        status = "⚠️  WARN "
        verdict = "consider adding more formula cross-refs"
    else:
        status = "❌ FAIL "
        verdict = "too many hardcoded calculated values"

    note = f"  # {verdict}" if verdict else ""
    print(f"  [{status}] {sheet_name}: {f}F {h}H {pct:.0f}%{note}")

    # Show first 5 hardcoded examples for failing sheets
    if pct < 70 and sheet_name not in INPUT_ONLY_SHEETS and hardcoded:
        examples = hardcoded[:5]
        print(f"             Hardcoded samples: {examples}")

wb.close()

grand_total = total_f + total_h
grand_pct = (total_f / grand_total * 100) if grand_total > 0 else 0
print()
print(f"  OVERALL: {total_f}F {total_h}H {grand_pct:.0f}% formula (excl. Assumptions)")
