---
name: metabase-self-hosted
description: Deploy and operate Metabase Community Edition self-hosted — Docker Compose setup, PostgreSQL metadata DB, read-only data source user, Caddy routing, and Hermes cron scheduled-report workaround.
tags: [metabase, bi, dashboard, docker, postgresql, reporting, self-hosted]
related_skills: [baserow-schema-design, dify-self-hosted]
---

# Metabase CE Self-Hosted

## When to Load This Skill
- Deploying Metabase alongside an existing Docker Compose stack
- Connecting Metabase to a Baserow PostgreSQL backend
- Setting up BI dashboards for a no-code database
- Working around Metabase CE's missing scheduled-report feature
- Building SQL charts against Baserow's `baserow_table_{id}` / `field_{id}` schema

---

## Architecture (twwater-ai pattern)

```
Baserow (資料輸入 / Form view)
    ↕ same PostgreSQL instance
Metabase CE (Dashboard / Chart / PDF 匯出)   port 3002
    ↕
Hermes Agent cron (weekly screenshot → Feishu)
```

Baserow stores every table as `public.baserow_table_{table_id}` in PostgreSQL.
Fields are named `field_{field_id}`. formula fields are generated columns — SELECT directly.
single_select fields store the **value text** (not option ID).
link_row fields store a JSON array of row IDs — do NOT use as JOIN key.

---

## Step-by-Step Deployment

### 1. Create PostgreSQL objects (run BEFORE starting the container)

Run each statement as a **separate** `psql` call — `CREATE DATABASE` fails inside a transaction block:

```bash
# Replace DB_SERVICE with your docker-compose postgres service name (e.g. 'db', 'postgres')
DC="sudo docker compose exec DB_SERVICE psql -U postgres"

$DC -c "CREATE DATABASE metabase ENCODING 'UTF8' TEMPLATE template0;"
$DC -c "CREATE USER metabase_app WITH PASSWORD 'Metabase2026!';"
$DC -c "GRANT ALL PRIVILEGES ON DATABASE metabase TO metabase_app;"
$DC -d metabase -c "GRANT ALL ON SCHEMA public TO metabase_app;"
$DC -d metabase -c "GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO metabase_app;"
$DC -d metabase -c "ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO metabase_app;"
$DC -d metabase -c "ALTER DATABASE metabase OWNER TO metabase_app;"
```

**⚠️ `permission denied for schema public` on first boot** — the most common failure mode.
`GRANT ALL PRIVILEGES ON DATABASE` alone is NOT enough on PostgreSQL 15+.
You MUST also grant SCHEMA + TABLE + DEFAULT PRIVILEGES + ALTER OWNER (all four above).
If Metabase exits with this error, run the four schema-level grants and restart the container.

### 2. Create read-only user for data source

```bash
DC="sudo docker compose exec DB_SERVICE psql -U postgres"
DATADB="your_baserow_db_name"  # e.g. 'baserow' or 'gx'

$DC -c "CREATE USER metabase_reader WITH PASSWORD 'MetabaseRead2026!';"
$DC -d $DATADB -c "GRANT CONNECT ON DATABASE $DATADB TO metabase_reader;"
$DC -d $DATADB -c "GRANT USAGE ON SCHEMA public TO metabase_reader;"
# Grant SELECT on all existing baserow_table_* tables:
$DC -d $DATADB -c "
DO \$\$
DECLARE r RECORD;
BEGIN
  FOR r IN SELECT tablename FROM pg_tables
           WHERE schemaname='public' AND tablename LIKE 'baserow_table_%'
  LOOP
    EXECUTE 'GRANT SELECT ON TABLE public.' || quote_ident(r.tablename) || ' TO metabase_reader';
  END LOOP;
END;
\$\$;"
# Grant SELECT on future tables:
$DC -d $DATADB -c "ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO metabase_reader;"
```

### 3. docker-compose.yml snippet

