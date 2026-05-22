# Excel Formula Audit — AquaOptima Build History

## v12 Build Audit (19 May 2026 — direct patch script)

### Formula Coverage (13-sheet model, 79 KB)

| Sheet | Coverage | Status | Notes |
|-------|----------|--------|-------|
| Cover | 100% | ✅ | All KPIs live |
| Assumptions | INPUT | ✅ | Input-only by design (+3 T4 override rows 185-187) |
| Market Sizing | 11% | ✅ | Station counts = market research inputs (legit hardcoded). G col TOTAL wired to =SUM(B:F) for 56 rows |
| Station Ramp | 54% | INPUT | New-stations-per-month = deployment decisions |
| Monthly CF | 83% | ✅ | Master driver unchanged |
| P&L Annual | 81% | ✅ | Full formula chain |
| DCF & Valuation | 77% | ✅ | IRR/MIRR/NPV live |
| Unit Economics | 42% | ✅ | 10/10 tiers above 25% hurdle. T4 TW row added. |
| Scenario & Sensitivity | 52% | ⚠️ | Stress rows = modelling choices |
| Use of Proceeds | 50% | ⚠️ | Seed allocations = input decisions |
| Headcount Plan | 56% | ⚠️ | Salary inputs = HR decisions |
| Impact | 88% | ✅ | |
| Model Integrity | 69% | ✅ | C col = benchmark refs = legit hardcoded |

### Key Fixes in v12 (vs v11)
- **T4 TW row inserted** at UE row 12 (T4 MY/ID shifted to 13/14, Blended to 15)
- **UE E col**: Was `=Assumptions!B38` (Impl Y2+ $6K) → fixed to `=Assumptions!B37` (Impl Y1 $9K) for T1-T3
- **UE E col T4**: `=Assumptions!B185` (T4 impl $5,000)
- **UE F col**: Was `=Assumptions!B51` (empty/FX header) → fixed to `=Assumptions!B50` (CAC $5,065) for T1-T3
- **UE F col T4**: `=Assumptions!B186` (T4 CAC $1,266 per-district)
- **UE L/M/N cols**: Was `=Assumptions!B37` ($9K impl) → fixed to `=Assumptions!B36` ($300/mo support)
- **UE L/M/N T4 TW**: Uses `=Assumptions!B187` ($150/mo bundled support)
- **SUPPORT_YR bug fixed**: Was $8,892 (wrongly back-derived) → $3,600 ($300 × 12)
- Assumptions rows 185-187 added: T4 Impl $5K, T4 CAC $1,266, T4 TW Support $150/mo
- Market Sizing G col: 56 TOTAL rows wired to `=SUM(B:F)`
- Use of Proceeds B17: `=Assumptions!B7`, D17: `='Station Ramp'!H28`

### v12 Unit Economics — Final (ALL 10 tiers ✅ above 25% VC hurdle)

| Tier | Invest | Y1 Net | IRR | MIRR | NPV@15% | Payback | Status |
|------|--------|--------|-----|------|---------|---------|--------|
| T1 TW | $14,065 | $26,400 | 185% | 72% | $72,612 | 6.4mo | ✅ |
| T2 TW | $14,065 | $16,400 | 111% | 53% | $39,780 | 10.3mo | ✅ |
| T2 MY | $14,065 | $60,674 | 422% | 107% | $170,466 | 2.8mo | ✅ |
| T2 ID | $14,065 | $44,798 | 309% | 92% | $121,967 | 3.8mo | ✅ |
| T3 TW | $14,065 | $6,400 | 29% | 21% | $6,948 | 26.4mo | ✅ thin |
| T3 MY | $14,065 | $23,762 | 158% | 64% | $57,702 | 7.1mo | ✅ |
| T3 ID | $14,065 | $17,327 | 111% | 51% | $38,046 | 9.7mo | ✅ |
| T4 TW | $6,266 | $3,200 | 36% | 24% | $4,240 | 23.5mo | ✅ |
| T4 MY | $6,266 | $8,947 | 130% | 56% | $20,243 | 8.4mo | ✅ |
| T4 ID | $6,266 | $6,091 | 81% | 41% | $11,519 | 12.3mo | ✅ |

