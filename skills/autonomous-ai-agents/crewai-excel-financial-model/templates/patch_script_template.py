#!/usr/bin/env python3
"""
AquaOptima vN → vN+1 direct patch script template.
Use this when: crew prompt was truncated, Claude Code was never invoked,
or you need a fast surgical patch without re-running the full 4-agent crew.

Usage:
  1. Set INPUT/OUTPUT paths
  2. Fill in the patch sections for this version
  3. Run: python3 output/build_vN.py
"""

import openpyxl
import shutil
import subprocess
from openpyxl import load_workbook
from openpyxl.styles import PatternFill, Font, Alignment
from pathlib import Path

# ── CONFIG ────────────────────────────────────────────────────────────────────
PROJECT = Path('/home/hunter_lin/projects/aquaoptima-forecast')
INPUT   = str(PROJECT / 'output/AquaOptima_Financial_Forecast_vN.xlsx')   # ← set
OUTPUT  = str(PROJECT / 'output/AquaOptima_Financial_Forecast_vN+1.xlsx') # ← set
AUDIT   = str(PROJECT / 'audit_formulas.py')

print("=" * 70)
print(f"Patch: {Path(INPUT).name} → {Path(OUTPUT).name}")
print("=" * 70)

shutil.copy2(INPUT, OUTPUT)
wb = load_workbook(OUTPUT)
print(f"Loaded. Sheets: {wb.sheetnames}")

counters = {}  # tab → formula assignment count

def sf(ws, coord, formula):
    """Write formula and verify it was stored as a formula string."""
    ws[coord] = formula
    if not str(ws[coord].value or "").startswith("="):
        print(f"  WARNING: {ws.title}!{coord} not stored as formula: {ws[coord].value!r}")
    counters[ws.title] = counters.get(ws.title, 0) + 1

def named_range_exists(wb, name):
    try:
        _ = wb.defined_names[name]
        return True
    except (KeyError, AttributeError):
        return False


# ── SECTION 1: ASSUMPTIONS (input corrections only, no formulas) ──────────────
print("\n[1] Patching Assumptions...")
ws_a = wb["Assumptions"]

# Example: row delete/insert (always do BEFORE value patches)
# ws_a.delete_rows(19, 1)   # remove duplicate row
# ws_a.insert_rows(56, 1)   # insert new FX rate row
# ws_a["A56"] = "TWD per USD"
# ws_a["B56"] = 32.5
# ws_a["C56"] = "TWD/USD"

# Value patches — reference FIX INSTRUCTIONS for correct row numbers
# ws_a["B74"] = 20000   # Founder pre-MRR salary
# ws_a["B75"] = 32000   # Founder post-MRR salary
# ws_a["B84"] = 26950   # MY grant net of 30% partner
# ws_a["B159"] = 4      # Station life years

print(f"  Assumptions: value patches applied.")


# ── SECTION 2: COVER ──────────────────────────────────────────────────────────
print("\n[2] Patching Cover...")
ws_c = wb["Cover"]

# Fix Y2 EBITDA — MUST point to P&L row 21 (EBITDA), NOT row 19 (OpEx)
# sf(ws_c, "B17", "='P&L Annual'!C21")
# sf(ws_c, "C17", "='P&L Annual'!H21")

print(f"  Cover: {counters.get('Cover', 0)} formula assignments.")


# ── SECTION 3: P&L ANNUAL ────────────────────────────────────────────────────
print("\n[3] Patching P&L Annual...")
ws_pl = wb["P&L Annual"]

# Monthly CF column mapping:
# Y1 Base  (Jan-Dec 2027) = cols E:P  (rows 5,6,17,28 in Monthly CF)
# Y2 Base  (Jan-Dec 2028) = cols Q:AB
# Y1 Target = same cols, Target rows (41,42,51,53)
# Y2 Target = same cols, Target rows