```yaml
metabase:
  image: metabase/metabase:v0.50.36
  container_name: twwater-metabase
  restart: unless-stopped
  ports:
    - "3002:3000"   # 3001 occupied by dify-web in twwater-ai stack
  environment:
    MB_DB_TYPE: postgres
    MB_DB_DBNAME: metabase      # separate metadata DB — NOT the data source DB
    MB_DB_PORT: 5432
    MB_DB_USER: metabase_app
    MB_DB_PASS: ${METABASE_DB_PASSWORD:-Metabase2026!}
    MB_DB_HOST: db              # docker-compose service name — 'db' in twwater-ai
    MB_JETTY_HOST: 0.0.0.0
    MB_JETTY_PORT: 3000
    JAVA_TIMEZONE: Asia/Taipei
    MB_TIMEZONE: Asia/Taipei
    JAVA_OPTS: "-Xmx1500m -Xms512m"
  volumes:
    - metabase_data:/metabase-data
  depends_on:
    db:
      condition: service_healthy
  healthcheck:
    test: ["CMD", "curl", "-f", "http://localhost:3000/api/health"]
    interval: 30s
    timeout: 15s
    retries: 5
    start_period: 180s
  networks:
    - app-network

volumes:
  metabase_data:
```

**Port conflicts in twwater-ai stack:** 80 (Caddy), 3001 (dify-web), 5432 (PostgreSQL), 6333 (Qdrant), 6379 (Redis), 8088 (Dify), 8089 (Baserow). Use `3002`.

**DB hostname:** In twwater-ai the postgres service is named `db`. Generic stacks often name it `postgres`. Always check the compose file before setting `MB_DB_HOST`.

### 4. First-run health check

```bash
# Startup takes 1-3 minutes (Liquibase migrations)
for i in $(seq 1 20); do
  sleep 10
  HTTP=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:3002/api/health)
  echo "[${i}0s] $HTTP"
  [ "$HTTP" = "200" ] && echo "✅ Ready" && break
done
```

### 5. First-run UI setup

1. Open `http://<host>:3002`
2. Create admin account (e.g. `admin@twwater.ai`)
3. **Add data source** → PostgreSQL:
   - Host: `db` (or the compose service name, NOT `localhost`)
   - Port: `5432`
   - Database: `baserow` (or your Baserow DB name)
   - Username: `metabase_reader`
   - Password: `MetabaseRead2026!`
4. Skip "Add sample data"

---

## Caddy Routing

```caddyfile
metabase.your-domain.com {
    reverse_proxy localhost:3002 {
        header_up X-Real-IP {remote_host}
        header_up X-Forwarded-Proto {scheme}
    }
    encode gzip
}
```

---

## Writing SQL in Metabase against Baserow

### ⚠️ CRITICAL: Baserow actual table naming in PostgreSQL

Baserow does NOT store data as `baserow_table_{id}`. The actual PostgreSQL table name is **`database_table_{id}`**.

```sql
-- WRONG (assumed naming — will get "relation does not exist")
SELECT * FROM baserow_table_282

-- CORRECT (actual Baserow PostgreSQL naming)
SELECT * FROM database_table_282
```

Verify before writing any SQL:
```bash
sudo docker exec <db_container> psql -U postgres -d baserow -c \
  "SELECT tablename FROM pg_tables WHERE schemaname='public' AND tablename LIKE 'database_table_%' ORDER BY tablename LIMIT 5;"
```

### ⚠️ CRITICAL: single_select fields store integer IDs, not text

Single-select fields in `database_table_{id}` store the **option ID (integer)**, not the option value text. You must JOIN to `database_selectoption` to get the human-readable value.

```sql
-- WRONG (will fail: invalid input syntax for type integer)
WHERE field_2759 = '施工執行'

-- CORRECT — join to resolve text
JOIN database_selectoption s ON s.id = t.field_2759 AND s.field_id = 2759
WHERE s.value = '施工執行'

-- CORRECT — get text value in SELECT
SELECT s.value as "單位"
FROM database_table_282 t
JOIN database_selectoption s ON s.id = t.field_2757 AND s.field_id = 2757
```

