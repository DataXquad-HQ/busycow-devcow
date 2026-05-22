---
name: crewai-excel-financial-model
description: "Build VC-grade Excel financial models via CrewAI + Claude Code. Agents study source files directly; Claude Code writes all openpyxl code. Covers planning, tier allocation, 5-year revenue modelling, and formula-first design."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [crewai, claude-code, excel, financial-model, openpyxl, vc, seed-round, saas]
    related_skills: [ai-native-dev-workflow, claude-code]
---

# CrewAI + Claude Code: Excel Financial Model

Build investor-grade Excel financial models using a CrewAI agent team where Claude Code does all the coding. Hermes stages files and monitors — never writes formulas or content.

## When to Use
- User asks for a financial forecast, VC pitch model, or Excel financial model
- Source materials exist (VC template, assumption docs, prior drafts) that Claude Code should study directly
- Output must be a real `.xlsx` with working cross-tab formulas, not a summary or report

---

## Pre-Flight: Planning Phase (Hermes + User, before crew launches)

**All of these must be locked before crew starts. Do not start crew during planning.**

### 1. Time Horizon
Match the VC template. Most VC templates show:
- Monthly detail: first 24–27 months (model period)
- Annual summary: 5 years (actuals + forecast)
- Never submit a 2-year model to a VC — minimum 5 years

### 2. Revenue Model Math (verify before crew)
Use `execute_code` to validate revenue targets:
```python
# For SaaS + Performance Fee model (e.g. AquaOptima):
PF_per_station_mo = 2663  # avg non-TW
sub_arr = sum(tier_price * station_count for each tier)
pf_arr = PF_per_station_mo * 12 * non_tw_stations * pf_active_pct
total = sub_arr + pf_arr
# Verify against user's stated Y5 target (e.g. $20-30M)
```

### 3. Station/Unit Count Allocation by Tier
When the model has pricing tiers:
- Work backwards from the ARR target to derive tier mix
- Verify both Base and Target case hit their stated ARR (e.g. $690k and $965k)
- Document TW / MY / ID / VN / TH splits explicitly

### 4. Headcount vs Revenue per Employee
```python
for year, (rev, hc) in zip(years, rev_hc_pairs):
    rev_per_emp = rev / hc
    # Target: $500k–$800k per employee at maturity (Y4+)
    # Y1-Y3 will be below — this is normal investment phase
```

### 5. Fundraising Trigger Gates
- Seed → Series A: triggered by milestone (e.g. 100 stations live), not calendar
- Series A → Series B: triggered by ARR threshold (e.g. $15M ARR) or station count (600)
- Always state timing as "Q1 YYYY if [milestone]" not a fixed date

### 6. Major Assumption Checklist
Always confirm these 10 before building:
1. Churn rate (SaaS infra: typically <1%/mo)
2. License fee for partner/OEM markets (Japan, EU, US)
3. New product line pricing premium vs core (typically +40–60%)
4. FX assumption (all USD, or with FX table)
5. Dilution per round (Seed ~25%, Series A ~20%, Series B ~15%)
6. Use of proceeds per round (%)
7. Gross margin target by year
8. Which new markets are base case vs upside only
9. New product COGS premium vs core
10. Performance fee eligibility rules (market, timing, duration)

---

## Pre-Crew Research: delegate_task Before Crew Starts