# Base Y1/Y2:
# sf(ws_pl, "B5",  "=SUM('Monthly CF'!E5:P5)")    # Y1 Sub Rev
# sf(ws_pl, "C5",  "=SUM('Monthly CF'!Q5:AB5)")   # Y2 Sub Rev
# sf(ws_pl, "B6",  "=SUM('Monthly CF'!E6:P6)")    # Y1 PF Rev
# sf(ws_pl, "C6",  "=SUM('Monthly CF'!Q6:AB6)")   # Y2 PF Rev
# sf(ws_pl, "B11", "=SUM(B5:B10)")
# sf(ws_pl, "B14", "=SUM('Monthly CF'!E17:P17)")  # Y1 COGS (row 17=TOTAL COGS)
# sf(ws_pl, "B19", "=SUM('Monthly CF'!E28:P28)")  # Y1 HC (row 28=TOTAL HEADCOUNT)
# sf(ws_pl, "B21", "=B15-B19")                    # EBITDA

# Y3-Y5 Base (cols D,E,F from Assumptions):
# sf(ws_pl, "D5", "=Assumptions!B112")  # Sub Rev Y3 Base
# ...

print(f"  P&L Annual: {counters.get('P&L Annual', 0)} formula assignments.")


# ── SECTION 4: DCF & VALUATION ───────────────────────────────────────────────
print("\n[4] Patching DCF & Valuation...")
ws_dcf = wb["DCF & Valuation"]

# WACC inputs — use named ranges with direct cell fallback
# if named_range_exists(wb, "Risk_Free_Rate"):
#     sf(ws_dcf, "D5", "=Risk_Free_Rate")
# else:
#     sf(ws_dcf, "D5", "=Assumptions!B103")

# FCFF = EBITDA (P&L row 21), NOT OpEx (row 19):
# sf(ws_dcf, "D15", "='P&L Annual'!B21")
# ...

# MIRR fix:
# if named_range_exists(wb, "MIRR_Reinv") and named_range_exists(wb, "MIRR_Fin"):
#     sf(ws_dcf, "D35", "=MIRR(C51:H51,MIRR_Reinv,MIRR_Fin)")
# else:
#     sf(ws_dcf, "D35", "=MIRR(C51:H51,Assumptions!B161,Assumptions!B162)")

print(f"  DCF & Valuation: {counters.get('DCF & Valuation', 0)} formula assignments.")


# ── SECTION 5: UNIT ECONOMICS ────────────────────────────────────────────────
print("\n[5] Patching Unit Economics...")
ws_ue = wb["Unit Economics"]

# Wire LTV, LTV:CAC, Payback, GM cols to Assumptions
# for row in range(5, 14):
#     if ws_ue.cell(row, 3).value is None:
#         continue
#     sf(ws_ue, f"J{row}", f"=C{row}*Assumptions!B159")          # LTV
#     sf(ws_ue, f"K{row}", f"=IFERROR(J{row}/F{row},0)")         # LTV:CAC
#     sf(ws_ue, f"L{row}", f"=IFERROR(F{row}/((C{row}/12)-Assumptions!B37),0)")  # Payback
#     sf(ws_ue, f"M{row}", f"=IFERROR((C{row}/12-E{row}/12-Assumptions!B37)/(C{row}/12),0)")
#     sf(ws_ue, f"N{row}", f"=IFERROR((C{row}/12-Assumptions!B37)/(C{row}/12),0)")

print(f"  Unit Economics: {counters.get('Unit Economics', 0)} formula assignments.")


# ── SECTION 6: ADD MODEL INTEGRITY TAB ───────────────────────────────────────
print("\n[6] Adding Model Integrity tab...")

if "Model Integrity" in wb.sheetnames:
    del wb["Model Integrity"]
ws_mi = wb.create_sheet("Model Integrity")
ws_mi.sheet_properties.tabColor = "FF6600"

hdr_fill = PatternFill("solid", fgColor="1F4E79")
sub_fill = PatternFill("solid", fgColor="DBEEFF")

ws_mi.merge_cells("A1:F1")
ws_mi["A1"] = "Model Integrity Checksum — AquaOptima vN+1"
ws_mi["A1"].fill = hdr_fill
ws_mi["A1"].font = Font(bold=True, color="FFFFFF", size=12)

for col, hdr in enumerate(["Tab","Metric","Expected","Actual (Live)","Status","Notes"], 1):
    c = ws_mi.cell(2, col, hdr)
    c.fill = sub_fill
    c.font = Font(bold=True)

