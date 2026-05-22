# Lark Base API — Provisioning Reference

## Getting a Tenant Access Token

**Always use Python `requests`, never shell curl.** The app secret often contains special characters
that shell interpolation mangles, causing `code: 9499 Bad Request`.

```python
import requests, os

def get_tenant_token(app_id: str, app_secret: str, domain='open.larksuite.com') -> str:
    """Works for both open.larksuite.com and open.feishu.cn."""
    resp = requests.post(
        f'https://{domain}/open-apis/auth/v3/tenant_access_token/internal',
        json={'app_id': app_id, 'app_secret': app_secret},
        timeout=10
    )
    data = resp.json()
    if data.get('code') != 0:
        raise RuntimeError(f"Token error: {data}")
    return data['tenant_access_token']
```

## Creating a New Base (when existing Base is inaccessible)

If permission 91403 (Forbidden) persists after scope changes, create a fresh Base.
The app always has write access to Bases it creates.

```python
headers = {'Authorization': f'Bearer {token}', 'Content-Type': 'application/json'}

# Create Base
r = requests.post(
    f'https://open.larksuite.com/open-apis/bitable/v1/apps',
    headers=headers,
    json={'name': 'My Base Name', 'folder_token': ''}  # empty folder = personal space
)
base_token = r.json()['data']['app']['app_token']
default_table_id = r.json()['data']['app']['default_table_id']
base_url = r.json()['data']['app']['url']
```

## Renaming the Default Table

```python
requests.patch(
    f'https://open.larksuite.com/open-apis/bitable/v1/apps/{base_token}/tables/{default_table_id}',
    headers=headers,
    json={'name': 'Active Incidents'}
)
```

## Creating Additional Tables

```python
r = requests.post(
    f'https://open.larksuite.com/open-apis/bitable/v1/apps/{base_token}/tables',
    headers=headers,
    json={'table': {'name': 'Review Queue'}}
)
new_table_id = r.json()['data']['table_id']
```

## Adding Fields

Field type constants:
```python
TEXT=1, NUMBER=2, SINGLE_SELECT=3, MULTI_SELECT=4, DATETIME=5, CHECKBOX=7, URL=15
```

```python
# Standard field
requests.post(
    f'https://open.larksuite.com/open-apis/bitable/v1/apps/{base_token}/tables/{table_id}/fields',
    headers=headers,
    json={'field_name': 'incident_id', 'type': 1}
)

# ⚠️ Datetime field — do NOT include property dict (causes error 1254084)
requests.post(
    f'https://open.larksuite.com/open-apis/bitable/v1/apps/{base_token}/tables/{table_id}/fields',
    headers=headers,
    json={'field_name': 'detected_at', 'type': 5}  # bare type only, no property key
)
```

## Writing Records

```python
r = requests.post(
    f'https://open.larksuite.com/open-apis/bitable/v1/apps/{base_token}/tables/{table_id}/records',
    headers=headers,
    json={'fields': {
        'incident_id': 'INC-001',
        'severity': 'HIGH',
        'confidence_score': 0.92,
    }}
)
record_id = r.json()['data']['record']['record_id']
```

## Sending IM Messages

```python
import json
requests.post(
    'https://open.larksuite.com/open-apis/im/v1/messages?receive_id_type=chat_id',
    headers=headers,
    json={
        'receive_id': 'oc_xxxxxxxx',
        'msg_type': 'text',
        'content': json.dumps({'text': 'Hello from API'})
    }
)
```

## Pitfalls
- `code: 9499` from token endpoint → special chars in secret got mangled by shell; use Python requests
- `code: 91403` on write → app not granted editor access to the Base; create a new Base instead
- `code: 1254084` on datetime field creation → remove the `property` dict from the request
- Both `open.larksuite.com` and `open.feishu.cn` return the same token for dual-domain orgs
- The token expires in ~5400 seconds (~90 min); cache and refresh as needed