Grant `metabase_reader` access to this table too:
```bash
sudo docker exec <db_container> psql -U postgres -d baserow -c \
  "GRANT SELECT ON database_selectoption TO metabase_reader;"
```

### ⚠️ CRITICAL: boolean fields store 't'/'f' char, not true/false

Baserow boolean fields in PostgreSQL store character `'t'` and `'f'`, not SQL boolean `true`/`false`.

```sql
-- WRONG
WHERE field_3093 = true

-- CORRECT
WHERE field_3093 = 't'
```

### ⚠️ CRITICAL: Multiple PostgreSQL containers — connect to the RIGHT one

In a multi-stack environment (e.g. GX-GeoShare + TWWater on the same VM), there may be multiple PostgreSQL containers. The Metabase data source must point to the container holding YOUR Baserow data, not any other postgres on the host.

Identify the correct container IP:
```bash
sudo docker inspect <correct_db_container> --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}'
# Use this IP in Metabase DB connection details (not 'localhost', not the wrong container name)
```

If Metabase was connected to the wrong DB, update via API:
```python
requests.put(f"{MB}/api/database/{db_id}", headers=mh, json={
    "engine": "postgres",
    "name": "台水 Baserow 資料庫",
    "details": {"host": "<correct_ip>", "port": 5432, "dbname": "baserow",
                 "user": "metabase_reader", "password": "MetabaseRead2026!", "ssl": False}
})
requests.post(f"{MB}/api/database/{db_id}/sync_schema", headers=mh)
```

### ⚠️ CRITICAL: Grant must cover `database_table_*`, not `baserow_table_*`

Earlier documentation said grant SELECT on `baserow_table_%`. This is wrong — the real pattern is `database_table_%`.

```bash
# CORRECT grant loop
sudo docker exec <db_container> psql -U postgres -d baserow -c "
DO \$\$
DECLARE r RECORD;
BEGIN
  FOR r IN SELECT tablename FROM pg_tables
           WHERE schemaname='public' AND tablename LIKE 'database_table_%'
  LOOP
    EXECUTE 'GRANT SELECT ON TABLE public.' || quote_ident(r.tablename) || ' TO metabase_reader';
  END LOOP;
END;
\$\$;"
```

### Field naming
- Tables: **`database_table_{id}`** (NOT `baserow_table_{id}`) — verify with `pg_tables` query above
- Fields: `field_{id}` — get IDs from `GET /api/database/fields/table/{id}/`
- Set display aliases in Metabase field settings (or use AS in SQL)

### Type patterns
```sql
-- boolean (啟用/is_active) — stored as char 't'/'f', NOT SQL boolean
WHERE field_3093 = 't'

-- single_select — stores INTEGER option ID, must JOIN database_selectoption
JOIN database_selectoption s ON s.id = t.field_2759 AND s.field_id = 2759
WHERE s.value = '施工執行'

-- formula fields (generated columns — SELECT directly, no special handling)
SELECT field_3174 as total_budget FROM baserow_table_282

-- date arithmetic
WHERE field_3200 >= CURRENT_DATE - INTERVAL '7 days'

-- NULL-safe number (formula fields may be NULL when source fields are NULL)
COALESCE(field_7404, 0) as days_remaining
```

### link_row fields — do NOT JOIN on them
Link row fields (`field_3199`, etc.) store a JSON array of row IDs. Do not use them as FK.
Query the related table independently:
```sql
-- WRONG
JOIN baserow_table_326 ON field_3199::jsonb @> to_jsonb(id)

-- CORRECT — query log table directly
SELECT field_3198 as project_id, field_3200 as date, field_3202 as content
FROM baserow_table_326 WHERE field_3200 >= CURRENT_DATE - INTERVAL '8 weeks'
```

---

## Scheduled Reports Workaround (Metabase CE has no scheduling)

Metabase CE does NOT include scheduled email/Slack reports (paid feature only).

**Hermes cron approach:**
1. In Metabase: Settings → Public Sharing → enable, get public dashboard URL
2. Create a Hermes cron job:
```
schedule: 0 8 * * 1   (every Monday 08:00 — note: server is UTC, Taiwan = UTC+8, so use 0 0 * * 1)
prompt: "Open http://<host>:3002/public/dashboard/<uuid>, take a screenshot, send to Feishu"
toolsets: ["browser"]
```