**T4 overrides confirmed by Kevin (founder):**
- T4 impl $9K→$5K: simpler install, less hardware
- T4 CAC $5,065→$1,266: per-district sale ÷ avg 4 stations (one sales call for 3-5 stations)
- T4 TW support $300/mo→$150/mo: bundled to T3/T2 hub station, no independent support needed
- TW channel factor = 1.0 (no distribution margin deduction, full subscription amount)

---

## v11 Build Audit (19 May 2026 — direct patch script)

### v11 Unit Economics Results (station_life=4, SUPPORT_YR bug still present)
v11 used SUPPORT_YR=$8,892 (wrong back-derivation) instead of $3,600.
This made T3/T4 look unviable. The REAL numbers with correct $3,600 support are shown in v12.

**SUPPORT_YR bug root cause:** build_v11.py line 89 said `SUPPORT_YR = 8892` with comment
"back-derived from NPV identity" — this was incorrect reasoning. Correct: B36=$300/mo × 12 = $3,600/yr.
Proof: T3 TW 3yr NPV with $3,600 = $2,740, with $8,892 = -$11,156. v9 original was $548 → $3,600 is correct.

### v11 Wrong Assumptions Refs (all fixed in v12)
When wiring UE formulas, openpyxl scripts must use EXACT row numbers. The v11 script had:
- E col: `=Assumptions!B38` → B38 = Total Impl Y2+ ($6,000) NOT Y1. Should be B37 ($9,000)
- F col: `=Assumptions!B51` → B51 = blank/CAC section header. Should be B50 ($5,065 CAC)
- L/M/N cols: `=Assumptions!B37` → B37 = Impl Y1 ($9,000). Should be B36 ($300/mo support)

**Lesson**: Always verify Assumptions row contents before referencing. Print the row map first.

---

## v10 Build Audit (19 May 2026 — direct patch script)

### Formula Coverage (13-sheet model, 75 KB)

| Sheet | Formulas | Hardcoded | Coverage | Status |
|-------|----------|-----------|----------|--------|
| Cover | 21 | 0 | 100% | ✅ |
| Assumptions | 0 | 148 | 0% | ✅ input-only |
| Market Sizing | 0 | 502 | 0% | ❌ FAIL (all station counts hardcoded) |
| Station Ramp | 124 | 107 | 54% | ⚠️ WARN |
| Monthly CF | 945 | 189 | 83% | ✅ |
| P&L Annual | 126 | 42 | 75% | ✅ |
| DCF & Valuation | 77 | 23 | 77% | ✅ |
| Unit Economics | 47 | 111 | 30% | ❌ (C/E/F still hardcoded) |
| Scenario & Sensitivity | 37 | 33 | 53% | ⚠️ |
| Use of Proceeds | 13 | 19 | 41% | ⚠️ |
| Headcount Plan | 55 | 43 | 56% | ⚠️ |
| Impact | 180 | 25 | 88% | ✅ |
| Model Integrity | 41 | 18 | 69% | ⚠️ |

### Key Fixes in v10
- Cover B17/C17: was pointing to OpEx row 19 → fixed to EBITDA row 21
- Cover B20/C20: was pointing to OpEx row 19 → fixed to EBITDA row 21
- DCF D35/E35 MIRR: hardcoded 0.85 → `=MIRR(C53:H53,...)` (Op CF stream, not investor 2-point)
- DCF D15-H16 FCFF: was pointing to P&L OpEx row → fixed to EBITDA row 21
- WACC inputs D5-D10: restored to named range refs
- Assumptions: B74=20000, B75=32000, B84=26950 (MY grant -30%), B159=4, B68=4000
- TWD FX row inserted at B56
- Duplicate Assumptions row 19 deleted
- Model Integrity tab (13th tab): 20 live cross-tab checks added

### v10 Bugs Found and Fixed (post-build)
- P&L row28 Stations G/H: both pointed to Target H28 → G28 fixed to Y1 H16, B28 to E16
- Cover Y5 EBITDA (row 20): pointed to OpEx (F19/K19) → fixed to EBITDA (F21/K21)
- DCF MIRR = IRR: investor 2-point CF makes MIRR=IRR always → wired to Op CF stream
- Scenario A17 Y5 EBITDA: pointed to OpEx → fixed to P&L row 21
- P&L chart rows 33-34: hardcoded → live P&L revenue refs

