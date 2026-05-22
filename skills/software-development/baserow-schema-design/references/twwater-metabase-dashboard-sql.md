# TWWater AI — Metabase Dashboard SQL Reference

Complete SQL for the 4 dashboards built in Sprint 8+.
All queries target `baserow_table_282` (工程管控) and related tables.

## field_id Quick Reference (engineering_works / baserow_table_282)

| field_id | 中文名 | Type | Notes |
|---|---|---|---|
| field_2752 | 工程名稱 | text | primary |
| field_2755 | 工程編號 | text | |
| field_2757 | 單位 | single_select text | 工務課/服務所/給水廠 etc |
| field_2756 | 科目 | single_select text | 020A/031A/RC etc |
| field_2759 | 目前階段 | single_select text | 設計規劃/施工執行/已完工/已結案/已停止 |
| field_2761 | 狀態 | single_select text | design_status (12 values) |
| field_3191 | 進度狀態 | formula text | 正常/注意/落後 |
| field_3067 | 實際進度 | number % | |
| field_3007 | 預定進度 | number % | |
| field_3190 | 進度差值 | formula number | 實際-預定 |
| field_2981 | 114年預算 | number | |
| field_3085 | 本年實支數 | number | |
| field_3174 | 設計總預算 | formula number | 113保留+114+115 |
| field_3193 | 總實支數 | formula number | 去年+本年 |
| field_3194 | 總達成率 | formula number | % |
| field_2986 | 監工 | text | |
| field_2987 | 廠商 | text | |
| field_2996 | 預定竣工日期 | date | |
| field_2997 | 實際竣工日期 | date | |
| field_7404 | 竣工到期剩餘 | formula number | days |
| field_7405 | 驗收到期剩餘 | formula number | days |
| field_7406 | 決算剩餘 | formula number | days |
| field_3093 | 啟用 | boolean | always filter: WHERE field_3093 = true |

## Dashboard 1: 主管戰情室

### Card: 本年預算執行率 (scalar)
```sql
SELECT ROUND(
  (SUM(field_3085::numeric) / NULLIF(SUM(field_2981::numeric), 0)) * 100, 1
) as pct
FROM baserow_table_282
WHERE field_3093 = true
  AND field_2981 IS NOT NULL AND field_2981 != 0
```
viz settings: `{"scalar.suffix": "%"}`

### Card: 施工中工程數 (scalar)
```sql
SELECT COUNT(*) FROM baserow_table_282
WHERE field_3093 = true AND field_2759 = '施工執行'
```

### Card: 進度狀態分布 (pie)
```sql
SELECT field_3191 as 進度狀態, COUNT(*) as 工程數
FROM baserow_table_282
WHERE field_3093 = true
  AND field_2759 NOT IN ('已完工','已結案','已停止')
  AND field_3191 IS NOT NULL
GROUP BY field_3191
ORDER BY CASE field_3191 WHEN '落後' THEN 1 WHEN '注意' THEN 2 WHEN '正常' THEN 3 ELSE 4 END
```
viz: `{"pie.dimension":"進度狀態","pie.metric":"工程數"}`

### Card: 逾期風險預警表 (table, 30-day window)
```sql
SELECT
  field_2755 as 工程編號,
  field_2752 as 工程名稱,
  field_2757 as 單位,
  field_2759 as 階段,
  CASE
    WHEN field_7404::numeric <= 30 THEN '竣工到期'
    WHEN field_7405::numeric <= 30 THEN '驗收到期'
    WHEN field_7406::numeric <= 30 THEN '決算到期'
  END as 預警類型,
  COALESCE(field_7404, field_7405, field_7406) as 剩餘天數,
  field_2986 as 監工
FROM baserow_table_282
WHERE field_3093 = true AND (
  (field_7404 IS NOT NULL AND field_7404::numeric <= 30 AND field_7404::numeric >= 0)
  OR (field_7405 IS NOT NULL AND field_7405::numeric <= 30 AND field_7405::numeric >= 0)
  OR (field_7406 IS NOT NULL AND field_7406::numeric <= 30 AND field_7406::numeric >= 0)
)
ORDER BY 剩餘天數::numeric ASC
```
Conditional formatting: < 7 days = red, 7–14 = orange, 15–30 = yellow.

### Card: 各單位預算執行率 (bar)
```sql
SELECT
  field_2757 as 單位,
  ROUND(SUM(field_3085::numeric) / NULLIF(SUM(field_2981::numeric),0) * 100, 1) as 執行率
FROM baserow_table_282
WHERE field_3093 = true AND field_2757 IS NOT NULL
  AND field_2981 IS NOT NULL AND field_2981 != '0'
GROUP BY field_2757
ORDER BY 執行率 DESC
```
viz: `{"graph.dimensions":["單位"],"graph.metrics":["執行率"]}`

