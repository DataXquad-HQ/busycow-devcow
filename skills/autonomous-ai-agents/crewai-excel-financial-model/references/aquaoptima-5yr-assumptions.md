# AquaOptima Financial Forecast — Locked Assumptions v2.0
# Seed Round: USD 1,000,000 | Close: 30 Sep 2026
# Model: Oct 2026 – Dec 2028 monthly (27mo) + Y3–Y5 annual
# Approved by Kevin (Hunter Lin), 17 May 2026
# v2 adds: channel economics, corrected headcount, AI sub cost, one-off budget

## Two Scenarios
| | Base | Target |
|--|------|--------|
| Scope | TW/MY/ID only, clean water only | All markets + VN/TH + Sewage + Japan license |
| Y1 stations | 70 | 70 |
| Y2 stations | 100 | 100 |
| Y3 stations | 160 | 250 |
| Y4 stations | 250 | 600 |
| Y5 stations | 350 | 1,000 |
| Y5 List Revenue | ~$12.4M | ~$31.7M |
| Y5 Net Revenue | ~$7.4M | ~$19.0M |
| Y5 EBITDA (net) | ~$3.9M | ~$12.4M |
| Y5 FTE | 25 (lean base) | 40 (full scale) |

## Channel Economics (CRITICAL — affects net revenue)
```
Taiwan:       Direct sales only → AquaOptima keeps 100% of list price
MY/ID Year 1: Channel partner + founder-led sales (no commission yet)
              → Partner keeps 30%, AquaOptima nets 70% of list price
MY/ID Year 2+: Channel partner + sales commission
               Commission = 10% of 70% net-of-partner = 7% of list price
               → Net to AquaOptima = 63% of list price

VN/TH (Y3+):  Same structure as MY/ID Year 2+ from entry
Japan:        Exclusive license, partner keeps 50%, AQ nets 50% = $12,500/sta/yr
EU/US OEM:    Veolia/Xylem OEM: end customer ~$25k, AQ gets 40% rev share = $10k/sta/yr

Gross P&L presentation (Option C — show both):
  Gross Subscription Revenue   (list price)
  Gross PF Revenue             (list price)
  (-) Channel Partner Cost     (30% of MY/ID)
  (-) Sales Commission         (7% of MY/ID from Y2)
  = NET REVENUE                (what AquaOptima keeps)
  COGS
  GROSS PROFIT
  OpEx
  EBITDA
```

## Revenue/Employee Target
- Measure on LIST (gross) price basis — standard SaaS metric
- Base Y5 25 FTE: $12.4M / 25 = $494k/employee ≈ ✅
- Target Y5 40 FTE: $31.7M / 40 = $792k/employee ✅
- Y1-Y3 will be far below target — normal investment phase

## Pricing Tiers (USD/station/yr — LIST price)
T1 >3000HP: $30,000 | T2 1500-3000HP: $20,000 | T3 500-1500HP: $10,000 | T4 <500HP: $5,000

## Seed Station Tier Mix
Base 70 stations: TW(T2=2,T3=11,T4=2)=15, MY(T1=1,T2=2,T3=20,T4=4)=27, ID(T1=1,T2=1,T3=22,T4=4)=28
Base List ARR = $740,000 | Base Net ARR Y1 = $566,000 (TW direct + MY/ID 70%)
Base Net ARR Y2+ = $525,400 (TW direct + MY/ID 63%)
Target +30 = 25xT3 + 5xT4, all MY/ID → Target List ARR = $1,015,000

## Performance Fee
Non-TW only. 10% electricity saving. 50/50 split. Avg $2,663/station/mo LIST.
Net PF to AquaOptima after channel: $1,598/station/mo (MY/ID Y2+, 63% net).
Unlock: Month 12 of each station's contract. Duration: 36 months.
Cash collection: earned Y2 → invoiced at contract anniversary → cash +60 days (14-month lag total).

## AR Timing
Subscription: invoiced monthly, cash received +75 days avg (2.5-month lag).
AR balance at steady state: ~$143,750 (2.5mo × $57,500/mo at 70 stations).
P&L = accrual (earned). Cashflow = cash received. AR Balance = cumulative earned − received.

## Corrected Headcount (3 founders + 1 founding member, NOT 4 founders)

### Named Team Members (v2, confirmed by Kevin)
| Name | Role | Location | Type | Seed Salary | Post-$1M MRR |
|------|------|----------|------|------------|---------------|
| Morris Chou | CEO, Founder | Singapore | Non-R&D | $5,000/mo | $8,000/mo |
| Chun Er | CPO, Founder | Taiwan | R&D | $5,000/mo | $8,000/mo |
| Kevin Chan | Founder (COO/Strategy) | Taiwan | Non-R&D | $5,000/mo | $8,000/mo |
| Deng Seng | Senior Engineer, Founding Member | Taiwan | R&D | $4,000/mo | $8,000/mo |