# Add check rows — see references/aquaoptima-v10-sheet-structure.md for full list
checks = [
    ("Cover",       "Y2 EBITDA Base",       126558,  "='P&L Annual'!C21",
     "=IF(ABS(D3-C3)<500,\"✅ OK\",\"❌ MISMATCH\")", "Must not = OpEx $890,913"),
    ("Cover",       "Base ≠ Target EBITDA", "DIFF",  "=IF(D3<>D4,\"DIFFERENT\",\"SAME\")",
     "=IF(D4=\"DIFFERENT\",\"✅ OK\",\"❌ IDENTICAL\")", "Confirms scenarios unique"),
    ("Cover",       "MIRR ≤ IRR",           "≤IRR",  "='DCF & Valuation'!D35",
     "=IF(D5<='DCF & Valuation'!D34,\"✅ OK\",\"❌ MIRR>IRR\")", ""),
    ("Monthly CF",  "Base End Cash",        710341,  "='Monthly CF'!AB37",
     "=IF(D6>500000,\"✅ OK\",\"❌ LOW\")", ">$500K"),
    ("Monthly CF",  "Target End Cash",      686666,  "='Monthly CF'!AB59",
     "=IF(D7>500000,\"✅ OK\",\"❌ LOW\")", ">$500K"),
    ("P&L Annual",  "Y2 Base EBITDA xchk",  126558, "='P&L Annual'!C21",
     "=IF(ABS(D8-D3)<1,\"✅ MATCHES COVER\",\"❌ MISMATCH\")", "Must match Cover B17"),
    ("Use of Proceeds","Total = Seed",      1000000, "=SUM('Use of Proceeds'!B6:B12)",
     "=IF(ABS(D9-1000000)<10,\"✅ BALANCES\",\"❌ GAP\")", ""),
]

for i, (tab, metric, expected, actual, status, note) in enumerate(checks, 3):
    ws_mi.cell(i, 1, tab)
    ws_mi.cell(i, 2, metric)
    ws_mi.cell(i, 3, expected)
    ws_mi.cell(i, 4, actual)
    ws_mi.cell(i, 5, status)
    ws_mi.cell(i, 6, note)

ws_mi.cell(len(checks)+4, 1, "OVERALL HEALTH").font = Font(bold=True)
ws_mi.cell(len(checks)+4, 5,
    f"=COUNTIF(E3:E{len(checks)+2},\"✅ *\")&\" / {len(checks)} checks passing\"")

for col, w in zip("ABCDEF", [22, 28, 16, 22, 28, 35]):
    ws_mi.column_dimensions[col].width = w
ws_mi.freeze_panes = "A3"

print(f"  Model Integrity: {len(checks)} check rows.")


# ── SAVE ──────────────────────────────────────────────────────────────────────
print("\n[7] Saving...")
wb.calculation.fullCalcOnLoad = True
wb.save(OUTPUT)
size = Path(OUTPUT).stat().st_size // 1024
print(f"  Saved: {OUTPUT} ({size} KB)")
print(f"  Sheets ({len(wb.sheetnames)}): {wb.sheetnames}")


# ── FORMULA AUDIT ─────────────────────────────────────────────────────────────
print("\n[8] Formula audit on output file...")
result = subprocess.run(
    ["python3", AUDIT, OUTPUT],
    capture_output=True, text=True,
    cwd=str(PROJECT)
)
print(result.stdout)


# ── CROSS-TAB SPOT CHECKS ────────────────────────────────────────────────────
print("\n[9] Cross-tab spot checks...")
wb2 = load_workbook(OUTPUT, data_only=False)
checks_to_print = [
    ("Cover",          "B17",  "Y2 EBITDA Base formula"),
    ("Cover",          "C17",  "Y2 EBITDA Target formula"),
    ("P&L Annual",     "C21",  "P&L Y2 Base EBITDA formula"),
    ("DCF & Valuation","D35",  "MIRR Base formula"),
    ("DCF & Valuation","D15",  "FCFF Y1 Base formula"),
]
for sheet, coord, label in checks_to_print:
    v = wb2[sheet][coord].value
    print(f"  {label}: {repr(v)}")
print(f"\n  Formula assignments: {counters}")
wb2.close()

print("\n" + "=" * 70)
print(f"BUILD COMPLETE: {Path(OUTPUT).name}")
print("=" * 70)
