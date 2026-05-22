# TWWater AI — 台水工程管控系統 Schema Design Notes

## Project Context
- Baserow DB 78, workspace 52
- 9 tables total
- Core: `engineering_works` (id=282, 57 fields) — merged from two original Google Sheets

## Business Domain
工程 (engineering project) is the core entity. Every feature orbits around it.

### Roles per Project
| Role | 內部 | 外部 |
|---|---|---|
| 設計者 (Designer) | 台水內部設計 | 委外設計顧問公司 |
| 監工 (Supervisor) | 台水監工人員 | 委外監造廠商 |
| 廠商 (Contractor) | — | 實際施工廠商 |

Current schema only has `designer_name`, `supervisor_name`, `contractor_name` as text — no internal/external distinction. **This is a known gap.**

### Project Lifecycle (current_stage)
```
設計規劃 → 施工執行 → 已完工 → 已結案
                ↘ 已停止
```

### Design Sub-stages (design_status — 12 values)
尚未開始 → 設計構思中 → 設計草圖審查中 → 設計圖修正中 → 設計圖簽核中 → 設計完成
→ 預算書編製中 → 預算書簽核中 → 發包中 → 交發包 → 施工中 → 已停止

### Construction Milestones (construction_milestone — 9 values)
1. 交案後路權申請 → 2. 停工中 → 3. 空污及逕流廢水申請 → 5. 開工
→ 6.1 進度25% → 6.2 進度50% → 6.3 進度75%自檢是否需變更 → 10. 驗收 → 11. 決算

## Table Map
| Table | id | Role | Linked to |
|---|---|---|---|
| engineering_works | 282 | Core | progress_log, ai_audit_log |
| progress_log | 326 | Append-only weekly log | → engineering_works |
| ai_audit_log | 277 | AI action audit trail | → engineering_works |
| organizations | 327 | 單位 reference (7 rows) | text-ref only |
| contractors | 328 | 廠商 reference (~30 rows) | text-ref only |
| system_config | 273 | KV config for agents | isolated |
| engineering_schedule | 274 | Lightweight schedule | isolated |
| work_report_form | 275 | Field staff reports | isolated (project_ref = text) |
| disaster_mgmt | 276 | Disaster/emergency events | isolated |

## Known Gaps (as of Sprint 8)
1. **角色內外部未區分** — designer/supervisor type (internal vs external) not captured
2. **work_report_form 孤立** — project_ref is plain text, not a link_row to engineering_works
3. **会計介接欄位缺失** — no payment_voucher_no, payment_date, payment_amount fields
4. **engineering_schedule 孤立** — not linked to engineering_works
5. **disaster_mgmt 孤立** — no project link

## Field Naming Convention (中文化 after Sprint 8)
Original Google Sheets column names are the canonical Chinese names.
Key mappings from original sheets:
- Sheet1: 工程名稱/工程編號/科目/優先順序/單位/設計者/狀態/函詢路權是否禁挖/是否套繪地下設施/是否提出舊管報廢/是否採用管線單價採購(開口)編列/再生瀝青設計數量(M3)/開始日期/結束日期/每週進度報告/業管意見/主管意見/總預算/113年保留數/114年預算/115年預算
- Sheet2: 設計/監工/廠商/預定工期/實際工期/剩餘工期/里程碑(交案至竣工)/目前施工情形(遭遇困難)/業管單位意見/會議結論/預定開工日期/實際開工日期/竣工/初驗/驗收/決算 (各預定/實際/剩餘)/預定進度/實際進度/估驗進度/施工費預算/施工費實支數

## Formula Fields (7 date-remaining + 6 financial/progress)
Date remaining: design_remaining_days, start_remaining, traffic_plan_remaining, insurance_remaining, completion_remaining, acceptance_remaining, final_account_remaining
Financial/progress: design_total_budget, progress_diff, progress_status, total_budget_construction, total_expenditure, achievement_rate

## API Token
Token in `.table_ids` file: `staff_token` field (4utLC2rt7YvF8nJBPJpmRVfu4hvzPhOK)
Admin credentials: admin@twwater.ai / Twwater2026!
Baserow URL: http://localhost:8089 (internal) / http://YOUR_VM_IP:8089 (external)
