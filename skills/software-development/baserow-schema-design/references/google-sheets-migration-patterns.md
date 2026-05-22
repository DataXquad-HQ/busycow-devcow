# Google Sheets → Baserow Migration Patterns

Lessons from migrating 台水 工程管控 Google Sheets (1,108 rows → 103 projects + 310 construction records) to Baserow.

## Pre-Migration Checklist

Before writing a single API call:

1. **Count real rows:** `sum(1 for r in data if any(c.strip() for c in r))` — blank rows from merged cells inflate counts wildly (1,108 raw → 103 real projects)
2. **Collect all single_select values:** For every column mapped to a `single_select` field, collect all unique values and add them to Baserow BEFORE any insert
3. **Check number field decimal_places:** Query field metadata (`/api/database/fields/table/{id}/`) and note `decimal_places` for each number field
4. **Find the join key:** Usually `project_name` (Chinese) or `project_code`. Verify uniqueness.
5. **Map computed/formula columns early:** Identify which source columns are already formula-computed (剩餘天數, 進度差值, etc.) — skip these, let Baserow re-compute from raw inputs

## Two-Pass Upsert Strategy (Sheet1 + Sheet2 pattern)

When data spans two sheets with different roles:

```
Pass 1 (Sheet1 = design/planning phase):
  → Group by project_name (forward-fill merged cells)
  → Aggregate numeric columns across sub-rows
  → POST each project as new record
  → Build name→id index after pass

Pass 2 (Sheet2 = construction/execution phase):
  → For each Sheet2 row, look up project_name in index
  → If found → PATCH existing record (enrich with construction fields)
  → If NOT found → POST new record (Sheet2-only project)
```

## Columns to Always Skip (formula/visual)

These Google Sheets column types should NEVER be migrated — they're either auto-computed by Baserow or meaningless as stored data:

| Column type | Examples | Reason to skip |
|-------------|----------|----------------|
| Formula-computed | 剩餘天數, 進度差值, 總實支數, 總達成率 | Baserow formula fields recompute from raw inputs |
| Visual progress bars | 生命週期進度條⬛⬛⬜⬜, 工程進度條 | Emoji strings; convert to integer percentage instead |
| Derived/redundant | 施工費預算 (= 總預算), 預定驗收日期 (= planned_acceptance) | Already captured by another field |
| Remaining-days | 交維有效剩餘, 保險有效剩餘, 開工期限剩餘 | All → Baserow date_diff formula fields |

**For visual emoji bars:** convert to integer: `int(bar.count('⬛') / (bar.count('⬛') + bar.count('⬜')) * 100)`

## Data Type Conversion Reference

```python
def parse_int(val):
    """Handles '10,000,000 ', '10000', 10000.0, None"""
    if not val or str(val).strip() in ('', '#N/A', '-', '無'):
        return None
    cleaned = re.sub(r'[,\s]', '', str(val).strip())
    try:
        return int(float(cleaned))
    except:
        return None

def parse_pct(val, decimals=1):
    """'9.29%' → 9.3  (Baserow number fields: max 1 decimal for progress %)"""
    if not val or str(val).strip() in ('', '#N/A'):
        return None
    try:
        return round(float(str(val).replace('%', '').strip()), decimals)
    except:
        return None

def parse_date(val):
    """'2024/6/7' or '2024-06-07' → '2024-06-07'  (ISO for Baserow)"""
    if not val or str(val).strip() in ('', '#N/A', '無', '-', '解除控管'):
        return None
    m = re.match(r'^(\d{4})[/\-](\d{1,2})[/\-](\d{1,2})$', str(val).strip())
    if m:
        y, mo, d = m.groups()
        return f"{int(y):04d}-{int(mo):02d}-{int(d):02d}"
    return None

def parse_bool(val):
    v = str(val).strip().upper()
    if v in ('TRUE', '1', 'YES', '是'): return True
    if v in ('FALSE', '0', 'NO', '否', '無', ''): return False
    return None

def parse_int_days(val):
    """'430 ' or '317天' → 430"""
    cleaned = re.sub(r'[天\s]', '', str(val).strip())
    try:
        return int(float(cleaned))
    except:
        return None
```

## Complete Migration Script Template

See `migrate_direct.py` in `~/projects/twwater-ai/` for the full working implementation.

Key structure:
1. `load_sheet_grouped()` — handles merged cells, groups + aggregates
2. `load_sheet2()` — flat load
3. `pass1_migrate_sheet1()` — insert all unique projects
4. `build_baserow_index()` — fetch all project_name→row_id mappings
5. `pass2_enrich_sheet2()` — upsert construction data
6. `audit()` — cross-check counts, find gaps
7. `generate_report()` — markdown report

## Verified Results (台水 2026-05-20)

- Source: Sheet1 1,108 raw rows → 103 unique projects; Sheet2 310 records
- Target: 138 Baserow records (103 Sheet1 + 6 Sheet2-only + 29 enriched)
- Errors: 0 after fixing single_select options + decimal precision
- Migration time: ~4 minutes for full 2-pass migration + audit + report

## Errors Encountered and Fixed

| Error | Cause | Fix |
|-------|-------|-----|
| `The provided select option value 'X' is not a valid select option` | Missing select option in field | Collect all values upfront, PATCH field options before any insert |
| `Ensure that there are no more than 0 decimal places` | Sending `float` to integer field | Use `int(float(val))` not `float(val)` |
| `Ensure that there are no more than 1 decimal places` | Sending `round(x, 2)` to 1-decimal field | Use `round(val, 1)` for progress % fields |
| `Access token is expired or invalid` | JWT obtained >1s earlier | Use cached token pattern, refresh every 60s |
| `Method "DELETE" not allowed` | Trying batch delete | Delete rows individually in a loop |
