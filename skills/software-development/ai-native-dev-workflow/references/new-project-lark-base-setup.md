# New Project — Lark Base Setup Pattern

Use this when provisioning a fresh Lark Base for a new project.

## Get Tenant Access Token (always use Python, not curl)

Shell special chars in `FEISHU_APP_SECRET` mangle curl interpolation (returns `code: 9499`). Always use Python:

```bash
source ~/.hermes/.env
python3 -c "
import requests, os
resp = requests.post(
    'https://open.larksuite.com/open-apis/auth/v3/tenant_access_token/internal',
    json={'app_id': os.environ['FEISHU_APP_ID'], 'app_secret': os.environ['FEISHU_APP_SECRET']}
)
import json; print(json.dumps(resp.json()))
"
```

Returns `tenant_access_token` (valid ~7200s).

## Create the Base

```python
import requests

TOKEN = "<tenant_access_token>"
headers = {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"}

resp = requests.post(
    "https://open.larksuite.com/open-apis/bitable/v1/apps",
    headers=headers,
    json={"name": "My Project Tracker", "folder_token": ""}
)
r = resp.json()
APP_TOKEN = r["data"]["app"]["app_token"]
DEFAULT_TABLE = r["data"]["app"]["default_table_id"]
BASE_URL = r["data"]["app"]["url"]
print(APP_TOKEN, DEFAULT_TABLE, BASE_URL)
```

The app always has write access to Bases it creates — no permission issues.

## Rename Default Table + Create Additional Tables

```python
base = f"https://open.larksuite.com/open-apis/bitable/v1/apps/{APP_TOKEN}"

# Rename the auto-created default table
requests.patch(f"{base}/tables/{DEFAULT_TABLE}", headers=headers, json={"name": "Sprints"})

# Create additional tables
table_ids = {"Sprints": DEFAULT_TABLE}
for tname in ["Tasks", "Test Results", "Review Notes"]:
    resp = requests.post(f"{base}/tables", headers=headers, json={"table": {"name": tname}})
    r = resp.json()
    table_ids[tname] = r.get("data", {}).get("table_id", "")
    print(f"{tname}: code={r.get('code')} id={table_ids[tname]}")
```

## Pitfalls

### Error 1254013 `TableNameDuplicated` is a false alarm
When creating multiple tables in sequence, a second call for the same name may return `1254013 TableNameDuplicated` even though the first call actually succeeded. **Always verify by listing tables** before retrying:

```python
resp = requests.get(f"{base}/tables", headers=headers)
for t in resp.json().get("data", {}).get("items", []):
    print(t["name"], t["table_id"])
```

If the table is in the list, the creation succeeded — `1254013` was a spurious error.

### Standard table set for AI-native dev projects
| Table | Purpose |
|-------|---------|
| Sprints | Sprint metadata, status, go/no-go decisions |
| Tasks | Individual task tracking per sprint |
| Test Results | pytest pass/fail counts per sprint |
| Review Notes | Code review verdict per sprint |

## Save to .env.example

```bash
LARK_BASE_APP_TOKEN=<APP_TOKEN>
LARK_BASE_URL=<BASE_URL>
LARK_TABLE_SPRINTS=<id>
LARK_TABLE_TASKS=<id>
LARK_TABLE_TEST_RESULTS=<id>
LARK_TABLE_REVIEW_NOTES=<id>
```
