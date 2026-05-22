# Metabase + Baserow Integration Pattern

## Architecture

```
Baserow (資料輸入 / 廠商填報)
    ↕ same PostgreSQL
Metabase CE (Dashboard / Chart / PDF 匯出)
    ↕
Hermes Agent cron (排程截圖 → Feishu)
```

Baserow stores every table as `public.baserow_table_{id}` in PostgreSQL.
Fields are named `field_{id}`. Metabase connects directly to the same PG instance
using a **read-only user** — never the Baserow admin credentials.

---

## Read-only PostgreSQL User (run once)

```sql
\c gx   -- the Baserow database

CREATE USER metabase_reader WITH PASSWORD 'your_readonly_password';
GRANT CONNECT ON DATABASE gx TO metabase_reader;
GRANT USAGE ON SCHEMA public TO metabase_reader;

-- Grant SELECT on all existing baserow_table_* tables
DO $$
DECLARE r RECORD;
BEGIN
  FOR r IN SELECT tablename FROM pg_tables
           WHERE schemaname = 'public' AND tablename LIKE 'baserow_%'
  LOOP
    EXECUTE 'GRANT SELECT ON TABLE public.' || quote_ident(r.tablename) || ' TO metabase_reader';
  END LOOP;
END $$;

-- Grant SELECT on future tables automatically
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO metabase_reader;
```

---

## Docker Compose Snippet (port 3000, avoids 80/5432/6379/8088/8089/6333)

```yaml
metabase:
  image: metabase/metabase:v0.48.6
  container_name: twwater-metabase
  restart: unless-stopped
  ports:
    - "3000:3000"
  environment:
    MB_DB_TYPE: postgres
    MB_DB_DBNAME: metabase        # separate metadata DB — do NOT use gx
    MB_DB_PORT: 5432
    MB_DB_USER: metabase_app
    MB_DB_PASS: ${METABASE_DB_PASSWORD}
    MB_DB_HOST: postgres          # Docker service name
    MB_JETTY_HOST: 0.0.0.0
    JAVA_TIMEZONE: Asia/Taipei
    MB_TIMEZONE: Asia/Taipei
    JAVA_OPTS: "-Xmx2g -Xms1g"
  volumes:
    - metabase-data:/metabase-data
  depends_on:
    postgres:
      condition: service_healthy
  healthcheck:
    test: ["CMD", "curl", "-f", "http://localhost:3000/api/health"]
    interval: 30s
    timeout: 10s
    retries: 3
    start_period: 120s
```

Also create the `metabase` metadata DB before first launch:
```sql
CREATE DATABASE metabase ENCODING 'UTF8' TEMPLATE template0;
CREATE USER metabase_app WITH PASSWORD 'secure_password';
GRANT ALL PRIVILEGES ON DATABASE metabase TO metabase_app;
\c metabase
GRANT ALL ON SCHEMA public TO metabase_app;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO metabase_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO metabase_app;
ALTER DATABASE metabase OWNER TO metabase_app;
```

**⚠️ CRITICAL: `permission denied for schema public` on first start**

If Metabase exits immediately with `org.postgresql.util.PSQLException: ERROR: permission denied for schema public`,
it means `metabase_app` was created but not granted schema-level write access.
The `GRANT ALL PRIVILEGES ON DATABASE metabase` alone is NOT enough on PostgreSQL 15+.
You must also run the four additional GRANTs above (SCHEMA, ALL TABLES, DEFAULT PRIVILEGES, ALTER OWNER).

Run these in the container:
```bash
sudo docker compose exec db psql -U postgres -d metabase -c "GRANT ALL ON SCHEMA public TO metabase_app;"
sudo docker compose exec db psql -U postgres -d metabase -c "GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO metabase_app;"
sudo docker compose exec db psql -U postgres -d metabase -c "ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO metabase_app;"
sudo docker compose exec db psql -U postgres -d metabase -c "ALTER DATABASE metabase OWNER TO metabase_app;"
sudo docker restart <metabase_container>
```

**Port note for twwater-ai stack:** `3001` is occupied by `dify-web`. Use `3002:3000` for Metabase.

**DB service name:** In twwater-ai docker-compose the PostgreSQL service is named `db`, not `postgres`.
Set `MB_DB_HOST: db` (not `MB_DB_HOST: postgres`).

**CREATE DATABASE must run outside a transaction block** — run each SQL statement in a separate `docker compose exec db psql` call, not as a semicolon-separated batch. The `CREATE DATABASE` command fails with `cannot run inside a transaction block` when batched.

---

## Caddy Routing

```caddyfile
metabase.twwater.ai {
    reverse_proxy localhost:3000 {
        header_up X-Real-IP {remote_host}
        header_up X-Forwarded-Proto {scheme}
    }
    encode gzip
}
```

---

## Metabase CE Limitation: No Scheduled Reports

Metabase Community Edition does NOT support scheduled email reports (paid feature).

**Workaround via Hermes cron:**
1. Enable public dashboards in Metabase (Settings → Public Sharing)
2. Get the public dashboard URL
3. Hermes cron uses Playwright to screenshot the dashboard and sends to Feishu

```python
# Hermes cron prompt (weekly Monday 08:00 Asia/Taipei):
# "Open http://YOUR_VM_IP:3000/public/dashboard/<uuid>,
#  screenshot it, send to Feishu channel twwater-ai group"
```

---

## Baserow Formula Fields in PostgreSQL

Baserow formula fields are stored as **generated columns** in PostgreSQL.
They can be `SELECT`ed directly in Metabase SQL queries — no special handling needed.

```sql
-- Example: field_3174 = 設計總預算 (formula: sum of budget fields)
SELECT field_2752 as project_name, field_3174 as total_budget
FROM baserow_table_282
WHERE field_3093 = true;  -- field_3093 = 啟用 (boolean)
```

## Baserow link_row Fields in PostgreSQL

Link row fields store a **JSON array of row IDs**, not a foreign key.
Do NOT use them as JOIN keys in Metabase SQL — use the referenced table directly instead.

```sql
-- WRONG: trying to join on link_row field
SELECT * FROM baserow_table_282 b
JOIN baserow_table_326 p ON p.id = ANY(b.field_3199::int[])  -- fragile

-- BETTER: query the log table independently
SELECT field_3198 as work_id, field_3200 as log_date, field_3201 as log_type
FROM baserow_table_326
WHERE field_3200 >= CURRENT_DATE - INTERVAL '8 weeks';
```

## single_select Fields in PostgreSQL

Baserow single_select fields store the **option value text** (not the option ID).
Use direct string comparison in WHERE clauses:

```sql
WHERE field_2759 = '施工執行'   -- correct
WHERE field_2759 = 2            -- wrong (that's the option ID in the UI, not in PG)
```

---

## Field Alias JSON for Metabase (field_id → Chinese label)

Metabase allows setting display names per field. Store the mapping as a reference:

```json
{
  "baserow_table_282": {
    "field_2752": "工程名稱",
    "field_2755": "工程編號",
    "field_2757": "單位",
    "field_2759": "目前階段",
    "field_3191": "進度狀態",
    "field_3067": "實際進度(%)",
    "field_3007": "預定進度(%)",
    "field_3190": "進度差值",
    "field_3174": "設計總預算",
    "field_3193": "總實支數",
    "field_3194": "預算執行率(%)",
    "field_2987": "廠商",
    "field_2986": "監工",
    "field_2996": "預定竣工日",
    "field_7404": "竣工剩餘天數",
    "field_7405": "驗收剩餘天數",
    "field_7406": "決算剩餘天數"
  }
}
```