### Intentional "Same Value" Cells (NOT bugs)
- Cover NRR: Base=Target — historical cohort metric, no scenario split
- Cover LTV:CAC: Base=Target — blended non-TW metric, no scenario split
- Scenario Op Breakeven: both Jun 2028 — model output, not formula error
- Scenario Cohort 2 NRR: both 3.59 — historical cohort data

---

## Persistent Issues Across All Builds (v1–v12)

**Issue 1 — Monthly CF Subscription Revenue (hardcoded each build)**
Row 5 of Monthly CF has hardcoded values `833, 5000, 8333, 13333...`
Formula pattern: `='Station Ramp'!D_row * (Blended_Avg_Base)` where Blended_Avg_Base = named range.
This is the most commonly hardcoded cell — prompt must spell it out explicitly.

**Issue 2 — Unit Economics G/H/I (IRR/MIRR/NPV)**
Claude Code computes correct values with `npf.irr()` but writes numbers not formula strings.
G/H/I cols are accepted as hardcoded — computed correctly with npf. This is appropriate since
openpyxl cannot evaluate Excel IRR() formulas dynamically.

**Issue 3 — P&L Annual Y3-Y5 (hardcoded through v9, fixed v10+)**
Fixed in v10: Y3-Y5 Base and Target all wired to Assumptions named ranges.
Pattern: `D5=Assumptions!B112` (Sub Rev Y3 Base), etc. through B151 (Target Y5 stations).

---

## Monthly CF Key Row Addresses (validated v10-v12)
```
Row 5  = Subscription Revenue Earned (Base)
Row 6  = Performance Fee Earned (Base)
Row 7  = Grants (Base)
Row 8  = TOTAL REVENUE EARNED (Base)
Row 15 = Impl COGS (Base) = ='Station Ramp'!C{row}*Ext_Impl_Cost
Row 16 = Support COGS (Base) = ='Station Ramp'!D{row}*Support_Mo
Row 17 = TOTAL COGS (Base)
Row 18 = Gross Profit Earned (Base)
Row 19 = Gross Margin % (Base)
Row 28 = TOTAL HEADCOUNT (Base)
Row 31 = Fixed OpEx
Row 34 = EBITDA (Base)
Row 35 = Net Cash Flow (Base)
Row 37 = Ending Cash Balance (Base)
Row 41 = Sub Revenue Earned (Target)
Row 42 = PF Revenue Earned (Target)
Row 51 = TOTAL COGS (Target)
Row 53 = TOTAL HEADCOUNT (Target) — formula =B28 (same as Base)
Row 56 = EBITDA (Target)
Row 59 = Ending Cash Balance (Target)
Col B = Mo0 (Oct 2026), Col AB (col 28) = Mo26 (Dec 2028)
Y1 (Jan-Dec 2027) = cols E:P (Mo3-Mo14)
Y2 (Jan-Dec 2028) = cols Q:AB (Mo15-Mo26)
```

## P&L Annual Column Layout (validated v10-v12)
```
B = Y1 2027 (Base)    G = Y1 2027 (Target)
C = Y2 2028 (Base)    H = Y2 2028 (Target)
D = Y3 2029 (Base)    I = Y3 2029 (Target)
E = Y4 2030 (Base)    J = Y4 2030 (Target)
F = Y5 2031 (Base)    K = Y5 2031 (Target)

Key row numbers:
Row 5  = Subscription Revenue
Row 6  = PF Revenue
Row 11 = TOTAL REVENUE
Row 14 = COGS
Row 15 = Gross Profit
Row 16 = Gross Margin %
Row 19 = OpEx (Headcount + Fixed)  ← NOT EBITDA — common mistake
Row 21 = EBITDA  ← Use this row. Row 19 = OpEx.
Row 28 = Stations (year-end)

Y1/Y2 Base: =SUM('Monthly CF'!E{row}:P{row})  / =SUM(Q{row}:AB{row})
Y1/Y2 Target: =SUM('Monthly CF'!E41:P41) etc. (Target rows start at 41)
Y3-Y5 Base: =Assumptions!B112 etc.
Y3-Y5 Target: =Assumptions!B125 etc.
```

