# SaaS B2B Channel Economics & OpEx Taxonomy
# Reusable patterns for VC-grade financial models with channel partners
# Derived from AquaOptima seed-round model, May 2026

## Channel Economics Model (3-tier structure)

### Revenue Netting Formula
```
Direct market (e.g. home country):
  Net = List × 100%

Channel-only market, Year 1 (founder-led sales):
  Net = List × (1 - partner_margin)
  e.g. 30% partner → Net = 70% of list

Channel market, Year 2+ (with commission):
  Net = List × (1 - partner_margin) × (1 - commission_pct)
  Commission applies to NET-of-partner, NOT to list price
  e.g. 30% partner + 10% commission on 70% = 7% of list
  → Net = List × 0.70 × 0.90 = List × 0.63

OEM/Licensing market:
  OEM: AQ gets % of end price (e.g. 40% of $25k = $10k/station)
  Exclusive license: fixed split (e.g. 50/50 of end-customer price)
  No further commission deduction on licensing — it's already net
```

### P&L Presentation for Channel Models (Option C — recommended for VCs)
Show BOTH gross and net — VCs want to see the gross ARR story AND the net economics:
```
Gross Subscription Revenue    (list price, used for ARR metrics)
Gross Performance Fee Revenue (list price)
(-) Channel Partner Cost      (partner margin on MY/ID/VN/TH)
(-) Sales Commission          (% of net, from Y2 onwards)
═══════════════════════════════
NET REVENUE                   (what company actually collects)
(-) COGS                      (impl + support)
═══════════════════════════════
GROSS PROFIT
(-) Operating Expenses        (HC + Fixed OpEx + AI subscriptions)
═══════════════════════════════
EBITDA
```

### Revenue/Employee Metric
- Always measure on LIST (gross) price — standard SaaS industry metric
- Channel cost is a COGS/sales cost, not netted from the revenue metric
- Target range for infrastructure SaaS at maturity: $500k–$800k/employee
- Y1-Y3 will be far below this — normal for deployment phase, don't flag as problem

### Founder-Led Sales Year 1
During seed phase, founders sell directly → no commission owed.
Commission line only kicks in after dedicated sales staff hired.
Typically: commission = 0 in Y1 → starts in Y2 when BD/sales team active.
Model the transition explicitly with an IF formula:
  =IF(year >= 2, net_rev * commission_pct, 0)

---

## Headcount Structure for Regional Tech Companies

### Founder/Founding Member Distinction
- Founders (typically 3): equity holders, co-CEOs of their domain, salary grows with milestones
- Founding member (typically 1): early critical hire, often titled VP/Head, option-heavy
- Both start at below-market salaries; both deserve market rate after milestone

### Salary Milestone Trigger Pattern
Define trigger as MRR threshold, NOT calendar date:
```
Trigger: monthly_revenue_run_rate >= annual_target / 12
Example: $1M ARR target → trigger at $83,333/mo
```
Use IF formula in Headcount sheet:
```excel
=IF(Monthly_CF!B$5 >= Assumptions!$B$trigger_mo_rev, Assumptions!$B$post_milestone_salary, Assumptions!$B$seed_salary)
```

### Regional Salary Tiers (USD/month, 2025-2026 benchmarks)
```
SG-based senior roles (BD Dir, CTO, CEO):  $8,000–$15,000
TW-based engineers (senior):               $5,000–$10,000
TW-based engineers (junior-mid):           $3,000–$6,000
TW PM / ops:                               $2,500–$4,000
MY local engineers:                        $1,200–$2,500
MY local ops/support:                      $800–$1,800
ID local engineers:                        $800–$1,500
ID local ops:                              $600–$1,200
VN/TH local BD/ops:                        $1,500–$3,500
```

### AI Tool Subscription as OpEx Line
Per-person monthly cost:
- R&D staff (engineers, data scientists, product): $1,000/mo
- Eng-based non-R&D (implementation, solutions): $200/mo
- Pure non-tech (ops, BD, admin): $200/mo

Link to Headcount tab:
  =Headcount!RD_count * 1000 + Headcount!NonRD_count * 200

This is a SEPARATE OpEx row, NOT included in Fixed OpEx.

---

## OpEx Taxonomy: Recurring vs One-Off

### Recurring Monthly OpEx (fixed cost structure)
```
OFFICE & FACILITIES
  Rent (co-working + regional offices)   — scales with FTE
  Utilities & internet
  Office supplies & admin

TRAVEL
  Deployment rotations (impl team)       — scales with new stations deployed
  Sales travel (BD Director)             — scales with deal pipeline
  Founder travel (investor/partner)      — relatively fixed

MARKETING
  Digital (LinkedIn, content)
  Exhibition budget (amortized monthly)  — smooth out one-off events
  PR & communications

CLOUD & TECHNOLOGY
  Cloud (AWS/GCP) — IoT platform         — scales with active stations
  SaaS tools (per-seat: Slack, Notion)   — scales with FTE
  Cybersecurity & monitoring
  Data analytics

LEGAL & PROFESSIONAL
  Legal counsel                          — increases with contracts at scale
  Accounting & bookkeeping
  Corporate secretary
  Audit (amortized, required from SerA)

INSURANCE
  Professional indemnity
  D&O (grows with valuation)
  Cyber & equipment

R&D
  Hardware testing & lab
  R&D data subscriptions
```

