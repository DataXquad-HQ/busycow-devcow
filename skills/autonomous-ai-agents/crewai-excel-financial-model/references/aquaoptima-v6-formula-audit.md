# AquaOptima v6 Formula Audit — Ground Truth (2026-05-19)

Source file: `AquaOptima_v6.xlsx` (Feishu token: J6mkb63PXoKh62xN8LpjP7fmpcg)
Audit run: openpyxl data_only=False, `cell.value is not None` guard applied

## Per-Tab Coverage

| Tab | Rows×Cols | Formulas | Hardcoded | Coverage | Status |
|-----|-----------|----------|-----------|----------|--------|
| Cover | 41×4 | 21 | 0 | 100% | ✅ OK |
| Assumptions | 183×3 | 0 | 148 | 0% | ✅ INPUT-ONLY |
| Market Sizing | 111×12 | 0 | 502 | 0% | ❌ FAIL |
| Station Ramp | 44×8 | 124 | 107 | 54% | ⚠️ WARN |
| Monthly CF | 59×28 | 945 | 189 | 83% | ✅ OK |
| P&L Annual | 34×11 | 0 | 168 | 0% | ❌ CRITICAL |
| DCF & Valuation | 54×8 | 65 | 35 | 65% | ⚠️ WARN |
| Unit Economics | 34×15 | 0 | 158 | 0% | ❌ CRITICAL |
| Scenario & Sensitivity | 46×10 | 28 | 42 | 40% | ⚠️ WARN |
| Use of Proceeds | 20×5 | 13 | 19 | 41% | ⚠️ WARN |
| Headcount Plan | 47×10 | 27 | 71 | 28% | ❌ FAIL |
| Impact | 82×10 | 180 | 25 | 88% | ✅ OK |

## Confirmed Bugs Found via Cell Inspection

### Bug 1 — Cover Y2 EBITDA points to wrong row
- `Cover!B17` = `='P&L Annual'!C19` → C19 = OpEx = $890,913 (NOT EBITDA)
- `Cover!C17` = `='P&L Annual'!H19` → H19 = OpEx = $890,913 (same value both scenarios — explains "two identical values" feedback)
- EBITDA is at P&L row 21: C21=$126,558 (Base), H21=$335,633 (Target)
- **Fix: B17→`='P&L Annual'!C21`, C17→`='P&L Annual'!H21`**

### Bug 2 — Portfolio MIRR hardcoded at 85%
- `DCF!D35` = `0.8511` (hardcoded float) — labelled "Portfolio MIRR (re-invest 25%, finance 10%)"
- `DCF!D34` = `=IRR(C51:H51)` — investor CF `[-1M, 0,0,0,0, 4,041K]` → IRR ≈ 32%
- 85% is the Operational MIRR (correctly at D40 as "Operational MIRR")
- Portfolio MIRR from investor CF `[-1M, 0,0,0,0, terminal]` using MIRR formula will be ≤ IRR (correct)
- **Fix: `D35=MIRR(C51:H51,MIRR_Reinv,MIRR_Fin)`, `E35=MIRR(C52:H52,MIRR_Reinv,MIRR_Fin)`**

### Bug 3 — P&L Annual entirely hardcoded (0% formula coverage)
- All Y1/Y2 revenue, COGS, EBITDA cells are static numbers
- Y3-Y5 are also hardcoded (Assumptions has them stored at B112-B144, just not referenced)
- DCF sheet correctly references P&L rows — P&L being wrong propagates errors to valuation
- **Fix: P&L Y1 cols (B) = `=SUM('Monthly CF'!E{row}:P{row})`, Y2 cols (C) = `=SUM(Q:AB)`, Y3-Y5 = `=Assumptions!B{row}`**

### Bug 4 — Unit Economics entirely hardcoded (0% formula coverage)
- All 158 numeric cells are static — LTV, CAC, LTV:CAC, payback, IRR
- None reference Assumptions named ranges
- **Fix: wire all calculated cells to named ranges (Avg_Station_Life, CAC_per_Station, tier pricing, etc.)**

### Bug 5 — A17 label duplicated in Assumptions
- A17: "Blended Avg / station / yr (Base)" = 9,857 (hardcoded)
- A19: "Blended Avg / station / yr (Base)" = 9,857.14 (hardcoded, higher precision — duplicate!)
- A18: "Blended Avg / station / yr (Target)" = 9,650 ← correct
- A20: "Blended Avg / station / yr (Target)" = 9,650 ← duplicate of A18
- **Fix: delete A19/B19 and A20/B20; make B17=`=690000/70` formula, B18=`=965000/100`**

## Key Cell References (for v10 patch script)

```python
# P&L Annual column → Monthly CF column mapping
# Y1 = Jan-Dec 2027 = Monthly CF cols E:P (columns 5-16)
# Y2 = Jan-Dec 2028 = Monthly CF cols Q:AB (columns 17-28)

# P&L row → Monthly CF row mapping (confirmed from cell inspection)
# Row 5:  Subscription Revenue
# Row 6:  Performance Fee Revenue
# Row 7:  Grants
# Row 11: TOTAL REVENUE
# Row 14: COGS
# Row 15: Gross Profit
# Row 19: OpEx  ← Cover was incorrectly pointing here for EBITDA
# Row 21: EBITDA  ← correct row for Cover KPI cells

# DCF cashflow ranges (confirmed)
# C51:H51 = Investor CF Base  [-1M, 0, 0, 0, 0, 4,041K]
# C52:H52 = Investor CF Target [-1M, 0, 0, 0, 0, 7,011K]
# C53:H53 = Op CF Base  [-1M, -216K, 127K, 3.14M, 6.6M, 14.28M]
# C54:H54 = Op CF Target [-1M, -237K, 169K, 6.2M, 18.77M, 30.58M]

# Assumptions Y3-Y5 named ranges (rows 112-144)
# B112=SubRevY3Base, B113=SubRevY4Base ... B144=OpExY5Target
# Station targets: B146-B151 (Base Y3/Y4/Y5, Target Y3/Y4/Y5)
```

## Assumptions Input Corrections for v10

| Cell | Current | Correct | Reason |
|------|---------|---------|--------|
| B74 | 19,000 | 20,000 | Founder pre-MRR salary (Kevin's directive) |
| B75 | 34,000 | 32,000 | Founder post-MRR salary (Kevin's directive) |
| B159 | 3 | 4 | Station life: 1yr initial + 3yr perf sharing = 4yr total |
| B68 | 10,000 | 4,000 | Platform Engineer TW hire ~$3-5K/mo range |
| After A56 | — | TWD=32.5 | Add TWD/USD FX rate (was missing) |