When a task requires real-world market data (TAM, utility names, station counts, regulation),
**do deep research BEFORE launching CrewAI** and save results as a source file. This keeps
agents focused on synthesis, not web browsing (which they can't do reliably inside a crew).

### Pattern:
```python
# Step 1 (Hermes): parallel research via delegate_task
results = delegate_task(tasks=[
    {
        "goal": "Research water treatment market sizes for TW/MY/ID/VN/TH/PH/SG/UAE/Oman/SA/JP...",
        "toolsets": ["web"]
    },
    {
        "goal": "Research pumping station counts and smart water IoT market in SEA/ME...",
        "toolsets": ["web"]
    }
])

# Step 2 (Hermes): compile into source_materials/market_research_v2.md
# Structure: per-market blocks with TAM, smart water subsegment, key utilities (named),
# station counts, govt plans, AquaOptima named SOM accounts

# Step 3: write fix instructions to output/fix_vN_to_vN+1.md

# Step 4: crew reads both files — Agent 1 synthesises, Agent 2 writes Claude Code prompt
```

### Why this works better than giving agents web tools:
- Parallel research completes faster (2 subagents concurrently)
- Research output is curated into a structured file → Agent 1 reads once, no repeated searches
- Agents focus on Excel architecture, not raw research
- Research is preserved as `source_materials/` for future crew re-runs

### When to use:
- Any task requiring current market data, regulatory context, or competitor analysis
- Sheet content that must cite authoritative figures (TAM, CAGR, utility names)
- When user says "do deep research" before updating a tab

## Source File Staging (mandatory)

Before crew launches, Hermes downloads and stages all source materials:
```python
SOURCE_DIR = PROJECT_DIR / "source_materials"
# Contents:
# - VC_Financial_Forecast_Template.xlsx  (VC's own template — study formulas)
# - Company_vN_Reference.xlsx            (prior draft if exists)
# - Model_Assumptions.txt                (full spec text)
# - Market_Sizing.txt                    (TAM/SAM/SOM)
```

**Agents read these files directly via tools. Hermes never summarizes them.**

Download pattern for Feishu files: see `references/crewai-tool-design-pitfalls.md`.

---

## Crew Architecture (3 agents, validated)

```python
# Agent 1 — Financial Model Analyst
model_analyst = Agent(
    role="Financial Model Analyst",
    goal="Study VC template + all source files. Extract exact formula patterns, "
         "sheet structure, cross-tab links. Produce blueprint as Final Answer.",
    tools=[InspectExcelSheets(), ReadTextFile()],
    max_iter=6,
    llm="anthropic/claude-sonnet-4-6",
)

# Agent 2 — Excel Builder (ONE tool only)
excel_builder = Agent(
    role="Excel Build & Prompt Engineer",
    goal="Construct complete Claude Code prompt from blueprint. Invoke Claude Code once.",
    tools=[InvokeClaudeCode()],   # ONLY tool — no WriteFile, no ReadFile
    max_iter=4,
    llm="anthropic/claude-sonnet-4-6",
)

# Agent 3 — QA
qa_agent = Agent(
    role="QA Validator",
    tools=[VerifyExcel(), ReadTextFile()],
    max_iter=3,
    llm="anthropic/claude-sonnet-4-6",
)

crew = Crew(
    agents=[model_analyst, excel_builder, qa_agent],
    tasks=[task_study, task_build, task_qa],
    process=Process.sequential,
    verbose=True,
)
```

### Definitive CrewAI Architecture (v6 validated)

**CrewAI 1.14.4 drops ANY large string (10k+ chars) passed as a tool argument.**
This affects ALL tools regardless of signature — single-arg, multi-arg, named, positional.
No tool-based approach to passing a prompt works reliably.

**The only working pattern uses `Task.output_file`:**

```python
# Agent 1 (Analyst) — reads source files, blueprint saved by CrewAI
task_study = Task(
    description="Study all 4 source files...",
    expected_output="Complete 10-sheet blueprint with explicit formula strings...",
    agent=model_analyst,          # tools: [InspectExcelSheets(), ReadTextFile()]
    output_file=BLUEPRINT_FILE,   # CrewAI saves Final Answer here automatically
)

# Agent 2 (Prompt Engineer) — NO tools, just writes a Final Answer
task_prompt = Task(
    description=f"Read {BLUEPRINT_FILE} and {MASTER_PLAN_FILE}, write full Claude Code prompt...",
    expected_output="Full Claude Code prompt starting with 'You are an expert...'",
    agent=prompt_engineer,        # tools: [ReadTextFile()]  ← only read, no write tool
    context=[task_study],
    output_file=PROMPT_FILE,      # CrewAI saves Final Answer (the prompt) to this file
)

# Agent 3 (Builder) — ONE tool, reads file, fires Claude Code
task_build = Task(
    description=f"Prompt is at {PROMPT_FILE}. Call execute_prompt_file with 'execute'.",
    agent=excel_builder,          # tools: [ExecutePromptFile()]
    context=[task_prompt],
)

# Agent 4 (QA) — verifies output
task_qa = Task(agent=qa_agent, tools=[VerifyExcel()], context=[task_build])

class ExecutePromptFile(BaseTool):
    def _run(self, action: str = "execute") -> str:
        prompt = Path(PROMPT_FILE).read_text()
        cmd = ["claude", "-p", prompt, "--dangerously-skip-permissions", "--max-turns", "60"]
        result = subprocess.run(cmd, ...)
        return f"exit {result.returncode}: {result.stdout[-2000:]}"
```

Why `Task.output_file` works: CrewAI writes the agent's Final Answer text directly to
disk — it never goes through Pydantic tool validation. No serialisation limit applies.

### CRITICAL: `Task.output_file` path must be relative, not absolute

CrewAI 1.14.4 silently strips the leading `/` from absolute paths:
```python
Task(output_file="/home/.../output/prompt.md")  # stored as "home/.../output/prompt.md"
# File saved at: <CWD>/home/.../output/prompt.md  ← WRONG
```

**Always use paths relative to the project CWD:**
```python
# ✅ Run crew from: cd ~/projects/aquaoptima-forecast && python3 crew_forecast.py
task_study  = Task(..., output_file="output/analyst_blueprint.md")
task_prompt = Task(..., output_file="output/claude_code_prompt_v7.md")
# These save correctly to ~/projects/aquaoptima-forecast/output/
```

Pre-flight verification:
```python
from crewai import Task
t = Task(description='x', expected_output='x', output_file='output/test.md')
assert t.output_file == 'output/test.md'  # no slash stripping on relative paths
```

### v9 Crew — First FULLY Clean Run (17 May 2026, 0 tool errors)
The 4-agent `Task.output_file` + relative path design reached 0 tool errors in v9.
All 4 agents completed: Analyst (blueprint 11KB) → Prompt Engineer (prompt 9.2KB) →
Builder (Claude Code wrote `build_forecast_v5.py`) → QA (PARTIAL: 10/11 sheets).
The missing sheet (Headcount Plan) was a Claude Code generation gap, not a crew bug.
Fix: always include `ws_hc = wb.create_sheet("Headcount Plan")` and a full data block
in the Claude Code prompt — a description alone is not enough; Claude Code may skip it
when it hits max-turns pressure.

### v8 Crew — First Technically Correct Architecture Run (17 May 2026)
The 4-agent `Task.output_file` + relative path design was first validated in v8:
- Agent 1 (Analyst): ✅ saved `output/analyst_blueprint.md` (9.1KB)
- Agent 2 (Prompt Engineer): ✅ saved `output/claude_code_prompt_v7.md` (11KB, 202 lines)
- Agent 3 (Builder): ✅ called `execute_prompt_file("execute")` — Claude Code wrote `build_forecast_v2.py` (80KB)
- Agent 4 (QA): ✅ ran correctly (reported FAIL due to Bug 9 / exit code 1 masking success)
- 0 tool errors across all agents

The 11KB prompt from the Prompt Engineer was slightly too short (missing some monthly data rows).
Claude Code still completed the build but hit max-turns during final verification → exit 1.
Check for `build_forecast_vN.py` output regardless of exit code (see Bug 9 in pitfalls ref).

### Fast-path: 2-agent crew for re-runs
If Agent 1's blueprint and the Claude Code prompt are already on disk from a prior run,
skip Agents 1+2 entirely. Run only Builder + QA:
```python
crew = Crew(agents=[excel_builder, qa_agent], tasks=[task_build, task_qa], ...)
```

### Watch for: `anthropic.BadRequestError: assistant prefill not supported`
Fires when `max_iter` is exceeded and CrewAI error recovery tries assistant-prefill.
`claude-sonnet-4-6` rejects this with HTTP 400.
Fix: keep `max_iter` tight. With file-based prompt, Builder needs 1 tool call → `max_iter=3`.

---

## The Claude Code Prompt (what Builder passes to invoke_claude_code)

The prompt must be entirely self-contained. Claude Code has no prior context. Structure:

```
SECTION 1 — OBJECTIVE
"You are an expert Python/openpyxl developer. Read source files first:
  - VC template: {VC_TEMPLATE}   ← study formula patterns
  - Prior draft: {AQUA_V5_REF}   ← study sheet structure
  - Assumptions: {AQUA_ASSUMPTIONS}
  - Market data: {AQUA_MARKET}
Output: {EXCEL_OUT}"

SECTION 2 — SHEET STRUCTURE (N sheets, exact names)
List every sheet with column headers and row layout.

SECTION 3 — ALL MONTHLY ROWS (hardcode every single row)
Do NOT say "fill in monthly data". Write every row explicitly:
  Oct 2026: New=0, Cum=1, SubRev=833, Grant=0, HC=20000, EBITDA=-27967, CumCash=972033
  Nov 2026: New=2, Cum=3, SubRev=5000, ...
  [all 27 rows]

SECTION 4 — FORMULA REQUIREMENTS (mandatory checklist)
EVERY calculated cell must be a formula — no hardcoded values in computed cells.
Required formula types:
  1. Cross-tab: =Monthly_CF!D15 (P&L pulls from CF sheet)
  2. Running totals: =SUM(B5:N5) (quarterly → annual)
  3. Cumulative cash: =F26+E27 (prior balance + EBITDA)
  4. COGS: =New_stations*Assumptions!$B$impl_cost + Cum*Assumptions!$B$support
  5. PF revenue: =IF(month>=12, non_tw_stations*Assumptions!$B$pf_rate, 0)
  6. ARR: =Cum_stations * tier_price / 12
  7. WACC: =DCF!Rd*DCF!Wd + DCF!Rs*DCF!Ws
  8. DCF: =FCFF/(1+WACC)^(year-base_year)
  9. IRR: =IRR(cashflow_range)
  10. All inputs reference Assumptions sheet — no magic numbers in formulas

NO sheet is standalone — every sheet must link to at least one other.

SECTION 5 — VALIDATION TARGETS (exact numbers to verify)
Base end cash = $710,341. Target end cash = $686,666. etc.

SECTION 6 — EXECUTION
Write build_forecast.py → run python3 build_forecast.py
Fix errors and re-run until file exists at {EXCEL_OUT}.
Print "SUCCESS: File created at {EXCEL_OUT}" when done.
```

---

## Excel Sheet Structure (VC template style)

Match the VC template's 3-layer architecture:

| Layer | Sheet | Role |
|-------|-------|------|
| **Master driver** | `Monthly CF` | Monthly columns, all detail rows. Every other sheet pulls from here. |
| **Summary** | `P&L Annual` | `=SUM(MonthlyC F!AB5:AE5)` — quarterly blocks into annual totals |
| **Valuation** | `DCF` | WACC = `=Rd*Wd+Rs*Ws`, DCF = `=FCFF/(1+WACC)^(yr-base)` |

Standard sheet set (9–10 tabs):
1. Cover
2. Assumptions (light blue input cells, named ranges)
3. Station Ramp (monthly Mo0–Mo26, then annual Y3–Y5, Base + Target + Tier×Market)
4. Monthly CF (master driver, 27 month columns)
5. P&L Annual (pulls from Monthly CF via `=SUM()` and `=CF!` references, 5 years)
6. DCF & Valuation (WACC, FCFF, perpetual value, IRR/MIRR/NPV)
7. Unit Economics (tier×market matrix, LTV:CAC, payback, IRR per tier)
8. Scenario & Sensitivity (Base vs Target + stress tests)
9. Use of Proceeds (waterfall + pie chart)

---

## Formatting Conventions (from VC template study)

```python
# Header rows
header_fill = PatternFill("solid", fgColor="1F4E79")  # dark blue
header_font = Font(bold=True, color="FFFFFF")

# Input cells (Assumptions sheet)
input_fill = PatternFill("solid", fgColor="BDD7EE")   # light blue

# Positive EBITDA
pos_fill = PatternFill("solid", fgColor="E2EFDA")     # green

# Negative EBITDA
neg_fill = PatternFill("solid", fgColor="FFDDC1")     # light red

# Tab colors
ws_cover.sheet_properties.tabColor = "00B050"        # green
ws_cashflow.sheet_properties.tabColor = "FF0000"     # red
ws_assumptions.sheet_properties.tabColor = "0070C0"  # blue
ws_unit_econ.sheet_properties.tabColor = "FF6600"    # orange

# Number formats
usd_fmt = '$#,##0'
pct_fmt = '0.0%'
```

---

## QA Verification

```python
class VerifyExcel(BaseTool):
    def _run(self, _: str = "") -> str:
        import openpyxl
        p = Path(EXCEL_OUT)
        if not p.exists(): return f"FAIL: not found at {EXCEL_OUT}"
        wb = openpyxl.load_workbook(str(p), data_only=False)
        sheets = wb.sheetnames
        detail = [f"  {sn}: {wb[sn].max_row}r × {wb[sn].max_column}c" for sn in sheets]
        wb.close()
        return f"File: {EXCEL_OUT} ({p.stat().st_size/1024:.1f} KB)\n" + "\n".join(detail)
```

Spot-check cross-tab links are real (not just values) by loading with `data_only=False` and checking cells start with `=`.

### Standalone Formula Audit Script (save as `audit_formulas.py` in project root)

Save this as a standalone script — run it anytime to get per-sheet formula coverage.
**Reusable script:** `scripts/audit_formulas.py` (accepts path as argv[1], marks Assumptions sheet as INPUT not FAIL). Run: `python3 ~/.hermes/skills/autonomous-ai-agents/crewai-excel-financial-model/scripts/audit_formulas.py output/file.xlsx`

```python
import openpyxl
from pathlib import Path

EXCEL_PATH = "/path/to/output.xlsx"  # update per project

wb = openpyxl.load_workbook(EXCEL_PATH, data_only=False)

for sheet_name in wb.sheetnames:
    ws = wb[sheet_name]
    formulas = 0
    hardcoded = 0
    hardcoded_examples = []

    for row in ws.iter_rows():
        for cell in row:
            if cell.value is None:
                continue
            v = str(cell.value)
            if v.startswith("="):
                formulas += 1
            elif cell.data_type == "n":
                hardcoded += 1
                if len(hardcoded_examples) < 5:
                    hardcoded_examples.append(f"{cell.coordinate}={v[:40]}")

    total = formulas + hardcoded
    pct = (formulas / total * 100) if total > 0 else 0
    status = "OK" if pct >= 70 else ("WARN" if pct >= 40 else "FAIL")
    print(f"[{status}] {sheet_name}: formulas={formulas} hardcoded={hardcoded} ({pct:.0f}%)")
    if hardcoded_examples:
        print(f"  Hardcoded samples: {hardcoded_examples}")

wb.close()
```

Run to get a sheet-by-sheet pass/warn/fail verdict before presenting to the user.

### Minimum Formula Coverage Targets per Sheet Type

| Sheet | Target | Notes |
|-------|--------|-------|
| Cover | ≥ 70% | KPI cells must reference live calc sheets |
| Assumptions | 0% OK | This IS the input sheet — all hardcoded is correct |
| Station Ramp | ≥ 60% | Cumulative counts = running SUM; raw new-station inputs OK hardcoded |
| Monthly CF | ≥ 80% | Master driver — should already be formula-heavy |
| P&L Annual | ≥ 75% | All revenue/cost/EBITDA must be SUM of Monthly CF columns |
| DCF & Valuation | ≥ 65% | WACC, NPV, IRR, terminal value all must be formulas |
| Unit Economics | ≥ 80% | LTV, CAC, LTV:CAC, payback, IRR — all must be formulas |
| Scenario & Sensitivity | ≥ 60% | Scenario outputs reference live cells; sensitivity rows are formulas |
| Use of Proceeds | ≥ 65% | Allocations = seed_total × pct%; SUM check row mandatory |
| Market Sizing | ≥ 65% | Totals = SUM; penetration % and headroom reference Station Ramp |

See `references/formula-audit-findings.md` for full per-sheet audit results, reusable audit script,
and lessons on which hardcoded values are legitimate vs should be formulas.
**Updated May 2026**: includes v10/v11 coverage numbers, complete Assumptions row map (post row-insert/delete),
DCF cell map, Monthly CF row addresses, P&L column layout, and legitimately-hardcoded cells reference table.

See `references/aquaoptima-v6-formula-audit.md` for v6 ground-truth coverage numbers (per-tab), confirmed cell-level bugs (Cover Y2 EBITDA wrong row, MIRR hardcoded, P&L/UE 0%), exact P&L↔Monthly CF column mapping, DCF cashflow ranges, and Assumptions input corrections for v10.

---

## AR Timing: Accrual vs Cash (mandatory for investor models)

VC-grade models need separate P&L (accrual) and Cashflow (cash received) columns:

| Revenue type | Invoice | Cash received | Lag |
|---|---|---|---|
| Subscription | Monthly, service month | Invoice + 75 days avg (60–90 day range) | ~2.5 months |
| Performance Fee | Contract anniversary (Mo12×N) | Invoice + 60 days | ~14 months after earned |

```
# Example: PF earned Oct2027–Sep2028 → invoiced Oct2028 → cash Dec2028
# This means PF earned in Y2 of contract but cash arrives in Y3
# Impact on end-cash: sub AR balance = ~2.5mo × monthly_sub_rev
```

Monthly CF sheet must have these separate rows:
- Sub Revenue Earned (accrual → P&L)
- Sub Cash Received (=Sub_Earned offset -3 months via INDEX/OFFSET)
- PF Revenue Earned (accrual → P&L)
- PF Cash Received (=prior-year PF, same month +60 days = 14-month lag)
- AR Balance (=cumulative earned − cumulative received)
- EBITDA (uses Earned rows)
- Net Cash Flow (uses Cash Received rows)
- Ending Cash Balance (uses Net Cash Flow)

---

## numpy-financial Setup

Always install into the active project venv before crew launches:
```bash
/path/to/venv/bin/pip3 install numpy-financial
# Verify:
python3 -c "import numpy_financial as npf; print(npf.irr([-1e6,300e3,400e3,500e3]))"
```

The build_forecast.py script uses `npf.irr()`, `npf.mirr()`, `npf.npv()` to compute values, then writes them as hardcoded numbers OR as `=IRR(range)` formula strings into openpyxl cells.

### ⚠️ numpy_financial API: mirr() takes POSITIONAL args only (no keyword args)

```python
# WRONG — TypeError: mirr() got an unexpected keyword argument 'reinvestment_rate'
npf.mirr(cf, finance_rate=0.25, reinvestment_rate=0.10)

# CORRECT — positional only
npf.mirr(cf, 0.25, 0.10)   # (cashflows, finance_rate, reinvest_rate)
```

**Assumptions sheet as single source of truth — named ranges are the contract:**
Every formula in every other sheet should reference Assumptions via named ranges, not direct cell refs like `=Assumptions!B36`. Named ranges provide a stable API even if the Assumptions layout changes. BUT — named ranges only stay correct if you never insert/delete rows in Assumptions without running the scan-by-label correction. The tradeoff: named ranges are fragile under row operations; direct cell refs are fragile under label changes. Choose named ranges and protect them with the scan-fix pattern above.

Unit Economics cashflow array pattern (station_life=4yr as of v11):
```python
import numpy_financial as npf

IMPL       = 9000    # Assumptions!B38
CAC        = 5065    # Assumptions!B51
SUPPORT_YR = 300*12  # Assumptions!B37 * 12
DISC_RATE  = 0.15    # Assumptions!B160
FIN_RATE   = 0.25    # Assumptions!B161
REINV_RATE = 0.10    # Assumptions!B162

# Per-station, 4-year horizon, with channel factor
def compute_ue(sub_yr, pf_mo, ch_y1, ch_y2):
    rev_y1  = (sub_yr + pf_mo * 12) * ch_y1
    rev_y24 = (sub_yr + pf_mo * 12) * ch_y2
    cf = [-(IMPL + CAC), rev_y1 - SUPPORT_YR, rev_y24 - SUPPORT_YR,
          rev_y24 - SUPPORT_YR, rev_y24 - SUPPORT_YR]
    return {
        'irr':  npf.irr(cf),
        'mirr': npf.mirr(cf, FIN_RATE, REINV_RATE),   # positional!
        'npv':  npf.npv(DISC_RATE, cf[1:]) + cf[0],
    }

# TW tiers: ch_y1=ch_y2=1.0  (Assumptions!B88 direct)
# MY/ID Y1: ch_y1=0.70 (B89),  Y2+: ch_y2=0.63 (B90)
```

### T3/T4 tier economics — corrected v13 (all tiers viable)

The v11 negative IRRs were caused by a bug: `SUPPORT_YR = 8892` (wrong back-derivation) instead of `$300/mo × 12 = $3,600/yr`. After fixing that bug AND applying business-logic overrides confirmed by founders:

| Tier | Market | IRR | MIRR | Payback | Notes |
|------|--------|-----|------|---------|-------|
| T3 TW | TW | 29% | 21% | 26.4mo | Thin but above 25% hurdle. Viable when bundled with T2. |
| T4 TW | TW | 36% | 24% | 23.5mo | Support halved to $150/mo (bundled to T3/T2 hub) |
| T4 MY | MY | 130% | 56% | 8.4mo | Per-district CAC ÷4 avg stations |
| T4 ID | ID | 81% | 41% | 12.3mo | Per-district CAC ÷4 avg stations |

**T4 overrides confirmed by founders:**
- Impl cost: $9K → **$5K** (simpler install, less hardware)
- CAC: $5,065 → **$1,266** (per-district sale ÷ avg 4 stations — one sales call covers the district)
- T4 TW support: $300/mo → **$150/mo** (bundled to T3/T2 hub, no independent support needed)
- TW channel factor: **1.0** (no deduction — Taiwan is always direct, confirmed)

**Detection heuristic for support cost bug**: If Y2 EBITDA appears as -$6-8M on a 69-station model, check `Support_Mo` named range immediately. The tell is support COGS in Monthly CF being `cum_stations × $9,000` instead of `× $300`.

---

## Channel Economics in the Model (mandatory for channel-sales models)

When the model has direct + channel markets, wire channel economics through Assumptions
so all revenue formulas reference named ranges — never hardcode 0.70 or 0.63 in the CF sheet.

```python
# Assumptions sheet additions
channel_rows = [
    ("CHANNEL ECONOMICS", None, None, "BLOCK HEADER"),
    ("TW Net Factor (direct)",       1.00, "ao_tw_net",    "Taiwan = 100% direct"),
    ("MY/ID Net Factor Year 1",      0.70, "ao_ch_y1",     "Partner 30%, founder-led = no commission"),
    ("MY/ID Net Factor Year 2+",     0.63, "ao_ch_y2",     "Partner 30% + 7% commission on net"),
    ("Commission Trigger Month",       20, "ao_comm_mo",   "Mo20 = Jun 2028 when MRR >= $83k"),
    ("Channel Partner Margin",        0.30,"ao_ch_margin", "30% of list to partner"),
    ("Sales Commission Rate",         0.07,"ao_comm_rate", "7% of list (=10% of 70%)"),
]
# In Monthly CF sub revenue formula:
# TW stations:    =TW_cum * TW_tier_rate * ao_tw_net / 12
# MY/ID stations: =non_tw_cum * tier_rate * IF(mo>=ao_comm_mo, ao_ch_y2, ao_ch_y1) / 12
```

### P&L Presentation (Option C — recommended for B2B channel VCs)
```
Subscription Revenue (Net)      ← book this (post-channel-cut)
  Memo: List Price Reference     ← informational only, not in totals
  Memo: Channel Allocation (30%) ← shows where partner margin goes
Performance Fee Revenue (Net)   ← same channel factor as sub
  Memo: PF List Price            ← informational
```
Use `#F2F2F2` italic fill for memo rows so they visually recede from the P&L.

### Rev/Employee Metric for Channel Models
Always measure on LIST (gross) price — this is the SaaS industry standard.
Channel cost is a cost of revenue, not netted from the ARR headline.
State explicitly in Cover: "ARR metrics based on list price; P&L shows net revenue."

---

## Cap Table Handling in Financial Forecast

**Do NOT merge the cap table into the financial forecast Excel.**

Reasons:
- Audience separation: forecast → VCs/banks/grants; cap table → lead investor + lawyers only
- Merging exposes individual equity stakes to everyone who sees the financials
- Cap table is a living document (changes per SAFE, option grant) — keeping separate avoids stale data

**What to include in the financial forecast instead:**
```
Scenario & Sensitivity tab — Capital Roadmap Summary section:
  Seed:     $1.0M  @ $4M  pre-money = 20% dilution
  Series A: $4.0M  @ $16M pre-money = 20% dilution
  Series B: $15.0M @ $60M pre-money = 20% dilution
  Post-SerB founder pool: ~51% (excl. ESOP)
```

Cover tab note: "Full cap table available upon request — separate document"

---

## Adding a Market Sizing Tab (links to Ramp)

When model includes a Market Sizing tab:
- TAM / SAM / SOM table per market (TW / MY / ID / VN / TH)
- Section D: live formulas linking Market Sizing → Station Ramp:
  ```
  Penetration % = Station_Ramp!cum_stations / Market_Sizing!SOM_total
  Headroom      = Market_Sizing!SOM_total − Station_Ramp!cum_stations
  ```
- Add SAM funnel waterfall chart (TAM → SAM → SOM → Contracted)
- This makes the SOM credibility argument visual and formula-driven

### Investor-Grade Market Sizing Tab Structure (4-phase expansion)

For a VC seed deck with 5-year international expansion, the Market Sizing tab should be
structured in 4 phases matching the fundraising roadmap, NOT a flat country table.

```
Section 1: Global Smart Water Market Context (6 benchmark rows, grey fill)
  → Global Smart Water Mgmt, APAC Water, APAC Smart Water, SEA Smart Water,
    Global Water Quality Monitoring, Middle East Smart Water

Section 2: Phase 1 — Core Markets (seed round focus, green fill)
  → One country block per market: TAM, Smart Water subsegment, Key Utilities (named),
    Govt Plan, Addressable Stations, AquaOptima SOM Y1 with NAMED accounts and station counts

Section 3: Phase 2 — Growth Markets (Series A funded, yellow fill)
  → Entry year, key utilities, govt plan, AquaOptima target stations

Section 4: Phase 3 — International (Series B, orange fill)
  → Premium + license markets

Section 5: Sales Funnel Table
  → Per market: Total Stations | SAM % | Pipeline | Funnel Conv Rate | Contracted Y5
  → Conversion rates MUST reconcile with Revenue Model Base/Target station counts
  → Add note: "Conversion rates calibrated so Base Y5 = N stations, Target Y5 = M stations"
```

**SOM beachhead narrative (critical for VC credibility):**
For each Phase 1 market, name specific accounts rather than just country totals:
- MY: SAINS Negeri Sembilan (small, fast procurement = pilot), Air Selangor (flagship pipeline),
  Ranhill SAJ Johor (strategic = Singapore nexus story)
- ID: Central Java PDAM cluster / Semarang anchor (land-and-expand), BSD City / Sinarmas Land
  (private developer = faster cycle, no tender; Sinarmas Group 8+ similar townships = multiplier)

**Formatting conventions:**
```python
phase1_fill = PatternFill("solid", fgColor="E8F5E9")  # green
phase2_fill = PatternFill("solid", fgColor="FFF9C4")  # yellow
phase3_fill = PatternFill("solid", fgColor="FFF3E0")  # orange
header_fill = PatternFill("solid", fgColor="DBEEFF")  # light blue
global_fill = PatternFill("solid", fgColor="F5F5F5")  # grey
ws_market.sheet_properties.tabColor = "1565C0"       # dark blue
ws_market.freeze_panes = "A3"                         # freeze top 2 rows
```

### Station-Count-First Market Sizing Tab (T1/T2/T3/T4 as primary columns)

When the product has HP-tier pricing, the Market Sizing tab must lead with **station counts per tier** as the primary quantitative data — not just TAM/SAM/SOM dollar figures. VCs want to see the addressable unit count before the revenue math.

**Column structure (12 columns):**
```
A: Market / Utility name
B: T1 >3000HP stations
C: T2 1500-3000HP stations
D: T3 500-1500HP stations
E: T4 <500HP stations
F: Sewage T3 stations (eligible for +50% premium)
G: TOTAL stations
H: AquaOptima SOM Y1 (contracted)
I: AquaOptima SOM Y3 (contracted)
J: AquaOptima SOM Y5 (contracted)
K: Blended net Rev/Stn (after channel deduction)
L: Key accounts / notes (named utilities, procurement cycle estimate)
```

**One data row per named utility** (not one row per country):
```python
# Example rows for Malaysia:
["Air Selangor",         15, 80, 480, 145, 20, 720,  0, 50, 120, "$11,400", "FLAGSHIP — 700+ stations; 12-18mo cycle; Y2+ pipeline"]
["SAINS Negeri Sembilan", 2, 10,  50,  20,  5,  82, 15, 30,  40, "$8,400",  "✅ Y1 PILOT — fast 3-6mo procurement; state monopoly"]
["Ranhill SAJ (Johor)",   3, 20,  75,  25,  5, 123, 12, 30,  40, "$9,800",  "✅ Y1 PRIORITY — Johor-Singapore nexus"]
["MALAYSIA SUBTOTAL",    25,135, 815, 325, 48,1300, 27,130, 280, "$9,800",  "Base Y5=120 / Target Y5=280"]  # bold, FILL_TOTAL
```

**Seed round station mix table** at bottom — shows exact T1/T2/T3/T4 composition of the seed target:
```
Market | T1 | T2 | T3 | T4 | Sewage | Total | Sub ARR (net) | Notes
Taiwan (direct)    | 0 | 2 | 11 | 2 | 0 | 15 | $150,000  | TWC regional + Taipei
Malaysia (partner) | 1 | 2 | 20 | 4 | 0 | 27 | $183,400  | SAINS 15 + Ranhill SAJ 12
Indonesia (partner)| 1 | 1 | 22 | 4 | 0 | 28 | $189,000  | Central Java 18 + BSD City 10
SEED TOTAL         | 2 | 5 | 53 | 10| 0 | 70 | $522,400  | Annual contracted ARR at seed close
```

This table directly answers the VC question: "Of your 70 stations, what are they exactly?"

See `references/aquaoptima-market-sizing-data.md` for full 11-market research data
(TW/MY/ID/VN/TH/PH/SG/UAE/Oman/SA/Japan), authoritative citations with URLs, named utility
accounts with station counts, procurement cycle estimates, and SOM beachhead rationale.
**Updated May 2026 with v11 data source audit** — includes SPAN 292 WTPs, BPPSPAM 368 PDAMs,
JWWA 1,777 WTPs Japan, NWC 180+ KSA pump stations, PAEW 180+ Oman, etc.

---

## Feedback Triage: Evaluate Before Planning

When the user brings a list of review comments before a new model version, **do NOT action all items blindly**. Run a critical review first — the user's feedback is a starting point, not a mandate.

**Three-tier triage:**

| Tier | Label | Action |
|------|-------|--------|
| Clear bugs / logical errors / missing data | ✅ Fix | Always action |
| Valid concern but may not be a model error | 🤔 Investigate first | Check actual values in the file before deciding |
| Not worth changing / widening for optics | ❌ Reject | Explain reasoning; don't just comply |

**Common reject patterns in financial models:**
- "The gap between Base and Target is too small" → widening it artificially is bad modeling, not a fix
- "Working Capital might be insufficient" → needs burn analysis before flagging, not a guess
- "Station count should keep growing" → check if there's a cap in Assumptions before assuming it's wrong

**Common investigate patterns:**
- MIRR > IRR → check if it's a formula bug or an intentional reinvestment-rate choice
- FX rate gap → compare vs current spot first; only fix if unjustified
- Salary benchmarks → check what the model currently has before accepting external estimates

Always present the triage table to the user for confirmation before writing the plan. This saves crew cycles on items that don't need changing.

---

## Version Registry: Lark Base as Changelog DB

For multi-version artifacts (Excel models with v1→vN release history), maintain a **Lark Base Version Registry** rather than relying on memory or session search.

### Why
- Memory can't hold full version history
- Session search is lossy across many sessions
- Lark Base gives the user a live, shareable changelog they can open directly

### Table Schema (Version Log)

| Field | Type | Code | Notes |
|-------|------|------|-------|
| Version | Text | 1 | "v9", "v10" etc. |
| Status | Single Select | 3 | Draft / Released / Superseded |
| Release Date | DateTime | 5 | No `property` on creation |
| Feishu File Link | URL | 15 | Must use `{"link": "...", "text": "label"}` format |
| Major Changes | Text | 1 | New tabs, new features |
| Fixes Applied | Text | 1 | Bugs corrected |
| Formula Coverage | Text | 1 | Per-tab % snapshot e.g. "P&L:0%→75%" |
| Known Issues | Text | 1 | Open issues going into next version |
| Built By | Text | 1 | "CrewAI + Claude Code" / "Manual" |

### Workflow
1. On first version, create the Base via API (takes ~3s — much faster than UI)
2. Backfill prior versions from session history
3. On each new release, write a record immediately after QA passes
4. Include formula coverage snapshot from `audit_formulas.py` in the record
5. Share the Base with the user (`perm: "edit"`) so they can view/annotate

### AquaOptima Registry
- Base URL: `https://cjpg0xp67g6h.jp.larksuite.com/base/BdX2bhWnca901Ss9420jRDBzpxe`
- app_token: `BdX2bhWnca901Ss9420jRDBzpxe`
- table_id: `tblzUPZbJVh9aBq6`
- Current version: v9 (Released). Next = v10.

---

## Financial Model Feedback Review: Evaluate Before Acting

When the user provides a list of feedback items on the model, NEVER treat all items as
equally valid fixes. Apply a 3-tier triage before planning any version:

**Tier 1 — ✅ FIX: Clear errors or confirmed corrections**
- Formula/cell linkage bugs (wrong row ref, hardcoded where formula expected)
- Duplicate labels or missing formulas
- User-directed input changes (founder salary, grant amount, etc.)
- Missing data with a cited source (market counts, FX rates)

**Tier 2 — 🤔 INVESTIGATE: Valid concern, not necessarily a model error**
- Metrics that look wrong but may be intentional (MIRR > IRR — check reinvestment rate)
- Salary benchmarks that may already be in range (check current value first)
- FX gaps that may be intentional buffers (verify vs spot, only fix if >5% off)
- Narrative/presentation risks (grant dependency, cash level) — add notes, don't change numbers
- Tier classifications needing domain confirmation — flag as assumption

**Tier 3 — ❌ REJECT: Not worth changing**
- Scenario spread criticism without business logic justification
- "Working Capital may be insufficient" without burn analysis
- Subjective concerns that would require fabricating numbers to fix

**Output format for the review:**
Present tiers as a table with columns: # | Item | Reasoning | Action
Close with a count: "N Fix / M Investigate / P Reject"
Only proceed to planning after user confirms the triage.

## Lark Base as Version Registry (Financial Model Projects)

When a financial model goes through multiple versions (v1, v2, ... vN), create a Lark Base
to track versions rather than relying on memory or session search.

**Schema:** One table "Version Log" with fields:
- Version (Text, primary key style)
- Status (Single Select: Draft / Released / Superseded)
- Release Date (DateTime — create with no `property`, type=5)
- Feishu File Link (URL type=15 — value must be `{"link": "...", "text": "label"}` object, NOT plain string)
- Major Changes (Text)
- Fixes Applied (Text)
- Formula Coverage (Text — per-tab summary string)
- Known Issues (Text)
- Built By (Text)

**URL field pitfall:** `URLFieldConvFail (code 1254068)` if you pass a plain string.
Always use: `{"link": "https://...", "text": "v10.xlsx"}`

**Backfill pattern:** When creating the registry mid-project, reconstruct prior versions from
session history using `session_search`. Include the Feishu file link for the most recent
known version. Mark all prior versions as "Superseded".

**Auto-log on release:** After every successful build + upload, write a new record immediately.
Include formula coverage snapshot string, known issues, and file token URL.

**Memory entry:** Save `app_token` and `table_id` to memory so Hermes can log new versions
without re-discovering the Base each session.

## Approval Gate: Full Master Plan Before Launch

For complex multi-year models, the user must approve a written master plan before crew starts. Present the plan as a structured document with:
1. Company + raise context
2. Two scenarios (Base / Target) with station counts AND revenue by year
3. Station tier allocation table — verify ARR math before crew (tier_count × price = target ARR)
4. All confirmed assumptions (pricing, PF, COGS, headcount, opex, grants, FX)
5. New market / new product assumptions (pricing premium, model — license vs direct vs OEM)
6. Fundraising milestone table (trigger, timing, amount, dilution, use of funds)
7. Sensitivity scenarios (6 rows minimum)
8. Excel sheet structure (N tabs, tab colours, VC template mapping)
9. Formula contract (mandatory list)
10. Crew execution plan

Only launch crew after explicit "go" from user.

---

## Unit Economics for IoT/SaaS Station-Based Models

### Cashflow Array Pattern (station_life=4yr, channel-adjusted)
```python
import numpy_financial as npf

# For each tier×market combo:
invest  = impl + cac
sup_yr  = sup_mo * 12
rev_y1  = (sub_yr + pf_mo * 12) * channel_y1
rev_y24 = (sub_yr + pf_mo * 12) * channel_y2plus
net_y1  = rev_y1  - sup_yr
net_y24 = rev_y24 - sup_yr
cf = [-invest, net_y1, net_y24, net_y24, net_y24]  # 4-year life

irr  = npf.irr(cf)
mirr = npf.mirr(cf, finance_rate, reinvest_rate)   # positional only — no kwargs
npv  = npf.npv(disc_rate, cf[1:]) + cf[0]
```

**CRITICAL: `npf.mirr()` takes positional args, NOT keyword args.** Using
`npf.mirr(cf, finance_rate=0.25, reinvestment_rate=0.10)` raises TypeError.
Correct: `npf.mirr(cf, 0.25, 0.10)`.

### MIRR on 2-Point Investor CF = IRR (always)
If investor cashflow is `[-seed, 0, 0, 0, 0, terminal_exit]` (only 2 non-zero points),
then `MIRR == IRR` regardless of reinvest/finance rates. This is a mathematical identity.
**Fix:** Wire Portfolio MIRR to the **operational FCFF stream** (rows 53/54 in DCF), not the
investor CF (rows 51/52). The operational stream has 5 non-zero cashflows, producing a
meaningful MIRR < IRR.

### T4 Station Economics (per-district model)
When T4 stations (<500HP) are sold per-district rather than per-station:
- **CAC**: divide standard CAC by avg stations per district (typically 3-5): `CAC / 4 = $1,266`
- **Impl cost**: lower than T1/T2/T3 — simpler hardware, less integration: `$5,000` vs `$9,000`
- **T4 TW support**: if bundled to a T3/T2 hub in same district, support cost halved: `$150/mo`
- **TW channel**: always 1.0 (direct, no distribution margin deduction)

These three adjustments take T4 TW from IRR=-4% (unviable) to IRR=36% (above 25% VC hurdle).

### Y1 COGS Spike Explanation (deployment-year phenomenon)
In station-deployment models, Y1 COGS appears very high (70% of revenue) because:
1. **Impl COGS is front-loaded**: charged per new station deployed, all at once on go-live
2. **Revenue ramps slowly**: first station in Mo0 earns 1/12 of annual sub; by Mo12 earning full rate
3. **PF revenue = zero**: PF only begins after 12-month contract anniversary

By Y2, impl COGS drops ~85% (few new deployments) and PF revenue arrives, collapsing COGS/Revenue to 22%.
**This is structural and expected — not a model error.**

For VC presentations: show unit economics contribution margin to demonstrate each station has
positive economics from day 1. The Y1 loss is purely from fixed team cost, not unit economics.

### Assumptions Row Verification (before wiring UE formulas)
Always print the actual Assumptions row contents before writing formula refs.
Common mistakes (all occurred in build history):
- B38 = Total Impl **Y2+** ($6,000) — scripts often incorrectly use B38 for Y1 impl
- B37 = Total Impl **Y1** ($9,000) — the correct row for Y1 impl cost
- B50 = CAC per Station ($5,065) — correct
- B51 = empty or FX rates header — scripts often use B51 (wrong) instead of B50
- B36 = Monthly Support ($300/mo) — correct for payback/GM formulas
- B37 = Impl Y1 ($9,000) — scripts often use B37 (wrong) instead of B36 for support refs

**Before wiring any UE formula, run:**
```python
for r in [35,36,37,38,49,50,51]:
    print(f"B{r}: {ws_a.cell(r,1).value} = {ws_a.cell(r,2).value}")
```

---

## Version Registry (Lark Base)

### Upload a file and share with a user
```python
import os, urllib.request, json, subprocess

# 1. Get token
with open('/home/user/.hermes/.env') as f:
    for line in f:
        if '=' in line: k,v = line.strip().split('=',1); os.environ[k]=v
data = json.dumps({'app_id': os.environ['FEISHU_APP_ID'],
                   'app_secret': os.environ['FEISHU_APP_SECRET']}).encode()
req = urllib.request.Request('https://open.larksuite.com/open-apis/auth/v3/tenant_access_token/internal',
    data=data, headers={'Content-Type': 'application/json'})
token = json.loads(urllib.request.urlopen(req, timeout=10).read())['tenant_access_token']

# 2. Upload to Drive (explorer = My Drive root)
r = subprocess.run(['curl','-s','-X','POST',
    'https://open.larksuite.com/open-apis/drive/v1/files/upload_all',
    '-H', f'Authorization: Bearer {token}',
    '-F', f'file_name={filename}',
    '-F', 'parent_type=explorer',
    '-F', 'parent_node=',
    '-F', f'size={os.path.getsize(local_path)}',
    '-F', f'file=@{local_path};type=application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'],
    capture_output=True, text=True, timeout=60)
file_token = json.loads(r.stdout)['data']['file_token']

# 3. Grant edit access to user by user_id
subprocess.run(['curl','-s','-X','POST',
    f'https://open.larksuite.com/open-apis/drive/v1/permissions/{file_token}/members?type=file',
    '-H', f'Authorization: Bearer {token}',
    '-H', 'Content-Type: application/json',
    '-d', json.dumps({"member_type":"userid","member_id":"USER_ID",
                      "perm":"edit","perm_type":"container","type":"user"})],
    capture_output=True, text=True, timeout=30)

# 4. Shareable URL
url = f'https://cjpg0xp67g6h.jp.larksuite.com/file/{file_token}'
# Kevin's user_id = 9b968df7
```

### Download files from Feishu links like `larksuite.com/file/TOKEN`:
```python
# Get tenant token
import urllib.request, json, os
with open('/path/.env') as f:
    for line in f:
        if '=' in line: k,v = line.strip().split('=',1); os.environ[k]=v
data = json.dumps({'app_id': os.environ['FEISHU_APP_ID'],
                   'app_secret': os.environ['FEISHU_APP_SECRET']}).encode()
req = urllib.request.Request('https://open.larksuite.com/open-apis/auth/v3/tenant_access_token/internal',
    data=data, headers={'Content-Type':'application/json'})
token = json.loads(urllib.request.urlopen(req).read())['tenant_access_token']

# Download xlsx
url = f'https://open.larksuite.com/open-apis/drive/v1/files/{FILE_TOKEN}/download'
req = urllib.request.Request(url, headers={'Authorization': f'Bearer {token}'})
data = urllib.request.urlopen(req, timeout=15).read()
open('/tmp/file.xlsx','wb').write(data)

# Download docx content as text
url = f'https://open.larksuite.com/open-apis/docx/v1/documents/{DOC_TOKEN}/raw_content'
req = urllib.request.Request(url, headers={'Authorization': f'Bearer {token}'})
content = json.loads(urllib.request.urlopen(req).read())['data']['content']
```

Stage all source files into `project/source_materials/` before crew launches.

---

## Claude Code Exit Code 1 ≠ No Output

Claude Code exits 1 when it hits `--max-turns` limit mid-execution, or when its
internal verification step fails — but the build script may have already been written
and run successfully. **Always check for output files even after exit code 1.**

```python
# In ExecutePromptFile tool:
if result.returncode != 0:
    # Don't immediately return failure — check if output exists
    excel_exists = Path(EXCEL_OUT).exists()
    if excel_exists:
        size = Path(EXCEL_OUT).stat().st_size // 1024
        return f"Claude Code exit {result.returncode} but Excel EXISTS: {EXCEL_OUT} ({size} KB). Run QA."
    return f"Claude Code exit {result.returncode} and no Excel found.\nSTDOUT:\n{stdout[-2000:]}"
```

The v8 crew run: Claude Code exited 1 but had already written `build_forecast_v2.py`
(80KB) and the script ran successfully to create the Excel. The exit 1 was caused by
Claude Code's final verification step (finding the output file) hitting max-turns.

---

## openpyxl: Fixing Cell Values in Untouched Sheets (Team Locations, Labels)

When a surgical edit needs to correct specific cell values (e.g. team member locations) across multiple sheets without touching formulas or structure:

```python
# Pattern: iterate all cells, match by name, fix adjacent location cell
LOCATION_MAP = {
    "Morris Chou": "Taiwan", "Morris": "Taiwan",
    "Kevin Chan": "Taiwan",  "Kevin": "Taiwan",
    "Chun Er": "Singapore",  "Chun": "Singapore",
    "Deng Seng": "Australia","Deng": "Australia",
}

KNOWN_LOCATIONS = {"TW","SG","AU","MY","HK","Taiwan","Singapore","Australia",
                   "Malaysia","Hong Kong","Remote","TBD","—","-"}

def fix_locations(ws, sheet_name):
    for row in ws.iter_rows():
        for cell in row:
            if cell.value and isinstance(cell.value, str):
                for name, loc in LOCATION_MAP.items():
                    if cell.value.strip() == name:
                        # Check columns to the right for a known location value
                        for offset in [1, 2, 3]:
                            neighbor = ws.cell(row=cell.row, column=cell.column + offset)
                            if neighbor.value and str(neighbor.value).strip() in KNOWN_LOCATIONS:
                                neighbor.value = loc
                                break
```

Key points:
- Check `cell.value and isinstance(cell.value, str)` before `.strip()` — openpyxl cells can hold non-string values
- Match `cell.value.strip() == name` (exact match) to avoid false hits on longer strings containing the name
- Check offsets 1, 2, 3 to handle both tight layouts and layouts with an intervening category column
- Always run on a copy of the file (load from vN, save as vN+1)
- Apply to ALL sheets that mention the person's name (check `full_text` first to avoid scanning empty sheets)

**When the fix_locations function finds 0 changes on Headcount Plan:** The Headcount Plan sheet stores full names like `"Morris Chou — CEO"` in column A with location in column B. The generic `==` name match won't trigger. Use a targeted per-sheet approach:
```python
# Headcount Plan: direct row-by-row fix using startswith
for row in hc_ws.iter_rows():
    a = str(row[0].value) if row[0].value else ""
    if a.startswith("Morris Chou"):  row[1].value = "Taiwan"
    elif a.startswith("Chun Er"):    row[1].value = "Singapore"
    elif a.startswith("Kevin Chan"): row[1].value = "Taiwan"
    elif a.startswith("Deng Seng"):  row[1].value = "Australia"
```

## P&L Blank Cells Fix: fullCalcOnLoad + Hardcoded Values

When a P&L sheet built with openpyxl shows blank cells in Excel (formulas present but no cached values), two root causes apply — fix both:

**Cause 1: Excel needs to recalculate on open**
```python
wb.calculation.calcMode = 'auto'
wb.calculation.fullCalcOnLoad = True
wb.save(output_path)
```

**Cause 2: Cross-sheet formulas reference cells that Excel can't resolve without open (named ranges from Assumptions, Monthly CF sums)**
Best fix for investor presentations: **pre-compute all values as hardcoded numbers** and write them directly as `int`/`float` to cells. Apply `number_format` explicitly:
```python
c = ws.cell(row=r, column=col, value=406250)   # hardcoded USD
c.number_format = '#,##0'

c = ws.cell(row=r, column=col, value=0.704)    # hardcoded ratio
c.number_format = '0.0%'
```

This approach is appropriate for the P&L Annual tab (which summarises Monthly CF + named ranges) because:
- P&L is a presentation layer, not a live model driver
- VCs open Excel directly — blank cells undermine credibility instantly
- The numbers are computed from Python (Monthly CF sums + named range values) so they're accurate

**How to extract the correct values** before hardcoding:
```python
# From Monthly CF (data_only=True gives cached values):
wb = load_workbook(path, data_only=True)
cf = wb['Monthly CF']
y1_sub = sum(cf.cell(5, col).value or 0 for col in range(5,17))  # cols E:P = Jan-Dec Y1
y2_sub = sum(cf.cell(5, col).value or 0 for col in range(17,29)) # cols Q:AB = Jan-Dec Y2

# From named ranges (resolved directly in Assumptions):
wb2 = load_workbook(path)  # data_only=False to read formulas
for nm in wb2.defined_names:
    if 'PL_' in nm:
        dn = wb2.defined_names[nm]
        for title, coord in dn.destinations:
            val = wb2[title][coord].value  # hardcoded value in Assumptions
```

---

## Agent 2 Prompt Truncation at ~23KB: Direct Patch Recovery

**Symptom:** Crew exits 0, no output file exists, build log is missing entirely.
Root cause: Agent 2 (Prompt Engineer) hit its output limit mid-script — the `Task.output_file`
saved a truncated Python script that cuts off before `wb.save()` and before several tab patches.
Claude Code was never invoked because Agent 3 called `execute_prompt_file` on a broken script.

**Diagnosis steps:**
```bash
wc -c output/claude_prompt_v10.md   # if < 20KB for a 10-tab model, it's truncated
tail -10 output/claude_prompt_v10.md # look for mid-statement cut-off
ls output/build_v10.log             # if missing, Claude Code was never invoked
```

**Recovery: write and run the patch script directly — do NOT re-run the crew.**

The crew's Agent 1 blueprint is good. The prompt engineer's partial script is also useful (shows
what was already handled). Complete the script manually in `output/build_vN.py`:

```python
# Pattern: complete what the truncated prompt started
# 1. Copy the valid portion of the truncated prompt (everything before cutoff)
# 2. Add the missing sections: remaining tab patches, new tab creation, wb.save(), audit
# 3. Run directly: python3 output/build_vN.py
# 4. This is FASTER than re-running the 4-agent crew (saves ~25-35 min)
```

**Why this is safe:** The direct patch script is functionally identical to what Claude Code would
have produced. Agent 1's blueprint + the partial prompt give full context. The crew's value was
the blueprint — the build step can be completed without it.

**Key safeguards in the direct patch script:**
- `shutil.copy2(INPUT, OUTPUT)` — always patch a copy
- `set_formula()` helper that verifies `str(ws[coord].value).startswith("=")` after each write
- Per-tab formula assignment counters for QA
- Post-save inline audit (run `audit_formulas.py` as subprocess)
- Cross-tab spot checks printed at end: `Cover!B17`, `P&L!C21`, `DCF!D35` etc.
- `wb.calculation.fullCalcOnLoad = True` before save

**Prompt engineer max_iter guidance:** Set `max_iter=5` for the Prompt Engineer. For a 10-12 tab
model, the complete Python patch script is 25-35KB. If the agent's `Task.output_file` is
consistently truncating, split the task: one agent handles tabs 1-6, another handles tabs 7-12+
new tab, a third concatenates and runs.

## Crew Prompt Truncation: Fast-Path Recovery (validated v10/v11, 19 May 2026)

**Symptom:** Crew completes (exit 0), output file missing, QA reports "file not found".
Root cause: Agent 2 (Prompt Engineer) hits output limit mid-script — Python is valid up to the
cut but missing `wb.save()` and everything after.

**Recovery — do NOT re-run the crew (same truncation will repeat). Do this instead (3-5 min):**

```python
# Step 1: Check where prompt cut off
# tail -20 output/claude_prompt_vN.md
# Typical cut: inside a data list, or right before the write loop

# Step 2: Extract the Python block (strip markdown fences + line-number prefixes)
lines = open('output/claude_prompt_vN.md').readlines()
py_lines = []
in_block = False
for line in lines:
    if len(line) > 4 and line[4] == '|':   # strip "   1|" prefix from read_file
        line = line[5:]
    if '```python' in line: in_block = True; continue
    if line.strip() == '```' and in_block: in_block = False; continue
    if in_block: py_lines.append(line.rstrip())

# Step 3: Remove incomplete trailing lines/comments
while py_lines and py_lines[-1].strip().startswith('#'):
    py_lines.pop()

# Step 4: Append completion tail: write loop + wb.save() + print('vN BUILD COMPLETE')
open('output/build_vN.py', 'w').write('\n'.join(py_lines) + '\n' + completion_code)
# Run directly: python3 output/build_vN.py
```

**Pre-empt truncation** — add this to every Prompt Engineer task description:
> "Script must be COMPLETE Python. Write data structures first as lists, then processing
> loops, then save. Do NOT end mid-structure. Last line must be print('vN BUILD COMPLETE')."

---

## Crew Prompt Truncation Recovery (fast-path — skip crew entirely)

When the crew's Prompt Engineer agent produces a truncated script (cut mid-function, missing `wb.save()`):
1. **Do NOT re-run the crew.** The Prompt Engineer will truncate again at the same point.
2. Read the truncated prompt file: `wc -l output/claude_prompt_vN.md` + `tail -30`
3. Extract the Python block by stripping line numbers and markdown fences:
   ```python
   lines = open('output/claude_prompt_vN.md').readlines()
   py_lines = []
   in_block = False
   for line in lines:
       if len(line) > 4 and line[4] == '|': line = line[5:]  # strip read_file line numbers
       if '```python' in line: in_block = True; continue
       if line.strip() == '```' and in_block: in_block = False; continue
       if in_block: py_lines.append(line.rstrip())
   # Remove incomplete trailing comments
   while py_lines and py_lines[-1].strip().startswith('#'): py_lines.pop()
   ```
4. Write the missing tail (write loop + save + audit + print 'BUILD COMPLETE') to a separate file
5. Concatenate: `'\n'.join(py_lines) + '\n' + tail_content`
6. Run directly with `python3 output/build_vN.py`

**Why this is faster than retrying crew**: The data/logic is already correct in the truncated portion. Only the completion is missing. Writing 20-30 lines of completion code is faster than a 30-minute crew re-run. This pattern succeeded in v11 and v12.

**When the extracted script has a runtime error** (e.g. wrong kwarg name):
- `npf.mirr()` signature: positional args only → `npf.mirr(cf, fin_rate, reinv_rate)` NOT keyword args
- Fix with a one-line patch and re-run immediately.

---

## Claude Code stdin Timeout: Extract Script and Run Directly

When a large prompt is passed via `$(cat file.md)` and Claude Code prints "no stdin data received in 3s, proceeding without it", the prompt was **not received**. This happens when the shell substitution is slow or the prompt is very large.

**Symptom:** Claude Code log shows partial/empty execution. The `architect_prompt_v10.md` file is the Python script itself (wrapped in markdown fences) but Claude Code never gets it.

**Fix:** Extract the Python script from the markdown file and run it directly:
```bash
# If the .md file contains a ```python block, extract it:
tail -n +2 output/architect_prompt_v10.md > output/build_direct.py
python3 output/build_direct.py
```

If the architect agent wrote a complete, syntactically valid Python script (which it does when the prompt instructs "write a complete Python script"), this is faster than re-invoking Claude Code. The script is already the final artifact.

**When this doesn't work:** If the script is truncated (ends mid-line), the architect agent hit output limits. In that case, write the Python script manually using `write_file` from the research data — don't retry Claude Code with the same timeout problem.

---

## VC Investability Analysis: Standard Framework

When Kevin (or any founder) asks "is this investable?" or "is this business legitimate?", use this structured framework to give an honest VC-lens answer. Do NOT just validate or cheerleader.

**Pre-read the actual numbers first** (`load_workbook(data_only=True)`, named range resolution, `numpy_financial` IRR/MIRR recomputation) before forming any opinion.

**Standard sections:**

1. **Bull case** — what makes it fundable:
   - Unit economics (LTV:CAC, payback, cohort NRR)
   - Financial returns (Investor IRR vs 25% VC hurdle, MOIC vs 3x threshold, NPV positive at 30% discount)
   - Survival (min cash, never-runs-out confirmation, breakeven timing)
   - Business model legitimacy (mission-critical, sticky, defensible)
   - Go-to-market realism (named accounts, not just country totals)

2. **Bear case** — what VCs will push on hard:
   - Identify the make-or-break driver (usually the biggest Y2→Y3 EBITDA jump)
   - Run sensitivity at 50% adoption of that driver — if IRR stays >25%, say so explicitly
   - Team fragmentation (founders across 3+ time zones at seed stage)
   - Weak tier economics (T3/T4 at long paybacks — flag if CAC > 2yr revenue)

3. **Final scorecard** — 9 dimensions, 1–5 stars each:
   Unit econ | Market size | Business model legitimacy | Financial returns | Capital efficiency | Team completeness | Revenue model risk | Go-to-market realism | Defensibility

4. **3 specific fixes before VC meeting** — always close with actionable items, not platitudes

**Kevin's preference:** "Is this legitimate business?" is a sincere question from a founder who wants an honest answer. Give the bear case equal weight to the bull case.

---

## Performance Fee Sensitivity: Standard VC Answer Pattern

When a model has a dominant revenue driver (performance fee, usage-based, milestone payment), always add a sensitivity section to the Scenario tab showing 50%/75%/100% adoption:

```python
import numpy_financial as npf

# For each attach rate:
for name, rate in [("50% attach", 0.50), ("75% attach", 0.75), ("100% attach", 1.00)]:
    cfs = scale_pf(base_op_cashflows, pf_contributions_by_year, rate)
    terminal = cfs[-1] * (base_terminal / base_y5_ebitda)
    inv_cfs = [-seed, 0, 0, 0, 0, terminal]
    inv_irr = npf.irr(inv_cfs)
    op_irr  = npf.irr(cfs)
    moic    = terminal / seed
    # Write row: name | rate% | Y2 EBITDA | Y3 EBITDA | Y5 EBITDA | Inv IRR | Op IRR | MOIC | Risk | Fundable?
```

The key VC-answer to embed: **"Even at 50% attach, IRR remains above the 25% hurdle — the model is NOT solely dependent on 100% PF adoption."**

This directly neutralises the most common VC objection to performance-fee SaaS models.

---

## Surgical Single-Tab Edits (safe, no regression risk)

When the user asks to update ONE sheet in an existing multi-sheet workbook:
- **Always produce a new versioned file** (v6 → v7, never overwrite)
- openpyxl round-trip is clean for pure-formula workbooks (no charts/pivot/VBA)
- The 10 untouched sheets are byte-for-byte identical
- Downstream formula recalculation (cells in OTHER sheets that reference the changed sheet)
  happens naturally when the user opens in Excel — formulas in those sheets are unchanged,
  their *computed values* will update correctly

**How to answer the user's question "will other tabs stay unchanged?"**
> Yes. Claude Code will be explicitly instructed to touch only [Sheet X], leave all
> other sheets as-is. openpyxl round-trip is clean — untouched sheets are identical.
> Only exception: cells in other sheets that REFERENCE the changed sheet will
> recalculate automatically when opened in Excel — that is the correct behavior.

**Fix prompt structure for single-tab surgical edit:**
```
CRITICAL RULE:
- Touch ONLY: [target sheet(s)]
- DO NOT touch: [list all other N sheets explicitly]
- Load workbook, modify only the target sheet, save as vN+1.xlsx
- Preserve all existing cross-sheet formula references in untouched sheets
- Print wb.sheetnames after save to confirm sheet count unchanged
```

**Workflow for single-tab update with research:**
1. Hermes: do deep research (delegate_task with web toolset) BEFORE crew starts
2. Compile research into `source_materials/market_research_v2.md`
3. Write surgical fix instructions to `output/fix_vN_to_vN+1.md`
4. Launch 4-agent crew: Research Analyst → Excel Architect → Builder → QA
   - Agent 1 reads research file + fix instructions → produces sheet spec
   - Agent 2 reads spec → writes Claude Code prompt (via Task.output_file)
   - Agent 3 reads prompt file → invokes Claude Code
   - Agent 4 audits new file

## Named Range Shift: The Silent Killer After Row Insert/Delete

**CRITICAL LESSON (v13 session)**: openpyxl does NOT auto-update named range definitions when you call `ws.insert_rows()` or `ws.delete_rows()`. Excel does this automatically; openpyxl does not. This causes catastrophic silent errors.

**What happened**: Inserting a TWD FX row at row 56 and deleting a duplicate row at row 19 shifted the Assumptions sheet layout. Named ranges like `Support_Mo` kept pointing to the old row numbers. `Support_Mo` ended up pointing to B37 ($9,000 impl cost) instead of B36 ($300/mo support), causing Monthly CF to compute support COGS as `69 stations × $9,000/month = $7.4M` instead of `$20,700`. This made Y2 EBITDA appear as -$7M instead of +$151K.

**Detection**: If you see Y1/Y2 EBITDA wildly negative (millions) when the revenue model is small, immediately suspect named range drift. Check by reading `wb.defined_names` and comparing each named range's destination cell value against the expected logical value.

**Fix pattern** (scan-by-label, not hardcoded row numbers):
```python
# NEVER hardcode row numbers for named range corrections.
# ALWAYS scan Assumptions column A by label text to find the correct row.
correct_map = {}
for r in range(1, 200):
    a = str(ws_a.cell(r, 1).value or '').strip()
    if a == "Monthly Support":    correct_map['Support_Mo']    = r
    if a == "External Impl Cost": correct_map['Ext_Impl_Cost'] = r
    # ... etc

# Then correct all named ranges:
from openpyxl.workbook.defined_name import DefinedName
for nm, row in correct_map.items():
    new_ref = f"'Assumptions'!$B${row}"
    if nm in wb.defined_names:
        del wb.defined_names[nm]
    wb.defined_names.add(DefinedName(name=nm, attr_text=new_ref))
```

**Prevention rule**: Never use `insert_rows()` or `delete_rows()` on a sheet that has named ranges defined pointing into it. If you must, immediately run the scan-by-label correction on ALL named ranges in the workbook before saving.

**Verification after fix**: Read back each corrected named range and assert the value matches the expected constant before `wb.save()`.

---

## Formula Fix: Direct Python Patch vs Claude Code Rebuild

**CRITICAL LESSON**: Do NOT dispatch Claude Code to retrofit formulas into an existing Excel.
Claude Code will **rebuild the entire workbook from scratch**, causing regression in previously
working sheets. This happened 3× in a single session — each Claude Code pass worsened coverage
on sheets it wasn't supposed to touch.

**The correct approach for formula audits and patches:**

### Step 1: Run the audit script directly (Hermes, no Claude Code)
```python
# audit_formulas.py — run via execute_code or terminal directly
import openpyxl
wb = openpyxl.load_workbook("output/file.xlsx", data_only=False)
for s in wb.sheetnames:
    ws = wb[s]
    # CRITICAL: always filter cell.value is not None FIRST
    # openpyxl sets data_type='n' on empty cells too — counting them inflates hardcoded count
    f = sum(1 for r in ws.iter_rows() for c in r if c.value is not None and str(c.value).startswith("="))
    h = sum(1 for r in ws.iter_rows() for c in r if c.value is not None and c.data_type == "n")
    t = f + h
    print(f"  {s}: {f}F {h}H {f/t*100:.0f}%" if t else f"  {s}: empty")
wb.close()
```

### Step 2: Inspect specific sheets to map hardcoded cells
```python
# Identify exact cell coordinates that need formula conversion
ws = wb["Unit Economics"]
for row in ws.iter_rows():
    for cell in row:
        if cell.value is not None and cell.data_type == "n":
            print(f"  {cell.coordinate}: {cell.value}")
```

### Step 3: Write a surgical Python patch script directly (no Claude Code)
```python
# patch_formulas.py — modify the existing xlsx in place, save as vN+1
import openpyxl, shutil
shutil.copy2("output/vN.xlsx", "output/vN+1.xlsx")
wb = openpyxl.load_workbook("output/vN+1.xlsx", data_only=False)

# Only touch the specific cells that need formula conversion
ws = wb["Unit Economics"]
ws["J5"] = "=C5*Assumptions!B143"        # LTV = Sub/yr × station life
ws["K5"] = "=IFERROR(J5/F5,'N/A')"      # LTV:CAC
# ... targeted cell-by-cell patches only

wb.save("output/vN+1.xlsx")
```

Key rules:
- `shutil.copy2(src, dst)` — always patch a copy, never mutate the source
- Only assign formula strings to the specific cells that were hardcoded
- Never call `ws.delete_rows()` or rebuild sheet structure — patch cells only
- After patch, re-run audit to verify coverage improved
- Multiple patch passes are fine (patch_v2.py, patch_v3.py) — each fixes a subset of sheets

### When IS Claude Code appropriate for formula fixes?
Only when the fix requires reading the existing build script logic to understand sheet structure.
Even then: give Claude Code a **specific patch script target** (write `patch_formulas.py` that
opens vN.xlsx and modifies only these cells), NOT a full rebuild prompt.

When a build has correct structure but formula gaps (Unit Economics, Scenario tab KPIs),
**it's faster to patch than rebuild the whole crew**:

```python
PATCH_PROMPT = \"\"\"
Read build_forecast_vN.py.
Create build_forecast_vN+1.py with these specific fixes:
  1. Unit Economics: compute IRR/MIRR/NPV with npf.irr(cf) from cashflow arrays
  2. Scenario tab: replace hardcoded values with exact cell refs:
     B8 = ='Monthly CF'!AB37   (Base end cash)
     C8 = ='Monthly CF'!AB59   (Target end cash)
     B11 = ='DCF & Valuation'!D34  (Base IRR)
     ...
Change output path to AquaOptima_Financial_Forecast_vN+1.xlsx.
Run python3 build_forecast_vN+1.py.
\"\"\"
# Invoke directly — no crew needed for patch runs:
subprocess.run([\"claude\", \"-p\", PATCH_PROMPT,
    \"--dangerously-skip-permissions\", \"--max-turns\", \"40\"], ...)
```

This pattern (patch Claude Code script directly) is much faster than a full 4-agent cycle
for cosmetic formula improvements.

---

### ⚠️ Never Shortcut a Failed Agent by Writing Its Output Manually

When an agent fails (tool bug, validation error, max_iter), the fix is to repair the crew
code and re-run — NOT to have Hermes pre-write the file the agent was supposed to produce.

**Wrong (violated in v5):** WriteFile tool bug → Hermes writes `claude_code_prompt.md` directly
**Correct:** Fix the WriteFile tool bug → re-run → agent writes it

Pre-writing the artifact violates the role boundary AND produces lower-quality output
(the agent would have enriched it with context from its own tool reads).

**Fast-path exception:** If Agent 1 completed and saved its blueprint in a prior run,
skipping Agent 1 on the re-run is fine (use prior output). But Agent 2's prompt must
still be written by Agent 2, not by Hermes.

---

## CrewAI for DevOps / Setup Tasks (Different Pattern)

When using CrewAI to set up infrastructure (Docker stacks, service deployment) rather than Excel models, the crew architecture differs significantly:

- **Tools are shell/subprocess-oriented**, not file-read-oriented
- **Executor agent fires Claude Code** via `subprocess.run(["claude", "-p", prompt, "--dangerously-skip-permissions", "--max-turns", "50"])` — not via a write-file tool
- **Validator agent uses `RunShellCheck`** (generic `subprocess.run(command, shell=True)`) to check real container state
- **No `Task.output_file` truncation risk** for Executor/Validator tasks — only Architect and Prompt Engineer save to file
- **Claude Code timeout**: 600 seconds for full docker stack builds (image pulls can take 5-8 min)
- **`sudo docker`** required on GCP VMs — always prefix in prompts given to Claude Code

See `ai-agent-framework-deployment` skill → "CrewAI for DevOps / Environment Setup" section for full 4-agent pattern, tool implementations, and timing reference.

---

## Pitfalls

See `references/aquaoptima-version-registry.md` for full version history (v1–v13), known open issues for v14, and the complete named range correction map.

See `references/feedback-review-workflow.md` for the structured review workflow when processing investor/user feedback on a financial model — classifies each comment as Fix / Investigate / Reject before creating tasks.

See `references/aquaoptima-market-sizing-data.md` for:
- Full 11-market TAM/SAM/SOM data (TW/MY/ID/VN/TH/PH/SG/UAE/Oman/SA/Japan)
- Named utility accounts with station counts and procurement cycle estimates
- SOM beachhead rationale (SAINS NS, Ranhill SAJ, BSD City, Central Java PDAM)
- Sales funnel conversion rate calibration to reconcile with revenue model

See `references/saas-channel-economics-and-opex.md` for:
- Channel economics model (partner margin, commission on net, direct vs channel markets)
- P&L presentation structure (Option C: gross + net revenue)
- Headcount taxonomy and regional salary benchmarks (SG/TW/MY/ID)
- AI tool subscription as linked OpEx line
- One-off budget taxonomy (certs, patents, events, hardware)
- numpy-financial cashflow selection (investor view vs operational view)

See `references/aquaoptima-v10-sheet-structure.md` for:
- Full 13-tab structure (tab colors, formula coverage targets)
- Monthly CF column mapping (Y1=E:P, Y2=Q:AB, Target rows 41-59)
- P&L Annual cross-tab wiring table (which rows come from which Monthly CF rows)
- Assumptions key rows after v10 restructuring (row numbers for B74/B75/B84/B159 etc.)
- Model Integrity tab — 20 check rows spec
- Unit Economics remaining work (IRR/MIRR/NPV cols for v11)

See `templates/patch_script_template.py` for:
- Ready-to-copy direct patch script for surgical vN→vN+1 edits
- Includes: sf() helper, audit subprocess call, cross-tab spot checks, Model Integrity tab builder
- Use when crew prompt truncates or you need a fast patch without re-running the 4-agent crew

See `references/crewai-tool-design-pitfalls.md` for full detail on (also covers: evidence-as-constant pattern for diagnostic crews, fix-crew prompt truncation recovery for shell-execution tasks):
- Bug 1: WriteFile multi-arg bug (writes 0 chars silently) + cache loop
- Bug 2: All tool `_run` must accept single string
- Bug 3: max_iter not set → retry spiral
- Bug 4: Large prompt string dropped by Pydantic validation → use pre-written file
- Bug 5: `anthropic.BadRequestError: assistant prefill not supported` on max_iter exceeded
- Bug 6: `data_only=True` shows `-` for formula cells (expected, not a bug)
- Bug 7: WritePromptFile tool ALSO fails with large strings — definitive proof
- **Bug 8: `Task.output_file` strips leading `/` → always use relative paths**
- **Bug 9: Claude Code exit 1 ≠ no output → always check for output files after exit 1**

**Formula fix jobs — two-pass recovery pattern:**

When Claude Code is asked to retrofit formulas into an existing Excel (formula audit → fix job):
1. **Run audit first** — use the standalone `audit_formulas.py` script to get per-sheet coverage before dispatching Claude Code. This gives you the exact hardcoded cells to target.
2. **Write the fix prompt to a `.md` file** — formula fix prompts are large (5–7KB). Never inline them in the terminal command. Write to `output/formula_fix_prompt.md` and use `$(cat file)` in the claude command.
3. **Pass 1 will likely hit max-turns** — a full 10-sheet formula retrofit needs 40+ turns. Set `--max-turns 40` and expect partial completion. Check which sheets reached target coverage.
4. **Pass 2 must open with exhaustive "Already DONE" list** — enumerate every sheet that passed coverage targets with evidence (e.g. "Cover: 100% ✅, Station Ramp: 51% ✅"). Only list the remaining failing sheets in the task body.
5. **Use 35 turns for pass 2** — the targeted follow-up is faster since it only touches remaining gaps.
6. **Never use `--continue` for the follow-up** — fresh context with a tight targeted prompt outperforms resumed context with noise.
7. **Re-run audit after each pass** — update `audit_formulas.py` to point at the new output file (v2, v3) before running.

**v10 audit note:** The built-in `audit_formulas.py` script in the project root may have a
hardcoded file path from a prior session. If audit results look identical to a previous version,
the script is reading the wrong file. Run it explicitly:
```bash
python3 audit_formulas.py output/AquaOptima_Financial_Forecast_v10.xlsx
```
Or run inline as a subprocess with `subprocess.run(["python3", AUDIT, OUTPUT], ...)` in the
patch script — this forces the correct path via argv[1].

**Assumptions sheet is correctly 0% formulas** — it is the input sheet. Do not flag it as a failure. Coverage targets explicitly exclude it.

**CRITICAL: NEVER use insert_rows() or delete_rows() on the Assumptions sheet.** openpyxl does NOT automatically update named range definitions when rows are inserted or deleted — unlike Excel. Every named range below the insertion/deletion point will silently point to the wrong row. This caused a catastrophic bug in v12: `Support_Mo` shifted from B36 ($300/mo) to B37 ($9,000 impl cost), making Monthly CF compute support COGS as $9,000/station/month → $7M phantom loss in Y2. Fix pattern: always patch Assumptions values in-place (`ws_a['B36'] = new_value`), never restructure rows. If new rows are needed, append at the bottom (beyond existing named ranges).

**Crew prompt truncation → fast-path recovery pattern (validated v11/v12)**:
When CrewAI Agent 2 (Prompt Engineer) truncates its output and Claude Code never gets invoked:
1. Check `wc -l output/claude_prompt_vN.md` — if < 400 lines, it's likely truncated
2. Check `tail -10` of the prompt — if it ends mid-statement or with `# ── Write all N rows into` it's truncated
3. Extract the Python block: `grep -n '^\`\`\`python' | head -1` to find start line
4. Write the missing completion tail directly (wb.save, audit, print sentinel) to a separate file
5. Concatenate: `cat prompt.md | sed 's/^.*|//' > base.py && cat tail.py >> base.py`
6. Run directly: `python3 output/build_vN.py` — faster than re-running the crew
This was used to produce v11, v12, v13. The extraction + completion approach is ALWAYS faster than a crew re-run when the prompt is 90%+ complete.

**openpyxl audit pitfall — empty cell data_type inflation:**
`cell.data_type == 'n'` is the default for ALL cells in openpyxl, including empty ones.
ALWAYS guard with `cell.value is not None` before checking `data_type`:
```python
# WRONG — counts empty cells as hardcoded numbers, inflates h count
h = sum(1 for r in ws.iter_rows() for c in r if c.data_type == "n")

# CORRECT
h = sum(1 for r in ws.iter_rows() for c in r if c.value is not None and c.data_type == "n")
```
This bug caused the formula audit to report Cover as 27% when it was actually 100%.

**Assumptions sheet architecture — single source of truth for Y3-Y5:**
The Assumptions sheet should store ALL extrapolated annual values (Y3-Y5 Base and Target)
as hardcoded inputs. All other sheets reference them via `=Assumptions!BXX` formulas.
This pattern means:
- Assumptions: 0% formula → CORRECT (input-only sheet, NOT a failure)
- P&L Annual Y3-Y5: all cells should be `=Assumptions!BXX` references
- Station Ramp annual section: `=Assumptions!B130` through `B135`
- DCF inputs (Rd, Wd, Rs, g, base year): `=Assumptions!B87` through `B91`

**DCF IRR/NPV → Excel formulas via helper cashflow ranges:**
To replace numpy-computed IRR/MIRR/NPV with live Excel formulas, build cashflow arrays
in the DCF sheet (rows 55+) and point `=IRR()`, `=MIRR()`, `=NPV()` at them:
```python
# Add helper CF rows at row 55-61 in DCF sheet
ws_dcf["D55"] = "=-Assumptions!B7"           # Year 0: -seed invested
ws_dcf["I55"] = "='P&L Annual'!F5*Assumptions!B93"  # Exit = Y5 ARR × 5×
ws_dcf["D34"] = "=IRR(D55:I55)"              # Portfolio IRR Base
ws_dcf["D35"] = "=MIRR(D55:I55,Assumptions!B146,Assumptions!B145)"
ws_dcf["D36"] = "=NPV(Assumptions!B92,E55:I55)+D55"  # NPV @ 20%
# NPV sensitivity table: each row uses its discount rate cell (C46, C47, ...)
ws_dcf["D46"] = "=NPV(C46,E55:I55)+D55"
```

**MIRR from 2-point investor cashflow = IRR (always):**
If the cashflow is `[-1M, 0, 0, 0, 0, terminal]` (seed invest + one exit), then
`npf.mirr(cf, reinvest, finance)` = `npf.irr(cf)` — they are identical for 2-point arrays.
To get a meaningful MIRR, use the **full operational EBITDA stream**:
```python
base_cf_op = [-1000000, -216850, 126558, 3140000, 6600000, 3450000 + 10830000]
base_mirr = npf.mirr(base_cf_op, 0.25, 0.10)   # positional args only! → ~85%
```
The spec's claimed 30.5% MIRR was derived from a different (simpler) cashflow structure
and is mathematically inconsistent with the operational cashflows. 85% is correct.

**In Excel DCF tab**: wire Portfolio MIRR (D35/E35) to the **operational** CF stream
(rows 53/54 = full EBITDA array), NOT the investor 2-point array (rows 51/52).
The investor 2-point array produces MIRR = IRR, which confuses VCs.
Label D35 clearly: "Op FCFF stream (meaningful MIRR)". Keep rows 51/52 for IRR only.

**P&L OpEx row — headcount-only formula bug (v10-v13):**
P&L row 19 formula `=SUM('Monthly CF'!E28:P28)` pulls only headcount (row 28). Fixed OpEx (row 31) is missing from Y1/Y2 OpEx. This makes Y1/Y2 EBITDA overstated by ~$106K (Y1) and ~$252K (Y2). Fix for v14:
```python
# P&L B19 (Y1 Base OpEx) should be:
ws_pl['B19'] = "=SUM('Monthly CF'!E28:P28)+SUM('Monthly CF'!E31:P31)"
ws_pl['C19'] = "=SUM('Monthly CF'!Q28:AB28)+SUM('Monthly CF'!Q31:AB31)"
# Same pattern for Target cols G19/H19
ws_pl['G19'] = "=SUM('Monthly CF'!E53:P53)+SUM('Monthly CF'!E31:P31)"
ws_pl['H19'] = "=SUM('Monthly CF'!Q53:AB53)+SUM('Monthly CF'!Q31:AB31)"
```
Note: Y3-Y5 (cols D-F, I-K) pull from Assumptions B121-B144 which include full OpEx — only Y1/Y2 are affected.

**NRR number_format pitfall:**
openpyxl stores NRR as decimals: `1.50` (= 150%), `3.59` (= 359%).
Always set `cell.number_format = "0%"` explicitly, otherwise it displays as `3.59` not `359%`.
This applies to any % cell that was computed as a ratio, not entered as 0.xxx.

**Additional pitfalls specific to financial models:**
When the audit script is called from inside a build script via `subprocess.run()`, it may
read a CACHED version of the file if openpyxl has it open. Always:
1. Close `wb` before calling the audit subprocess: `wb.close()`  OR
2. Run the audit as a separate step AFTER the build script exits
3. Verify audit output file path matches OUTPUT (not INPUT) — easy to accidentally audit v9 when building v11

**Version registry — Lark Base pattern (AquaOptima, first used v10):**
Maintain a Lark Base with a "Version Log" table tracking every model version:
- Fields: Version, Status, Release Date, Feishu File Link, Major Changes, Fixes Applied, Formula Coverage, Known Issues, Built By
- URL field format: `{"link": "https://...", "text": "vN.xlsx"}` (NOT a plain string — causes 1254068 URLFieldConvFail)
- Write a new record after every successful build + upload
- app_token and table_id stored in Hermes memory for the project
- See AquaOptima memory entry for the live registry URL

**Additional pitfalls specific to financial models:**
- Never pass monthly data as "fill in appropriately" — hardcode every row in the Claude Code prompt
- Never let Claude Code guess tier allocation — pre-verify the math yourself first
- Always validate ARR targets arithmetically before crew starts (tier_count × price = target)
- Cross-tab formula strings in openpyxl: cell.value = `"=Monthly_CF!D15"` (string starting with =)
- IRR in openpyxl: use formula string `"=IRR(B10:B14)"` — openpyxl does not compute IRR itself
- The VC template may be for a different industry — adapt formula patterns, don't copy sheet names blindly. Map each template sheet to its AquaOptima equivalent explicitly.
- A 2-year model is never enough for a VC. Minimum 5 years: monthly detail for seed period + annual extrapolation Y3–Y5.
- Y5 revenue/employee ratio must be verified: target $500k–$800k/FTE at maturity. Y1–Y3 will be below — this is normal and expected.
- Crew planning is a human+Hermes decision, NOT a CrewAI task. Never involve agents in planning — they drift from user decisions. Lock all assumptions with user first, then crew executes against a fixed spec.
- **New sheets added in the master plan (e.g. Headcount Plan as sheet 11) will be silently skipped by Claude Code if not explicitly implemented in the prompt.** A description is insufficient. The Claude Code prompt must include: sheet name, `wb.create_sheet()` call, and at least one full data block with row-by-row content.
- **Channel economics must be in Assumptions as named ranges** — never hardcode channel factors (0.70, 0.63) in Monthly CF formulas. Always reference `=Assumptions!ao_ch_y1` etc. so the VC can change one cell to model different channel margins.
- **Salary milestone triggers** must be implemented as Excel IF formulas checking the MRR trigger month, not hardcoded phases. Use `=IF(month_num>=Assumptions!ao_fdr_mo, Assumptions!ao_fdr_post, Assumptions!ao_fdr_pre)` pattern.
