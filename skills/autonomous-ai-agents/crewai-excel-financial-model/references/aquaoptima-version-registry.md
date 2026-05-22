# AquaOptima Financial Forecast — Version Registry

## Lark Base
- URL: https://cjpg0xp67g6h.jp.larksuite.com/base/BdX2bhWnca901Ss9420jRDBzpxe
- app_token: BdX2bhWnca901Ss9420jRDBzpxe
- table_id: tblzUPZbJVh9aBq6
- URL field format: `{"link": "...", "text": "label"}`

## Current State (as of v14)
- **Current version**: v14 (Released)
- **Input file**: `~/projects/aquaoptima-forecast/output/AquaOptima_Financial_Forecast_v14.xlsx`
- **Feishu**: https://cjpg0xp67g6h.jp.larksuite.com/file/M346bWB2soMH25xdTbQj5L2mpCb
- **14 tabs**: README, Cover, Assumptions, Market Sizing, Station Ramp, Monthly CF, P&L Annual, DCF & Valuation, Unit Economics, Scenario & Sensitivity, Use of Proceeds, Headcount Plan, Impact, Model Integrity
- **45 roles** in Headcount Plan (up from ~15) with insurance%, travel fee, commission flag
- **New named ranges**: IP_Fee_Rate, Market_Entry_HW/Mktg/Total, Mktg_Y1_Annual, Mktg_Growth_Rate, AI_Sub_Y1-Y5, Ins_TW/MY/ID/SG/AU/VN/TH/HK

## Known Open Issues for v15
1. **P&L row 19 OpEx incomplete**: `=SUM('Monthly CF'!E28:P28)` pulls headcount only — missing Fixed OpEx row 31. Fix: `=SUM('Monthly CF'!E28:P28)+SUM('Monthly CF'!E31:P31)` for B19/C19 (Y1/Y2). Y3-Y5 already pull from Assumptions correctly.
2. **Y3-Y5 OpEx may be under-loaded**: Assumptions B121-B144 OpEx values may not reflect full team headcount at Y3-Y5. Worth verifying against Headcount Plan projections.
3. **Market Sizing**: Station count data (502 cells) legitimately hardcoded as market research inputs. DATA SOURCES section added at row 115+ with 46 citations.
4. **Cover LTV:CAC (B26/C26)**: Still referencing `='Unit Economics'!K14` — should be K15 after T4 TW row insert in v12.

## Version History Summary

| Version | Key Change | Critical Bug |
|---------|-----------|--------------|
| v1-v5 | Initial builds, progressive tab additions | Various |
| v6 | 12-tab model complete | Cover Y2 EBITDA → OpEx row (not EBITDA) |
| v7 | P&L wired to Monthly CF | MIRR hardcoded |
| v8 | Market Sizing formulas | — |
| v9 | Scenario & Sensitivity | P&L/UE still 0% formulas |
| v10 | Formula integrity pass, Model Integrity tab | SUPPORT_YR bug ($8,892 vs $3,600), named ranges broken |
| v11 | UE C/E/F wired to Assumptions, IRR recomputed | Wrong Assumptions row refs (B38 vs B37, B51 vs B50) |
| v12 | T4 TW row added, all Assumptions refs fixed, Market Sizing TOTAL wired | Named ranges still broken from prior row insert/delete |
| **v13** | **Named range fix** — 18 named ranges corrected | **This was the root cause of -$6-8M EBITDA display** |

## Named Ranges Corrected in v13
Critical ones that were shifted:
- `Support_Mo` → B36 ($300/mo) — was B37 ($9,000 impl)
- `Ext_Impl_Cost` → B35 ($3,000) — was B36 ($300 support)
- `FX_MYR` → B52 (4.5) — was B53 (IDR value)
- `Sub_DSO_Days` → B45 (75 days) — was B46 (14, PF lag)
- `FX_TWD` → B56 (32.5) — newly added