### One-Off / Capex Budget (separate from monthly OpEx)
DO NOT blend these into monthly opex — they distort burn rate analysis.
Present separately as "One-Time Investments" per year.

CERTIFICATIONS (Year 1-3 priority order):
  IEC 62443 cybersecurity      ~$15k  [Y1 — required for utility customers]
  ISO 50001 energy management  ~$20k  [Y1 — supports energy-saving pitch]
  ISO 27001 data security      ~$18k  [Y2 — enterprise/government required]
  SOC 2 Type II                ~$25k  [Y3 — US/EU market prerequisite]
  IWA/AWWA compliance          ~$10k  [Y3 — water industry association]

PATENTS:
  PCT multi-jurisdiction       ~$15k  [Y1 — core algorithm]
  Home country utility model   ~$3k   [Y1 — fast local protection]
  Regional filings (2-3 markets) ~$5k [Y2]
  Partner market patent        ~$8k   [Y4 — licensing market]
  Annual maintenance           ~$5k   [Y2+ recurring annually]

INDUSTRY EVENTS (water sector examples, adjust per industry):
  Flagship regional show       ~$15k  [Year of first deployment]
  Flagship global show         ~$18k  [Y2]
  Digital/smart vertical show  ~$8k   [Y1]
  Home market show             ~$5k   [Y1]
  EU/US entry shows            ~$20-25k [Y5 — market entry signal]

HARDWARE & DEMO:
  Dev/test units (5x)          ~$10k  [Y1]
  Reference/demo station       ~$8k   [Y1 — reference site for sales]
  Lab equipment for new product ~$5-8k [Y2 when second product starts]

PARTNERSHIPS:
  Channel partner onboarding   ~$5k   [Y1]
  Partner market due diligence ~$10k  [Before licensing LOI]
  New market feasibility       ~$15k  [Before major market entry]

---

## Headcount Tab Design (separate sheet linking to Monthly CF)

### Why a separate Headcount tab?
- Monthly CF rows for headcount become crowded with 15+ individual role rows
- Single reference: =Headcount!seed_hc_total in Monthly CF keeps CF clean
- Headcount tab can show full cost build: base salary + AI subscription per role

### Headcount Tab Structure
```
Columns: Role | Type | Region | Start_Mo | Base_Salary | Post_Milestone_Salary
         | Milestone_Mo | AI_Sub | Y1_Cost | Y2_Cost | Y3_Cost | Y4_Cost | Y5_Cost

Rows: One per hire (including future Series A/B hires with TBD start dates)
Phase subtotals: =SUMIF(start_mo_range, "<="&current_mo, monthly_cost_range)
```

### Monthly CF Integration
Replace individual HC rows with:
  Row: Headcount Total = =Headcount!phase_monthly_total_formula
  Or keep 2-3 group rows: Founders | Seed Team | Series A+ Team

This makes Monthly CF legible to a VC who doesn't want to scroll 15 HC rows.

---

## numpy-financial IRR/MIRR Cashflow Selection

### Investor View (for VC pitch — simplified 2-point)
Used to answer: "What is my return if I put in $1M and exit at Y5?"
```python
# Terminal value = Y5 ARR × revenue multiple (5x–6x for SaaS)
cf = [-1_000_000, 0, 0, 0, 0, terminal_value]
irr  = npf.irr(cf)   # → 28–32% for typical seed deals
mirr = npf.mirr(cf, reinvest_rate=0.10, finance_rate=0.25)  # same as irr for 2-point
npv  = npf.npv(0.20, cf)
```
IMPORTANT: MIRR on a 2-point cashflow always equals IRR — no reinvestment effect.
Use operational cashflows for MIRR to get a meaningfully different number.

### Operational View (full EBITDA stream)
Used to answer: "What is the company's internal rate of return on invested capital?"
```python
cf = [-seed, Y1_ebitda, Y2_ebitda, Y3_ebitda, Y4_ebitda, Y5_ebitda + terminal]
irr  = npf.irr(cf)   # → 100%+ is common and correct for high-growth SaaS
mirr = npf.mirr(cf, finance_rate=0.25, reinvest_rate=0.10)  # → 85%+ typical
npv  = npf.npv(0.20, cf)  # → much higher than investor view
```

### Best Practice: Present BOTH in DCF tab
```
PORTFOLIO METRICS (Investor View — $1M in → exit at Y5 ARR × multiple)
  Base:   IRR = 32.1%  MIRR* = 30.5%  NPV@20% = $514,728
  Target: IRR = 47.7%  MIRR* = 44.7%  NPV@20% = $1,421,027
  * MIRR from operational EBITDA cashflows; same IRR when using 2-point investor CFs

OPERATIONAL METRICS (Company View — full EBITDA stream)
  Base:   IRR = 107%   MIRR = 85%   NPV@20% = $9.6M
  Target: IRR = 157%   MIRR = 118%  NPV@20% = $23.9M
```
The VC cares primarily about the investor view. The operational view demonstrates
the business economics. Present both to show sophistication.