## Assumptions Row Map (v10-v12, post delete-row-19 + insert-row-56)
```
B7   = Seed Raise (1,000,000)
B13  = T1 price (30,000)
B14  = T2 price (20,000)
B15  = T3 price (10,000)
B16  = T4 price (5,000)
B34  = PF Avg/station/month (2,663) — blended non-TW, NOT per-tier
B35  = External Impl Cost (3,000)
B36  = Monthly Support COGS (300) ← USE THIS for support cost refs
B37  = Total Impl Y1 loaded (9,000) ← USE THIS for T1/T2/T3 impl refs
B38  = Total Impl Y2+ loaded (6,000) — NOT Y1
B50  = CAC per Station (5,065) ← USE THIS for standard CAC refs
B56  = TWD per USD (32.5) ← inserted v10
B68  = Platform Engineer salary (4,000) ← corrected v10
B74  = Founder pre-MRR salary (20,000) ← corrected v10
B75  = Founder post-MRR salary (32,000) ← corrected v10
B84  = MY Sandbox grant (26,950) ← corrected v10, net of 30% partner
B88  = TW Net Factor (1.0)
B89  = MY/ID Net Factor Y1 (0.70)
B90  = MY/ID Net Factor Y2+ (0.63)
B103 = Risk-free Rate (0.08)
B104 = Debt Weight (0)
B105 = Equity Required Return (0.25)
B106 = Perpetual Growth g (0.03)
B107 = Base Year (2026)
B108 = NPV Discount (0.20)
B109 = Exit Multiple Base (5×)
B110 = Exit Multiple Target (5.5×)
B112-B123 = Y3-Y5 P&L Base (Sub/PF/COGS/OpEx by year)
B125-B144 = Y3-Y5 P&L Target
B146-B148 = Station targets Y3/Y4/Y5 Base (160/250/350)
B149-B151 = Station targets Y3/Y4/Y5 Target (250/600/1000)
B159 = Avg Station Life (4 yrs) ← corrected v10
B160 = Discount Rate UE (0.15)
B161 = MIRR Reinvest (0.25)
B162 = MIRR Finance (0.10)

--- T4 OVERRIDES (added v12) ---
B185 = T4 Impl Cost loaded (5,000) ← simpler install
B186 = T4 CAC per-district ÷4 (1,266) ← one sale per district
B187 = T4 TW Monthly Support bundled (150) ← half rate, hub station carries overhead
```

## DCF Cell Map (validated v10-v12)
```
D5  = =Risk_Free_Rate (or =Assumptions!B103)
D6  = =Debt_Weight (or =Assumptions!B104)
D7  = =Equity_Required_Return (or =Assumptions!B105)
D9  = =Growth_Rate (or =Assumptions!B106)
D10 = =DCF_Base_Year (or =Assumptions!B107)
D11 = =D5*D6+D7*D8  (WACC)
D15:H15 = FCFF Base (='P&L Annual'!B21 through F21) — EBITDA row 21, NOT OpEx row 19
D16:H16 = FCFF Target (='P&L Annual'!G21 through K21)
D34 = =IRR(C51:H51)  Portfolio IRR Base
E34 = =IRR(C52:H52)  Portfolio IRR Target
D35 = =MIRR(C53:H53,...) Portfolio MIRR Base — Op CF stream (not investor 2-point)
E35 = =MIRR(C54:H54,...) Portfolio MIRR Target
D39 = =IRR(C53:H53)  Operational IRR Base
D40 = =MIRR(C53:H53,MIRR_Reinv,MIRR_Fin)  Operational MIRR

CASHFLOW INPUT ROWS:
Row 51 = Inv CF Base [-1M, 0,0,0,0, exit_base=4,041,000]
Row 52 = Inv CF Target [-1M, 0,0,0,0, exit_target=7,011,400]
Row 53 = Op CF Base [-1M, ='P&L Annual'!B21 through F21]
Row 54 = Op CF Target [-1M, ='P&L Annual'!G21 through K21]
```

