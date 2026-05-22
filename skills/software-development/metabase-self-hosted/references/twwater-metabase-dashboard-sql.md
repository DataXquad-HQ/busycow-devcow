# TWWater AI — Metabase Dashboard SQL Reference

## Stack Context
- Baserow DB container: `twwater-ai-db-1` (IP varies — inspect at deploy time)
- Database: `baserow`
- Read-only user: `metabase_reader` / `MetabaseRead2026!`
- Metabase port: `3002`
- Dashboard ID: 2 (「工程預算執行報表」)
- Public Dashboard UUID: `0becf6f8-0b90-4a39-8cf0-6f84918afa2b`

## Field ID Quick Reference (database_table_282 = 工程管控)

| field_id | 中文名稱 | 類型 | 備註 |
|---|---|---|---|
| field_2752 | 工程名稱 | text | primary |
| field_2755 | 工程編號 | text | |
| field_2757 | 單位 | integer | single_select → JOIN database_selectoption field_id=2757 |
| field_2759 | 目前階段 | integer | single_select → JOIN database_selectoption field_id=2759 |
| field_2981 | 114年預算 | numeric | NT$ |
| field_2986 | 監工 | text | |
| field_2987 | 廠商 | text | |
| field_2996 | 預定竣工日期 | date | |
| field_3085 | 本年實支數 | numeric | 多數 null（原始資料未填）|
| field_3093 | 啟用 | char | 't' = active, 'f' = inactive |
| field_3174 | 設計總預算 | text | formula → cast ::numeric |
| field_3190 | 進度差值 | text | formula → cast ::numeric |
| field_3191 | 進度狀態 | text | formula 直接存文字：正常/注意/落後 |
| field_3193 | 總實支數 | text | formula → cast ::numeric |
| field_3194 | 總達成率 | text | formula 直接存文字 |
| field_7404 | 竣工到期剩餘 | text | formula → cast ::numeric (天數) |
| field_7405 | 驗收到期剩餘 | text | formula → cast ::numeric |
| field_7406 | 決算剩餘 | text | formula → cast ::numeric |

## select_option IDs (database_selectoption)

### field_2757 (單位)
| id | value |
|---|---|
| 1374 | 工務課 |
| 1375 | 北區服務所 |
| 1376 | 南區服務所 |
| 1377 | 廣興給水廠 |
| 1378 | 深溝給水廠 |
| 1379 | 總務室 |
| 1380 | 操作課 |

### field_2759 (目前階段)
| id | value |
|---|---|
| 1386 | 設計規劃 |
| 1387 | 施工執行 |
| 1388 | 已完工 |
| 1389 | 已結案 |
| 1390 | 已停止 |

## Working Dashboard SQL (Card ID → SQL)

### Card 29: 設計總預算（億元） [scalar]
```sql
SELECT ROUND(SUM(field_3174::numeric)/100000000, 2) as "設計總預算（億元）"
FROM database_table_282
WHERE field_3093 = 't' AND field_3174 IS NOT NULL
```
Result: 17.63 億元

### Card 30: 工程總數 [scalar]
```sql
SELECT COUNT(*) as "工程總數"
FROM database_table_282
WHERE field_3093 = 't'
```
Result: 204 筆

### Card 28: 各單位設計總預算（萬元）[bar chart]
```sql
SELECT s.value as "單位",
  ROUND(SUM(t.field_3174::numeric)/10000, 0) as "設計總預算（萬元）"
FROM database_table_282 t
JOIN database_selectoption s ON s.id = t.field_2757 AND s.field_id = 2757
WHERE t.field_3093 = 't' AND t.field_3174 IS NOT NULL
GROUP BY s.value
ORDER BY "設計總預算（萬元）" DESC
```
viz: `{"graph.dimensions": ["單位"], "graph.metrics": ["設計總預算（萬元）"]}`

### Card 27: 進度狀態分布 [pie]
```sql
SELECT field_3191 as "進度狀態", COUNT(*) as "工程數"
FROM database_table_282
WHERE field_3093 = 't' AND field_3191 IS NOT NULL
GROUP BY field_3191
```
viz: `{"pie.dimension": "進度狀態", "pie.metric": "工程數"}`

### Card 31: 工程預算明細（前20大）[table]
```sql
SELECT
  t.field_2752 as "工程名稱",
  s.value as "單位",
  ROUND(t.field_3174::numeric/10000, 0) as "設計總預算（萬元）",
  ROUND(t.field_2981::numeric/10000, 0) as "114年預算（萬元）",
  t.field_3191 as "進度狀態",
  t.field_7404 as "竣工剩餘天數"
FROM database_table_282 t
LEFT JOIN database_selectoption s ON s.id = t.field_2757 AND s.field_id = 2757
WHERE t.field_3093 = 't' AND t.field_3174 IS NOT NULL
ORDER BY t.field_3174::numeric DESC
LIMIT 20
```

## Dify 緊急災害填報 App
- App ID: `f11b6f2f-ebbe-4296-a02f-bdeb5ee4abdc`
- Public chat URL: `http://YOUR_VM_IP:8088/chat/f11b6f2f-ebbe-4296-a02f-bdeb5ee4abdc`
- API Key: `app-nCRZPoqwEqUymdgE8G0z7Dxt`
- Chat demo HTML: `/home/hunter_lin/projects/twwater-ai/output/demo_screenshots/dify_chat_demo.html`