### Seed Team Roster (generic roles)
| Role | Location | Type | Seed Salary | Post-$1M MRR |
|------|----------|------|------------|---------------|
| Morris Chou — CEO, Founder | Singapore | Non-R&D | $5,000/mo | $8,000/mo |
| Chun Er — CPO, Founder | Taiwan | R&D | $5,000/mo | $8,000/mo |
| Kevin Chan — Founder | Taiwan | Non-R&D | $5,000/mo | $8,000/mo |
| Deng Seng — Sr Engineer, Founding Member | Taiwan | R&D | $4,000/mo | $8,000/mo |
| TW PM | Taiwan | Non-R&D | $3,000/mo | $4,000/mo |
| TW Platform Eng | Taiwan | R&D | $3,500/mo | $5,000/mo |
| Regional BD Director | Singapore | Non-R&D | $12,000/mo | $12,000/mo |
| AI/ML Engineer | Taiwan | R&D | $6,000/mo | $7,000/mo |
| MY Local Eng | Malaysia | Eng-based | $1,500/mo | $1,500/mo |
| MY Local Ops | Malaysia | Non-R&D | $1,200/mo | $1,200/mo |
| ID Local Eng ×2 | Indonesia | Eng-based | $1,000/mo | $1,000/mo |
| ID Local Ops | Indonesia | Non-R&D | $800/mo | $800/mo |
| Sr Platform Eng | SG/TW | R&D | $10,000/mo (from Mo18) | $10,000/mo |

### Founder Salary Trigger
Monthly revenue run-rate ≥ $83,333/mo ($1M ARR).
In Base case: Jun 2028 (Mo20) when Sub+PF crosses $83k/mo.
This coincides with the operational breakeven month — milestone and salary trigger align.

### Headcount Cost by Phase (including AI subscription)
| Phase | HC/mo | AI Sub/mo | Total People Cost |
|-------|-------|-----------|-------------------|
| Oct-Dec 2026 | $19,000 | $2,400 | $21,400 |
| Jan 2027 (Mo3) | $25,500 | $3,600 | $29,100 |
| Feb 2027 (Mo4) | $43,500 | $4,800 | $48,300 |
| Mar 2027 (Mo5) | $46,200 | $5,200 | $51,400 |
| May 2027 (Mo7) | $49,000 | $5,800 | $54,800 |
| Apr 2028+ (Mo18) | $59,000 | $6,800 | $65,800 |
| Post-$1M MRR (Jun 2028) | $73,000 | $6,800 | $79,800 |
| Y3 2029 (25 FTE avg) | $95,000 | $11,400 | $106,400 |
| Y4 2030 (35 FTE avg) | $115,000 | $16,600 | $131,600 |
| Y5 Base (25 FTE) | $75,000 | $8,400 | $83,400 |
| Y5 Target (40 FTE) | $120,000 | $19,200 | $139,200 |

## AI Subscription Fee
R&D staff: $1,000/mo/person | Non-R&D and Eng-based staff: $200/mo/person
Tracked in Headcount tab, linked to Monthly CF OpEx as:
  =Headcount!RD_count * 1000 + Headcount!NonRD_count * 200

## Fixed OpEx — Recurring (monthly)
| Phase | Fixed OpEx/mo | Key items |
|-------|--------------|-----------|
| Mo1-12 | $11,750 | Rent SG+TW $1.8k, travel $2.8k, mktg $1.5k, cloud $0.8k, legal $1k, insurance $0.9k, R&D $0.8k |
| Mo13-14 | $14,450 | +more travel, more cloud as stations grow |
| Mo15-20 | $18,650 | +R&D budget, +Series A prep $2k |
| Mo21-27 | $20,650 | +investor roadshow costs |
| Y3 2029 | $32,700 | +VN/TH office, bigger events |
| Y4 2030 | $44,300 | +Japan/EU market costs |
| Y5 Base | $35,000 | Lean — no Japan/EU/US teams |
| Y5 Target | $53,900 | Full scale |

