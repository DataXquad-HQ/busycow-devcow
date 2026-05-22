# AquaOptima Financial Forecast — Sheet Structure Reference (v10)

Last verified: v10 (May 2026). Update when sheet structure changes.

---

## Workbook: 13 tabs

| # | Sheet Name | Tab Color | Formula Target | Notes |
|---|-----------|-----------|---------------|-------|
| 1 | Cover | green #00B050 | ≥70% | KPI cells pull from P&L, DCF, Station Ramp |
| 2 | Assumptions | blue #0070C0 | 0% (input-only) | Named ranges throughout |
| 3 | Market Sizing | dark blue #1565C0 | ≥65% | TAM/SAM/SOM, 4-phase structure |
| 4 | Station Ramp | — | ≥60% | Monthly Mo0-Mo26 + Y3-Y5 annual |
| 5 | Monthly CF | red #FF0000 | ≥80% | MASTER DRIVER — all tabs pull from here |
| 6 | P&L Annual | — | ≥75% | 5-year: Y1/Y2 from Monthly CF, Y3-Y5 from Assumptions |
| 7 | DCF & Valuation | — | ≥65% | WACC, FCFF, IRR/MIRR/NPV |
| 8 | Unit Economics | orange #FF6600 | ≥70% | 9 tier×market combos |
| 9 | Scenario & Sensitivity | — | ≥55% | 6 stress scenarios + fundraising timeline |
| 10 | Use of Proceeds | — | ≥55% | Seed $1M allocation |
| 11 | Headcount Plan | — | ≥50% | Per-person + phase summary |
| 12 | Impact | — | ≥85% | SDG 6, 7, 13, 11 — do not touch |
| 13 | Model Integrity | orange #FF6600 | ≥90% | Checksum tab — 20 live cross-tab checks |

---

## Monthly CF Column Mapping

Model period: Oct 2026 (Mo0) → Dec 2028 (Mo26) = 27 months in cols B:AB

| Column | Month Index | Calendar Month |
|--------|-------------|---------------|
| B | Mo0 | Oct 2026 |
| C | Mo1 | Nov 2026 |
| D | Mo2 | Dec 2026 |
| E | Mo3 | Jan 2027 ← Y1 start |
| ... | ... | ... |
| P | Mo14 | Dec 2027 ← Y1 end |
| Q | Mo15 | Jan 2028 ← Y2 start |
| ... | ... | ... |
| AB | Mo26 | Dec 2028 ← Y2 end |

**P&L Annual formulas:**
- Y1 Base (Jan-Dec 2027) = `SUM('Monthly CF'!E{row}:P{row})`
- Y2 Base (Jan-Dec 2028) = `SUM('Monthly CF'!Q{row}:AB{row})`
- Y1 Target = same ranges but Target case rows (rows 41-59 in Monthly CF)
- Y2 Target = same ranges but Target case rows

---

## Monthly CF Row Structure

| Row | Label |
|-----|-------|
| 1 | Line Item header |
| 2 | Month Index |
| 4 | BASE CASE header |
| 5 | Subscription Revenue Earned |
| 6 | Performance Fee Earned |
| 7 | Grants |
| 8 | TOTAL REVENUE EARNED |
| 9 | Subscription Cash Received |
| 10 | PF Cash Received |
| 11 | TOTAL CASH RECEIVED |
| 12 | AR Balance |
| 14 | COGS & GROSS PROFIT header |
| 15 | Impl COGS (Ext $3k/sta) |
| 16 | Support COGS ($300/sta/mo) |
| 17 | TOTAL COGS |
| 18 | Gross Profit Earned |
| 19 | Gross Margin % |
| 21 | HEADCOUNT header |
| 22 | Founders (4) |
| 23 | TW PM + PE |
| 24 | BD Director + AI Eng |
| 25 | MY Team (2) |
| 26 | ID Team (3) |
| 27 | Platform Engineer |
| 28 | TOTAL HEADCOUNT |
| 30 | FIXED OPEX header |
| 31 | Fixed OpEx |
| 33 | BOTTOM LINE header |
| 34 | EBITDA |
| 35 | Net Cash Flow |
| 36 | Beginning Cash |
| 37 | Ending Cash Balance ← **Base end cash** |
| 40 | TARGET CASE header |
| 41 | Subscription Revenue Earned (Target) |
| 42 | Performance Fee Earned (Target) |
| 43 | Grants (Target) |
| 44 | TOTAL REVENUE EARNED (Target) |
| 45 | Subscription Cash Received (Target) |
| 46 | PF Cash Received (Target) |
| 47 | TOTAL CASH RECEIVED (Target) |
| 49 | Impl COGS (Target) |
| 50 | Support COGS (Target) |
| 51 | TOTAL COGS (Target) |
| 53 | TOTAL HEADCOUNT (=Base) |
| 54 | Fixed OpEx (=Base) |
| 56 | EBITDA (Target) |
| 57 | Net Cash Flow (Target) |
| 58 | Beginning Cash (Target) |
| 59 | Ending Cash Balance (Target) ← **Target end cash** |

**Critical cross-tab refs:**
- Base end cash: `='Monthly CF'!AB37`
- Target end cash: `='Monthly CF'!AB59`
- Base min cash: `=MIN('Monthly CF'!B37:AB37)`
- Target min cash: `=MIN('Monthly CF'!B59:AB59)`

---

## P&L Annual Cross-Tab Wiring