Or use a Python script with Playwright:
```python
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.goto("http://localhost:3002/public/dashboard/<uuid>")
    page.wait_for_timeout(3000)
    page.screenshot(path="/tmp/weekly_report.png", full_page=True)
    browser.close()
# then send /tmp/weekly_report.png to Feishu via Hermes
```

---

## Pitfalls

1. **`permission denied for schema public`** — most common startup failure. See Step 1 above for the full fix. Root cause: PostgreSQL 15 changed default schema privileges; database-level grants no longer imply schema access.

2. **`CREATE DATABASE` in transaction block** — fails when batching multiple SQL statements in one `psql -c "stmt1; stmt2"` call. Always run `CREATE DATABASE` in its own separate shell invocation.

3. **Wrong `MB_DB_HOST`** — must be the Docker Compose service name, not `localhost` or `127.0.0.1`. Container cannot reach host via localhost; use the service name so Docker DNS resolves it.

4. **Port 3000/3001 conflicts** — Metabase defaults to 3000. Check what's on 3001 (dify-web in twwater-ai). Use 3002 for twwater-ai deployments.

5. **Startup takes 2-3 minutes** — Liquibase runs DB migrations on first launch. The health endpoint returns 000 until migrations complete. Do not restart the container during this window.

6. **Metabase metadata DB ≠ data source DB** — Metabase needs its own database (`metabase`) for internal state. Never point `MB_DB_DBNAME` at your Baserow database — it will corrupt Baserow's tables.

7. **metabase_reader can't see new Baserow tables** — `ALTER DEFAULT PRIVILEGES` only covers tables created by `postgres` user going forward. If Baserow creates tables as a different user, re-run the GRANT SELECT loop after adding new Baserow tables.

8. **GCP firewall blocks all custom ports** — Metabase on 3002, Dify on 8088, Baserow on 8089 are all unreachable from the internet after deployment until you add a GCP firewall rule. `gcloud compute firewall-rules create` requires `compute.firewalls.create` IAM — often missing on developer accounts. Fix via GCP Console: VPC → Firewall → Create rule → TCP: 8088,8089,3002 → source: 0.0.0.0/0. Symptom: `localhost:3002` returns 200 from VM but browser times out from outside.

9. **Formula fields need `::numeric` cast in SQL** — Formula fields are stored as text in PostgreSQL even when the formula produces a number. Comparisons like `field_7404 <= 30` silently use text ordering. Always cast: `field_7404::numeric <= 30` or `CAST(field_7404 AS numeric)`. Also: formula fields may be NULL when their source fields are NULL — use `NULLIF` guards in aggregation: `SUM(field_3085::numeric) / NULLIF(SUM(field_2981::numeric), 0)`.

10. **Building Dashboards via CrewAI API tool** — when using a CrewAI agent with a `metabase_api` tool to build dashboards programmatically:
    - Step 1 (setup) may fail if Metabase was already set up — check for `setup-token` in `/api/session/properties` first; if missing, skip to login
    - Dashboard card layout uses `row`/`col`/`size_x`/`size_y` in the cards array passed to `POST /api/dashboard/{id}/cards`
    - Public sharing: `POST /api/dashboard/{id}/public_link` returns `{"uuid":"..."}` → public URL = `/public/dashboard/{uuid}`
    - Always call `POST /api/database/{id}/sync_schema` after connecting a new database and wait 15s before building cards, or field metadata will be missing

---

## References
- See `baserow-schema-design/references/metabase-baserow-integration.md` for Baserow-specific query patterns and field alias JSON
- See `baserow-schema-design/references/twwater-metabase-dashboard-sql.md` for complete dashboard SQL (4 dashboards, field_id quick reference)
- See `baserow-schema-design/references/baserow-dashboard-alternatives.md` for BI tool comparison (Metabase vs Superset vs Redash vs Grafana)