### Card: 工程生命週期分布 (bar horizontal)
```sql
SELECT field_2759 as 工程階段, COUNT(*) as 工程數
FROM baserow_table_282
WHERE field_3093 = true
GROUP BY field_2759
ORDER BY CASE field_2759
  WHEN '設計規劃' THEN 1 WHEN '施工執行' THEN 2
  WHEN '已完工' THEN 3 WHEN '已結案' THEN 4 WHEN '已停止' THEN 5 ELSE 6 END
```

## Dashboard 2: 工程詳細監控

### Card: 工程清單明細表 (table, sortable)
```sql
SELECT
  field_2755 as 工程編號,
  field_2752 as 工程名稱,
  field_2757 as 單位,
  field_2759 as 目前階段,
  field_3191 as 進度狀態,
  field_3067 as 實際進度,
  field_3007 as 預定進度,
  field_3190 as 進度差值,
  field_3174 as 設計總預算,
  field_3193 as 總實支數,
  field_3194 as 總達成率,
  field_2987 as 廠商,
  field_2986 as 監工,
  field_2996 as 預定竣工日期,
  field_7404 as 竣工剩餘天數
FROM baserow_table_282
WHERE field_3093 = true
ORDER BY
  CASE field_3191 WHEN '落後' THEN 1 WHEN '注意' THEN 2 WHEN '正常' THEN 3 ELSE 4 END,
  field_7404::numeric ASC NULLS LAST
```

## Dashboard 3: 單位專屬儀表板

### Card: 本單位工程清單 (uses Metabase filter variable)
```sql
SELECT
  field_2752 as 工程名稱,
  field_2759 as 目前階段,
  field_3191 as 進度狀態,
  field_3067 as 實際進度,
  field_3174 as 設計總預算,
  field_3194 as 總達成率,
  field_7404 as 竣工剩餘天數
FROM baserow_table_282
WHERE field_3093 = true
  [[AND field_2757 = {{unit_filter}}]]
ORDER BY field_3191, field_7404::numeric ASC NULLS LAST
```
Add Metabase variable: `unit_filter` type = Text, optional = true.

## Dashboard 4: AI 稽核風險管理

### Card: 本月 AI 操作統計 (scalar)
```sql
SELECT COUNT(*) as action_count
FROM baserow_table_277
WHERE field_2735 >= CURRENT_DATE - INTERVAL '30 days'
```

### Card: 風險等級分布 (bar)
```sql
SELECT field_3208 as 風險等級, COUNT(*) as 件數
FROM baserow_table_277
WHERE field_2735 >= CURRENT_DATE - INTERVAL '30 days'
  AND field_3208 IS NOT NULL
GROUP BY field_3208
ORDER BY CASE field_3208 WHEN '極高' THEN 1 WHEN '高' THEN 2 WHEN '中' THEN 3 WHEN '低' THEN 4 END
```

### Card: 災害搶修未結案 (table)
```sql
SELECT
  field_2713 as 事件名稱,
  field_2717 as 災害類型,
  field_2718 as 嚴重程度,
  field_2719 as 通報時間,
  field_2722 as 狀態,
  field_2723 as 跟催截止日,
  field_2721 as 廠商
FROM baserow_table_276
WHERE field_2722 IN ('通報中','已派工','搶修中','跟催中')
ORDER BY CASE field_2718 WHEN '緊急' THEN 1 WHEN '高' THEN 2 WHEN '中' THEN 3 WHEN '低' THEN 4 END,
  field_2719 ASC
```

## Near-week Log Trend (line chart, 8 weeks)
```sql
SELECT
  DATE_TRUNC('week', field_3200) as 週次,
  field_3201 as 類型,
  COUNT(*) as 筆數
FROM baserow_table_326
WHERE field_3200 >= CURRENT_DATE - INTERVAL '8 weeks'
GROUP BY DATE_TRUNC('week', field_3200), field_3201
ORDER BY 週次 ASC
```

## Notes on formula field casting
Formula fields (field_3174, field_3190, field_3191 etc.) are stored as text in the generated column.
Always cast with `::numeric` when doing arithmetic or comparisons:
```sql
-- BAD: field_7404 <= 30  (may fail or give wrong result)
-- GOOD:
CAST(field_7404 AS numeric) <= 30
-- or
field_7404::numeric <= 30
```