| P&L Row | Label | Source |
|---------|-------|--------|
| 5 | Subscription Revenue | Monthly CF rows 5/41 SUM |
| 6 | Performance Fee | Monthly CF rows 6/42 SUM |
| 11 | TOTAL REVENUE | =SUM(row5:row10) |
| 14 | COGS | Monthly CF rows 17/51 SUM |
| 15 | Gross Profit | =row11-row14 |
| 16 | Gross Margin % | =row15/row11 |
| 19 | OpEx (Headcount+Fixed) | Monthly CF rows 28/53 SUM |
| 21 | **EBITDA** | =row15-row19 ← **NOT row 19 itself** |
| 22 | EBITDA Margin % | =row21/row11 |
| 25 | YoY Revenue Growth | =(thisY-prevY)/prevY |
| 28 | Stations year-end | Station Ramp!E28 or Assumptions!B146-151 |
| 29 | Revenue per Station | =IF(B28>0, B11/B28, 0) |

**CRITICAL BUG PATTERN (Cover sheet):**
`Cover!B17` = "Y2 EBITDA" — must reference `='P&L Annual'!C21` (EBITDA row).
If it references `='P&L Annual'!C19` (OpEx row), both Base and Target show the SAME value
($890,913) because OpEx is the same in both scenarios. This is the "two identical values" bug.

**DCF FCFF rows also reference P&L EBITDA (row 21), NOT OpEx (row 19).**
`DCF!D15` through `DCF!H15` = `='P&L Annual'!B21` through `!F21`

---

## Assumptions Key Rows (v10, after row 19 deletion + TWD insert)

| Row | Label | Value |
|-----|-------|-------|
| 7 | Seed Raise | 1,000,000 |
| 13 | Tier 1 price | 30,000 |
| 14 | Tier 2 price | 20,000 |
| 15 | Tier 3 price | 10,000 |
| 16 | Tier 4 price | 5,000 |
| 17 | Blended Avg Base | 9,857 |
| 18 | Blended Avg Target | 9,650 |
| 34 | PF Avg/station/mo | 2,663 |
| 37 | Monthly Support COGS | 300 |
| 38 | Total Impl Y1 | 9,000 |
| 51 | CAC per Station | 5,065 |
| 53 | MYR per USD | 4.5 |
| 54 | IDR per USD | 15,500 |
| 55 | VND per USD | 25,000 |
| 56 | **TWD per USD** | **32.5** (inserted v10) |
| 57 | (was: HEADCOUNT header, now shifted) | — |
| 68 | Platform Engineer | **4,000** (was 10,000) |
| 74 | Founder pre-MRR salary | **20,000** (was 19,000) |
| 75 | Founder post-MRR salary | **32,000** (was 34,000) |
| 83 | EnterpriseSG grant | 296,000 |
| 84 | Malaysia Sandbox grant | **26,950** (was 38,500 — net of 30% partner) |
| 85 | Taiwan Digital+ grant | 77,500 |
| 86 | Grants Total | **400,450** |
| 103 | Risk-free Rate (DCF) | 0.08 |
| 104 | Debt Weight | 0 |
| 105 | Equity Required Return | 0.25 |
| 106 | Perpetual Growth g | 0.03 |
| 107 | DCF Base Year | 2026 |
| 112-114 | Sub Rev Y3-Y5 Base | 1.81M / 2.91M / 4.27M |
| 115-117 | PF Rev Y3-Y5 Base | 2.78M / 5.41M / 8.56M |
| 118-120 | COGS Y3-Y5 Base | 350K / 420K / 500K |
| 121-123 | OpEx Y3-Y5 Base | 1.1M / 1.3M / 1.5M |
| 125-127 | Sub Rev Y3-Y5 Target | 2.96M / 7.17M / 12.3M |
| 128-130 | PF Rev Y3-Y5 Target | 4.97M / 13.65M / 14.22M |
| 146-148 | Base Cum Stations Y3-Y5 | 160 / 250 / 350 |
| 149-151 | Target Cum Stations Y3-Y5 | 250 / 600 / 1000 |
| 159 | Avg Station Life | **4** yrs (was 3) |
| 161 | MIRR Reinvest rate | 0.25 |
| 162 | MIRR Finance rate | 0.10 |

---

## Model Integrity Tab — 20 Check Rows (v10)

Checks in rows 3-22, overall health formula in row 24.
Status column E uses `=IF(...)` returning "✅ OK" or "❌ MISMATCH/FAIL".
Overall: `=COUNTIF(E3:E22,"✅ *")&" / 20 checks passing"`

Key checks:
1. Cover Y2 EBITDA Base = P&L!C21 (≠ OpEx)
2. Cover Y2 EBITDA Target = P&L!H21
3. Base ≠ Target EBITDA (confirms scenarios unique)
4. Portfolio IRR Base > 20% hurdle
5. MIRR ≤ IRR
6-11. Assumptions input values (salaries, station life, MY grant, TWD FX)
12-13. Monthly CF end cash > $500K
14. P&L C21 matches Cover B17 (cross-check)
15-16. Y5 revenue targets
17. DCF WACC ≈ 25%
18. Use of Proceeds sums to $1M
19. LTV:CAC Blended > 3x
20-21. Station Ramp seed-end counts (70 Base / 100 Target)

---

## Unit Economics: Remaining Work (v11)

IRR/MIRR/NPV columns (G, H, I) are still hardcoded numpy_financial outputs.
To wire as Excel formulas:
- Build cashflow helper arrays in rows below row 34 (cols B-F = yr0..yr4)
- `=IRR(helper_range)` — requires at least one sign change in cashflow
- `=MIRR(helper_range, Assumptions!B161, Assumptions!B162)`
- `=NPV(Assumptions!B160, yr1:yr4) + yr0`

Column J "LTV 3yr" label should be updated to "LTV 4yr" to match B159=4.