## One-Off Budget (certifications, patents, events — NOT monthly opex)
| Year | Amount | Key Items |
|------|--------|-----------|
| Y1 2027 | $104,000 | IEC 62443 $15k, ISO 50001 $20k, PCT patent $15k, TW utility patent $3k, AsiaWater $15k, SWAN conference $8k, TW Water Conference $5k, demo station $8k, dev kits $10k, partner onboarding $5k |
| Y2 2028 | $71,000 | ISO 27001 $18k, SIWW $12k, IWA World Water $18k, MY/ID patent $5k, patent maintenance $5k, lab equip $8k, edge compute R&D $8k |
| Y3 2029 | $45,000 | SOC 2 Type II $25k, IWA/AWWA compliance $10k, Japan partner DD $10k |
| Y4 2030 | $23,000 | Japan patent $8k, EU/US market research $15k |
| Y5 2031 | $45,000 | Utility Week EU $20k, ACE USA $25k |
Seed total (Y1+Y2): $175,000 — fits within Market Expansion + Tech Defense budget lines.

## COGS
Impl/station Y1 (external): $3,000 (internal mandays in headcount, not COGS)
Support/station/mo: $300
Sewage impl: $12,000/station | Sewage support: $400/mo/station

## Grants
Jul 2027 (Mo9): EnterpriseSG $296,000
Oct 2027 (Mo12): Malaysia Sandbox $38,500
Jan 2028 (Mo15): Taiwan Digital+ $77,500

## Market Sizing
TAM: TW=969 nodes | MY=1199 | ID=746 | VN=520 | TH=440 | Grand Total=3874
SAM (35-50%): TW=430 | MY=540 | ID=330 | VN=200 | TH=175 | Total=1675
SOM (5yr): TW=100 | MY=150 | ID=115 | VN=80 | TH=55 | Total=500

## Fundraising
Seed Sep2026: $1.0M → 100 stations proof
Series A Q1 2029: $4.0M | trigger=100 stations live | pre-money=$16M | dilution=20%
  Use: 40% hiring, 35% VN/TH, 25% sewage R&D
Series B Q2 2030: $15.0M | trigger=~$15M ARR/~600 stations

## Churn: 0.5%/mo | CAC: $5,065/station
## FX: MYR=4.50 | IDR=15,500 | VND=25,000 | THB=35
## Electricity: TW=0.13, MY=0.095, ID=0.065 USD/kWh

## Use of Proceeds — Revised 7 Buckets (v2)
| Category | Amount | % | Purpose |
|----------|--------|---|---------|
| People | $450,000 | 45% | HC + AI sub 18mo (Morris/Chun Er/Kevin/Deng Seng + hires) |
| Market Expansion | $200,000 | 20% | 70 stations × $3k external impl COGS |
| Technology Defense | $80,000 | 8% | IEC 62443, ISO 50001, PCT patent, TW patent, dev kits, demo |
| Market Entry | $70,000 | 7% | AsiaWater, SWAN, SIWW, TW conf, partner onboarding |
| R&D & Infrastructure | $30,000 | 3% | Lab equipment, edge computing, sensor infra |
| Operating Expenses | $126,000 | 13% | Fixed OpEx 18 months |
| Working Capital | $44,000 | 4% | Buffer + DSO coverage |
| **TOTAL** | **$1,000,000** | **100%** | |

## Validation Targets (pre-channel model, original spec numbers)
Base end cash Dec2028=$710,341 | Target=$686,666
Base min cash=$540,420 (May2028) | Target=$459,748 (Jun2028)
Op breakeven both: Jun2028
Base IRR=32.1% MIRR=30.5% | Target IRR=47.7% MIRR=44.7%
NOTE: IRR/MIRR uses simplified investor view: [-$1M, 0, 0, 0, 0, terminal_value]
NOT the full operational EBITDA cashflow stream (which gives ~107%/157%)

## Unit Economics (9 combos, LIST price basis)
T1_TW: IRR=187%,NPV15=74432,LTV3yr=105600,LTVCAC=20.8x,Pay=6.4mo,GMy1=88%
T2_TW: IRR=114%,NPV15=40910,LTV3yr=65600,LTVCAC=13.0x,Pay=10.3mo,GMy1=82%
T2_MY: Sub+PF5985/mo,IRR=256%,NPV15=183502,LTV3yr=281060,LTVCAC=55.5x
T2_ID: Sub+PF4095/mo,IRR=222%,NPV15=138473,LTV3yr=213020,LTVCAC=42.1x
T3_TW: IRR=36%,NPV15=7388,LTV3yr=25600,LTVCAC=5.1x,Pay=26.4mo,GMy1=64%
T3_MY: Sub+PF2424/mo,IRR=128%,NPV15=65138,LTV3yr=112861,LTVCAC=22.3x
T3_ID: Sub+PF1658/mo,IRR=105%,NPV15=46902,LTV3yr=85305,LTVCAC=16.8x
T4_MY: Sub+PF1077/mo,IRR=52%,NPV15=16294,LTV3yr=44383,LTVCAC=8.8x
T4_ID: Sub+PF737/mo,IRR=36%,NPV15=8189,LTV3yr=32136,LTVCAC=6.3x
