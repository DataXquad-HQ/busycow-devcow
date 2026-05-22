# Lark Base Provisioning via API

## When to use
When the pipeline's Lark app cannot get write access to an *existing* Base
(error code 91403 Forbidden), create a **new Base via API** instead.
Apps always have full write access to Bases they create.

## Step 1 — Get tenant access token

**IMPORTANT:** Use Python `requests`, not curl. Shell variable expansion
mangles secrets containing `+`, `=`, or other special chars, causing 9499 errors.

```python
import os, requests

resp = requests.post(
    'https://open.larksuite.com/open-apis/auth/v3/tenant_access_token/internal',
    json={'app_id': os.environ['FEISHU_APP_ID'], 'app_secret': os.environ['FEISHU_APP_SECRET']},
    timeout=10
)
token = resp.json()['tenant_access_token']
headers = {'Authorization': f'Bearer {token}', 'Content-Type': 'application/json'}
```

## Step 2 — Create Base

```python
r = requests.post(
    'https://open.larksuite.com/open-apis/bitable/v1/apps',
    headers=headers,
    json={'name': 'My Base Name', 'folder_token': ''}
)
base_token     = r.json()['data']['app']['app_token']
default_table  = r.json()['data']['app']['default_table_id']
base_url       = r.json()['data']['app']['url']
# Note: creation can take ~30-60s to respond
```

## Step 3 — Rename default table, create second table

```python
# Rename default table
requests.patch(
    f'https://open.larksuite.com/open-apis/bitable/v1/apps/{base_token}/tables/{default_table}',
    headers=headers, json={'name': 'Active Incidents'}
)

# Create second table
r = requests.post(
    f'https://open.larksuite.com/open-apis/bitable/v1/apps/{base_token}/tables',
    headers=headers, json={'table': {'name': 'Review Queue'}}
)
review_table = r.json()['data']['table_id']
```

## Step 4 — Add fields

Field type constants:
- TEXT = 1, NUMBER = 2, SINGLE_SELECT = 3, MULTI_SELECT = 4
- DATETIME = 5, CHECKBOX = 7, URL = 15

```python
for field_def in fields_list:
    payload = {'field_name': field_def['field_name'], 'type': field_def['type']}
    # NOTE: for DATETIME (type=5), do NOT pass 'property' — causes 1254084 DateFieldPropertyError
    requests.post(
        f'https://open.larksuite.com/open-apis/bitable/v1/apps/{base_token}/tables/{table_id}/fields',
        headers=headers, json=payload
    )
```

## Step 5 — Write test record to verify

```python
r = requests.post(
    f'https://open.larksuite.com/open-apis/bitable/v1/apps/{base_token}/tables/{table_id}/records',
    headers=headers,
    json={'fields': {'incident_id': 'TEST-001', 'status': 'OPEN'}}
)
assert r.json()['code'] == 0, f"Write failed: {r.text}"
```

## MTR-AVIS Base (created 2026-05-16)
- Base token: `AhBVb8Dgjags31slLvqjre5zpw7`
- Active Incidents table: `tbletwX3mWUsXfAb`
- Review Queue table: `tblia1ohADzZYSEu`
- URL: https://cjpg0xp67g6h.jp.larksuite.com/base/AhBVb8Dgjags31slLvqjre5zpw7