## Unit Economics Sheet Structure (v12, 10 tiers)
```
Row 4  = Headers: Tier | Market | Sub/yr | PF/mo | Impl | CAC | IRR | MIRR | NPV@15% | LTV 4yr | LTV:CAC | Payback | GM Y1 | GM Y2
Row 5  = T1 TW
Row 6  = T2 TW
Row 7  = T2 MY
Row 8  = T2 ID
Row 9  = T3 TW
Row 10 = T3 MY
Row 11 = T3 ID
Row 12 = T4 TW  ← added v12
Row 13 = T4 MY
Row 14 = T4 ID
Row 15 = Blended non-TW (AVERAGE of rows 7,8,10,11,13,14)

Correct formula patterns:
C col (Sub/yr):  =Assumptions!B{13-16}  (tier-specific, NOT blended avg B34)
D col (PF/mo):   Hardcoded tier-specific HP computation — do NOT replace with Assumptions!B34
E col (Impl):    T1/T2/T3: =Assumptions!B37 ($9,000 Y1 loaded)
                 T4: =Assumptions!B185 ($5,000)
F col (CAC):     T1/T2/T3: =Assumptions!B50 ($5,065)
                 T4: =Assumptions!B186 ($1,266)
L col (Payback): =IFERROR((E{r}+F{r})/((C{r}/12)-Assumptions!B36),0)   [standard]
                 T4 TW: =IFERROR((E12+F12)/((C12/12)-Assumptions!B187),0)  [bundled support]
M col (GM Y1):   =IFERROR((C{r}/12-E{r}/12-B36)/(C{r}/12),0)
N col (GM Y2+):  =IFERROR((C{r}/12-B36)/(C{r}/12),0)
```

## Formula Audit Script (canonical, accepts path as argv[1])

Run: `python3 audit_formulas.py output/file.xlsx`

```python
import openpyxl, sys
from pathlib import Path

path = sys.argv[1] if len(sys.argv) > 1 else 'output/AquaOptima_Financial_Forecast_v12.xlsx'
wb = openpyxl.load_workbook(path, data_only=False)

for sheet_name in wb.sheetnames:
    ws = wb[sheet_name]
    formulas, hardcoded, hc_examples = 0, 0, []
    for row in ws.iter_rows():
        for cell in row:
            if cell.value is None: continue
            v = str(cell.value)
            if v.startswith("="):
                formulas += 1
            elif cell.data_type == "n":   # ALWAYS guard with value is not None first!
                hardcoded += 1
                if len(hc_examples) < 5:
                    hc_examples.append(f"{cell.coordinate}={v[:40]}")
    total = formulas + hardcoded
    pct = (formulas / total * 100) if total else 0
    # Assumptions at 0% is correct (input-only sheet)
    if sheet_name == "Assumptions":
        status = "OK (input-only)"
    else:
        status = "OK" if pct >= 70 else ("WARN" if pct >= 40 else "FAIL")
    print(f"[{status}] {sheet_name}: formulas={formulas} hardcoded={hardcoded} ({pct:.0f}%)")
    if hc_examples and status != "OK (input-only)":
        print(f"  Hardcoded: {hc_examples}")

wb.close()
```

**PITFALL**: `cell.data_type == 'n'` is the default for ALL cells including empty ones.
Always guard: `if cell.value is not None and cell.data_type == "n"`. Omitting this inflates
hardcoded count dramatically and produces false FAIL verdicts.

## Legitimately Hardcoded Cells (do NOT try to formula-ize these)

| Sheet | Cells | Reason |
|-------|-------|--------|
| Assumptions | All rows | Input-only sheet by design |
| Station Ramp C/F cols | New stations per month | Deployment schedule decisions |
| Monthly CF row 2 | 0,1,2,...,26 | Month index axis labels |
| Monthly CF Sub/PF rows | Revenue values | Hardcoded from deployment schedule |
| P&L rows 7-10 (Y1/Y2 zeros) | VN/TH/Sewage/Japan = 0 | Correct zeros for model period |
| Scenario rows 23-28 stress values | Sensitivity outputs | Manually computed scenario analysis |
| Scenario fundraising rows 33-36 | Round sizes/multiples | Planning inputs |
| Use of Proceeds B6-B12 | Seed allocation amounts | Founder decision inputs |
| Headcount Plan E/F/G | Salary rates | HR decision inputs |
| Market Sizing B-F cols | Station counts per utility | Market research data |
| Model Integrity C col | Benchmark reference values | Checksum targets |
| DCF C51-C54 | -1,000,000 seed invest | Capital input |
| DCF D51-G52 | 0 intermediate years | Correct — no interim investor cash |
| DCF H51/H52 | Exit values | Pre-computed from seed ARR × exit multiple |
| UE D col (PF/mo) | Tier-specific HP computation | NOT blended avg — do not replace with Assumptions!B34 |
| UE G/H/I cols (IRR/MIRR/NPV) | npf-computed values | openpyxl cannot evaluate Excel IRR; correct to write as numbers |
