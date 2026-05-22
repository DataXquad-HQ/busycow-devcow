---
name: lark-base-api
description: "Lark/Feishu Base (Bitable) API: create bases, tables, fields, and records programmatically. Covers auth, provisioning, write permissions, and common field-type pitfalls."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos]
metadata:
  hermes:
    tags: [lark, feishu, bitable, base, api, python, requests]
    related_skills: [ai-native-dev-workflow, himalaya]
---

# Lark Base API

Programmatically create and manage Lark/Feishu Bitable (Base) apps, tables, fields, and records.  
Use this when: pipeline integration needs a Base, existing Base is inaccessible (permissions/org), or you need to provision a new Base from scratch.

---

## Critical: Always Use Python `requests`, Never `curl`

**Shell `curl` breaks on Lark app secrets.** Lark app secrets contain special characters (`$`, `!`, `&`, etc.) that shell-interpolate or get mangled when `curl -d "{...\"$APP_SECRET\"...}"` is invoked. The result is a silent `code: 9499 Bad Request` with no helpful error message.

```bash
# ❌ BROKEN — shell mangles special chars in secret
curl -X POST ".../auth/v3/tenant_access_token/internal" \
  -d "{\"app_id\": \"$APP_ID\", \"app_secret\": \"$APP_SECRET\"}"

# ✅ CORRECT — python requests handles strings as-is, no escaping issues
python3 << 'PYEOF'
import os, requests
resp = requests.post(
    "https://open.larksuite.com/open-apis/auth/v3/tenant_access_token/internal",
    json={"app_id": os.environ["FEISHU_APP_ID"], "app_secret": os.environ["FEISHU_APP_SECRET"]},
    timeout=10
)
print(resp.json())
PYEOF
```

Diagnosis: if `curl` returns `code: 9499` but `len($APP_SECRET)` is correct and first 4 chars look right, the issue is shell escaping. Switch to Python immediately.

---

## Auth: Tenant Access Token

```python
import os, requests

def get_token(domain="larksuite.com"):
    resp = requests.post(
        f"https://open.{domain}/open-apis/auth/v3/tenant_access_token/internal",
        json={"app_id": os.environ["FEISHU_APP_ID"], "app_secret": os.environ["FEISHU_APP_SECRET"]},
        timeout=10
    )
    data = resp.json()
    assert data["code"] == 0, f"Auth failed: {data}"
    return data["tenant_access_token"]
```

**Domain selection:**
- `FEISHU_DOMAIN=lark` in `~/.hermes/.env` → use `open.larksuite.com`
- `FEISHU_DOMAIN=feishu` → use `open.feishu.cn`
- Both domains return the **same token** for cross-region apps — check which works in prod

Token expiry: ~2 hours. Re-request before long scripts.

---

## Create a Base App

```python
token = get_token()
headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

r = requests.post(
    "https://open.larksuite.com/open-apis/bitable/v1/apps",
    headers=headers,
    json={"name": "My App Name", "folder_token": ""}  # folder_token="" = My Space root
)
# Returns: app_token, default_table_id, url
app_token = r.json()["data"]["app"]["app_token"]
default_table_id = r.json()["data"]["app"]["default_table_id"]
base_url = r.json()["data"]["app"]["url"]
```

**Note:** Every new Base comes with one default table. Rename it rather than creating a fresh one.

---

## Rename a Table

```python
requests.patch(
    f"https://open.larksuite.com/open-apis/bitable/v1/apps/{app_token}/tables/{table_id}",
    headers=headers,
    json={"name": "Active Incidents"}
)
```

---

## Create Additional Tables

```python
r = requests.post(
    f"https://open.larksuite.com/open-apis/bitable/v1/apps/{app_token}/tables",
    headers=headers,
    json={"table": {"name": "Review Queue"}}
)
new_table_id = r.json()["data"]["table_id"]
```

---

## Add Fields

### Field Type Constants

| Type | Code | Notes |
|---|---|---|
| Text | 1 | Multi-line text |
| Number | 2 | Float; use for confidence scores |
| Single Select | 3 | |
| Multi Select | 4 | |
| **DateTime** | **5** | **See pitfall below** |
| Checkbox | 7 | |
| Email | 11 | |
| Phone | 13 | |
| URL | 15 | |

### Adding Fields (Standard)

```python
def add_field(table_id, field_name, field_type, property=None):
    payload = {"field_name": field_name, "type": field_type}
    if property:
        payload["property"] = property
    r = requests.post(
        f"https://open.larksuite.com/open-apis/bitable/v1/apps/{app_token}/tables/{table_id}/fields",
        headers=headers,
        json=payload
    )
    return r.json()
```

### ⚠️ DateTime Fields: Create WITHOUT `property`

`DateFieldPropertyError (code 1254084)` is thrown when you pass `property` (including `date_format` or `display_timezone`) during field creation. Create the field bare — timezone/format can be set afterward:

```python
# ❌ BROKEN — DateFieldPropertyError
add_field(table_id, "detected_at", 5, property={"date_format": "YYYY-MM-DD HH:mm", "display_timezone": "Asia/Hong_Kong"})

# ✅ CORRECT — create without property
add_field(table_id, "detected_at", 5)
```

---

## Write Records

```python
r = requests.post(
    f"https://open.larksuite.com/open-apis/bitable/v1/apps/{app_token}/tables/{table_id}/records",
    headers=headers,
    json={"fields": {
        "incident_id": "INC-001",
        "status": "OPEN",
        "confidence_score": 0.92,
        "notify_sent": True,
    }}
)
record_id = r.json()["data"]["record"]["record_id"]
```

---

## Read Records

```python
r = requests.get(
    f"https://open.larksuite.com/open-apis/bitable/v1/apps/{app_token}/tables/{table_id}/records",
    headers=headers,
    params={"page_size": 100}
)
records = r.json()["data"]["items"]
```

---

## Delete a Record

```python
requests.delete(
    f"https://open.larksuite.com/open-apis/bitable/v1/apps/{app_token}/tables/{table_id}/records/{record_id}",
    headers=headers
)
```

---

## Full Provisioning Pattern (New Base from Scratch)

Complete sequence for MTR-AVIS style setups:

```
1. get_token()
2. POST /bitable/v1/apps  → app_token + default_table_id
3. PATCH rename default table → "Active Incidents"
4. POST /tables  → "Review Queue" table_id
5. For each table: POST /fields for each field (datetime: no property)
6. Write test record to Active Incidents
7. Write test record to Review Queue
8. Verify both returned code=0
9. Delete test records
10. Save tokens to project .env
```

See `references/mtr-avis-base-provision.md` for the exact field schema used in the MTR-AVIS project.

---

## Scope Requirements (App Permissions)

For write operations, the app needs `bitable:app` write scope. If you get `code: 91403 Forbidden`:

**Option A (fast fix):** Open the Base URL → Share → add app → set "Can Edit"
**Option B (proper fix):** Lark Developer Console → App → Permissions → add `bitable:app` write scope → publish new version → tenant admin approves

**Option B may still return 91403** even after republishing and admin approval if the Base was created before the app had write scope, or if the Base owner never granted editor access to the app. In practice, **Option B rarely unblocks existing Bases** — it only helps for Bases created after the scope was granted.

**If both options fail → create a new Base via API.** An app always has write access to Bases it creates itself. This is the most reliable path and takes ~60s total (see Full Provisioning Pattern below).

---

## Fetching Feishu Files & Docs from VM (no Feishu comment context)

`feishu_doc_read` only works inside a Feishu comment context. From scripts/terminal on the VM, use direct HTTP:

```python
import urllib.request, json, os

# Load credentials
with open('/home/hunter_lin/.hermes/.env') as f:
    for line in f:
        if '=' in line and not line.startswith('#'):
            k, v = line.strip().split('=', 1); os.environ[k] = v

# Get token (use larksuite.com when FEISHU_DOMAIN=lark)
base = 'https://open.larksuite.com'
data = json.dumps({'app_id': os.environ['FEISHU_APP_ID'],
                   'app_secret': os.environ['FEISHU_APP_SECRET']}).encode()
req = urllib.request.Request(f'{base}/open-apis/auth/v3/tenant_access_token/internal',
    data=data, headers={'Content-Type': 'application/json'})
token = json.loads(urllib.request.urlopen(req).read())['tenant_access_token']

# Download Excel/file: GET /open-apis/drive/v1/files/<file_token>/download
# Read Docx text:      GET /open-apis/docx/v1/documents/<doc_token>/raw_content
#                      → response['data']['content']
```

Token from `FEISHU_APP_ID` + `FEISHU_APP_SECRET` env vars. Domain MUST be `open.larksuite.com` (not `open.feishu.cn`) when `FEISHU_DOMAIN=lark`.

## Pitfalls

1. **`curl` + Lark app secret = `code: 9499`** — always use Python `requests`; special chars in secrets break shell interpolation silently
2. **URL field value must be an object, not a plain string** — `code: 1254068 URLFieldConvFail` when you pass a plain string to a URL-type field:
   ```python
   # WRONG — 1254068 URLFieldConvFail
   fields["Link"] = "https://example.com/file/TOKEN"
   # CORRECT
   fields["Link"] = {"link": "https://example.com/file/TOKEN", "text": "display label"}
   ```
2. **DateTime field `property` causes `DateFieldPropertyError (1254084)`** — create datetime fields with type=5 and no `property` key
3. **URL field (type=15) requires object format, not plain string** — `{"link": "https://...", "text": "display label"}`. Plain string → `code: 1254068 URLFieldConvFail`. Applies to all URL-type fields.
4. **Record fields with None/empty/[] values cause 4xx** — always filter: `fields = {k: v for k, v in fields.items() if v not in (None, "", [])}`
3. **Base creation takes ~55 seconds** — it's slow; run with sufficient timeout (90s+) or in background. The POST returns only after the Base is fully provisioned.
4. **`folder_token: ""`** puts the Base in the app's default space (My Space root) — pass a real folder token to control placement
5. **Table rename vs create** — every new Base has one pre-created table; rename it rather than deleting and creating
6. **`91403 Forbidden`** even with correct scope — the app must also be added as an editor on the specific Base (sharing dialog), OR the app must own the Base (create it via API)
7. **Token expiry mid-script** — tokens last ~2h; for long provisioning scripts, re-request a token at the start of each major section
8. **URL field requires object, not plain string** — passing a plain URL string to a URL-type field (type=15) returns `code: 1254068 URLFieldConvFail` with no helpful message. Always use the object format:
   ```python
   # ❌ BROKEN — returns 1254068 URLFieldConvFail
   fields["Feishu File Link"] = "https://example.com/file/TOKEN"

   # ✅ CORRECT
   fields["Feishu File Link"] = {"link": "https://example.com/file/TOKEN", "text": "v6.xlsx"}
   ```

---

## Upload Image to Lark Drive (for Base attachment)

To attach a detection image inline in a Lark Base record:

```python
def upload_image(image_bytes: bytes, app_token: str, filename: str = "detection.jpg") -> str:
    """Upload image to Lark Drive, return file_token for Base attachment."""
    url = "https://open.larksuite.com/open-apis/drive/v1/medias/upload_all"
    headers = {"Authorization": f"Bearer {get_token()}"}
    files = {
        "file":        (filename, image_bytes, "image/jpeg"),
        "file_name":   (None, filename),
        "parent_type": (None, "bitable_image"),
        "parent_node": (None, app_token),   # the Base app_token, NOT table_id
        "size":        (None, str(len(image_bytes))),
    }
    r = requests.post(url, headers=headers, files=files, timeout=30)
    data = r.json()
    if data.get("code") != 0:
        raise RuntimeError(f"Upload failed: {data}")
    return data["data"]["file_token"]

# Write the token into the record attachment field:
fields["detection_image"] = [file_token]   # array of tokens, not a string
# Filter empty optional fields before writing to avoid Lark API errors:
fields = {k: v for k, v in fields.items() if v not in (None, "", [])}
```

**Pitfalls for image upload:**
- `parent_type` must be `"bitable_image"` (not `"docx"` or `"drive"`)
- `parent_node` is the **Base app_token**, not the table_id or record_id
- The Lark Base field must be type **attachment**, not text/url
- Pass the token as an array `[file_token]`, not a bare string
- Always filter out empty/None/[] fields before `create_record()` — Lark returns 4xx on null values

---

---

## Writing Records: Field Name Alignment

**The #1 silent failure in E2E testing.** Your code writes `{"incident_type": ..., "combined_confidence": ...}` but the actual Lark Base has `defect_type`, `confidence_score`, `vlm_description`. Lark returns `code=0` and silently ignores unknown field names — the record exists but every field is blank.

**Always check actual field names first:**
```python
r = requests.get(
    f"https://open.larksuite.com/open-apis/bitable/v1/apps/{app_token}/tables/{table_id}/fields",
    headers=headers, params={"page_size": 50}, timeout=10
)
names = [f.get("field_name") for f in r.json().get("data", {}).get("items", [])]
print(names)  # e.g. ['Text', 'defect_type', 'confidence_score', 'vlm_description', ...]
```

The Base's primary text field is often named `"Text"` (EN) or `"多行文本"` (ZH) — not whatever your code assumes.

---

## DateTime Field Values: ms Epoch Integer

DateTime fields (type=5) require **milliseconds since Unix epoch as an integer** — not ISO strings:

```python
# ❌ WRONG — silently ignored, field stays empty
fields["detected_at"] = "2026-05-16T02:52:00Z"

# ✅ CORRECT
fields["detected_at"] = int(datetime_obj.timestamp() * 1000)
# or: int(time.time() * 1000)
```

---

## E2E Test Pitfalls

1. **Dedup trap** — if the writer uses `camera_id` as the dedup key, two events with the same camera_id → second event silently dropped (`skipped=True`). Use unique camera_id per test: `f"CAM-E2E-{int(time.time())}"`.
2. **Synthetic frame → REVIEW (not ACTIVE)** — Qwen returns low confidence on generated/solid-color images. Combined confidence drops below threshold → REVIEW route, no IM alert. To test the ACTIVE+IM path, omit `frame_base64` entirely so the processor uses YOLO-only confidence.

---

## Lark IM Interactive Card — Image Display

**Critical distinction:** `file_token` from `/drive/v1/medias/upload_all` **cannot be used as `img_key`** in a Lark IM interactive card. They are two separate namespaces:

| Token type | Endpoint | Used for |
|---|---|---|
| `file_token` | `/drive/v1/medias/upload_all` | Base record attachment fields only |
| `img_key` | `/im/v1/images` (POST, `image_type=message`) | Inline image in IM interactive cards |

Using `file_token` as `img_key` in a card `"tag": "img"` element → Lark returns **HTTP 400**, the entire card send fails.

```python
# ❌ BROKEN — file_token ≠ img_key, card send returns 400
elements.append({"tag": "img", "img_key": file_token, ...})

# ✅ WORKAROUND — show as text note; image is visible in Base record attachment
img_note = f"\n📸 **Detection Image:** attached to Base record (token: `{file_token}`)"

# ✅ CORRECT for inline IM image — upload separately via IM endpoint
r = requests.post(
    "https://open.larksuite.com/open-apis/im/v1/images",
    headers={"Authorization": f"Bearer {token}"},
    files={"image": ("frame.jpg", image_bytes, "image/jpeg")},
    data={"image_type": "message"},
    timeout=30
)
img_key = r.json()["data"]["image_key"]
elements.append({
    "tag": "img", "img_key": img_key,
    "alt": {"tag": "plain_text", "content": "Detection frame"},
    "mode": "fit_horizontal", "preview": True
})
```

---

## Decoupling IM Alert from Base Write

Wrap `im_client.send_alert()` in a **separate try/except** from the Base record write. A card rendering failure (wrong img_key, malformed element, 400) must never cause the Base record to be dead-lettered.

```python
result = self._base.create_record(table_id, fields)  # succeeds regardless of IM

if high_severity:
    try:
        self._im.send_alert(chat_id, ticket)
    except Exception as im_exc:
        logger.error("IM alert failed (Base record still written): %s", im_exc)
        # Do NOT re-raise — Base write succeeded

return result  # always return the Base result
```

Without this, a bad card format causes `processor.py` to dead-letter the event even though the Base write had already succeeded.

---

---

## Feishu Docx API — Export Briefings as Lark Docs

Use when you need to publish a markdown briefing as a native Feishu document.

### Create a document

```python
r = requests.post(
    "https://open.larksuite.com/open-apis/docx/v1/documents",
    headers=headers,
    json={"title": "My Briefing Title", "folder_token": ""}
)
doc_id = r.json()["data"]["document"]["document_id"]
# Doc URL: https://<tenant>.larksuite.com/docx/{doc_id}
```

### Add blocks

```python
def add_blocks(doc_id, children, token):
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    r = requests.post(
        f"https://open.larksuite.com/open-apis/docx/v1/documents/{doc_id}/blocks/{doc_id}/children",
        headers=headers,
        json={"children": children}
    )
    return r.json().get("code") == 0
# Sleep 0.3–0.4s between section calls to avoid rate limits
```

### Supported block types (verified 2026-05)

| Block | Type | Status |
|---|---|---|
| Paragraph | 2 | ✅ supports `bold`, `italic` in `text_element_style` |
| Heading 1 | 3 | ✅ |
| Heading 2 | 4 | ✅ |
| Heading 3 | 5 | ✅ |
| Bullet | 12 | ✅ |
| Ordered list | 13 | ✅ |
| Divider | 28 | ❌ `code: 1770001 invalid param` |
| Quote | 34 | ❌ `code: 1770001 invalid param` |
| Code block | 22 | ❌ `code: 1770001 invalid param` |
| Callout | 99 | ❌ `code: 99992402` |

**For code content:** use italic paragraph — `"text_element_style": {"italic": True}`
**For visual separators:** paragraph with `"━" * 50`

### Pitfall: curl breaks JSON for doc population

Always use Python `requests.post(..., json={...})` — not curl — when building the block children payload. Nested JSON + quote escaping in shell is fragile and fails silently.

---

## Add a User to a Feishu Doc (Share with specific user)

Use the Drive permissions API to grant access to a doc after creation:

```python
def add_doc_member(doc_id: str, user_id: str, token: str, perm: str = "full_access"):
    """
    Add a Feishu user as a doc member.
    perm: 'view' | 'edit' | 'full_access'
    user_id: the short 8-char hex ID (e.g. '9b968df7') — NOT open_id or union_id.
    """
    r = requests.post(
        f"https://open.larksuite.com/open-apis/drive/v1/permissions/{doc_id}/members",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        params={"type": "docx", "need_notification": True},
        json={"member_type": "userid", "member_id": user_id, "perm": perm}
    )
    d = r.json()
    assert d["code"] == 0, f"Share failed: {d}"
    return d["data"]["member"]
```

**Parameters:**
- `type` query param = `"docx"` for Feishu documents (NOT `"doc"` — legacy)
- `member_type` = `"userid"` for internal users; `"email"` for external guests
- `perm` = `"full_access"` grants read + edit + share
- `need_notification=True` sends an in-app Feishu notification to the user

**Where to find user_id:** 8-character hex ID visible in Feishu user profiles. Also via `GET /contact/v3/users/batch_get_id` with user's email.

**Pitfall:** Returns `code: 0` silently even if wrong ID type used. Always use `userid` (8-char hex), NOT `open_id` (starts with `ou_`) or `union_id` (starts with `on_`).

---

## Feishu IM — Fetch Group Chat Messages

Use when you need to read chat history from a Feishu group (e.g. to audit a discussion, feed context to an agent, or retrieve files shared in chat).

### List groups the bot is in

```python
import requests

r = requests.get(
    "https://open.larksuite.com/open-apis/im/v1/chats",
    headers={"Authorization": f"Bearer {token}"},
    params={"page_size": 50}
)
chats = r.json()["data"]["items"]
# Each item: {chat_id, name, owner_id, external, ...}
```

### Fetch messages from a group

```python
r = requests.get(
    "https://open.larksuite.com/open-apis/im/v1/messages",
    headers={"Authorization": f"Bearer {token}"},
    params={
        "container_id_type": "chat",
        "container_id": chat_id,
        "page_size": 50,
        "sort_type": "ByCreateTimeDesc"   # newest first
    }
)
# ⚠️ DO NOT parse the response with json.loads() inline — see pitfall below
```

### ⚠️ Critical: Large response JSON parse failure

Feishu message payloads embed rich-text message bodies as **JSON strings inside JSON**. Large responses (50 msgs with post-type content) exceed ~20KB and may contain embedded control characters that break `json.loads()` and `json_parse()` both.

**Workaround — always save to file first, then parse:**

```python
import subprocess, json

# Step 1: curl to file
subprocess.run([
    "curl", "-s", "-o", "/tmp/feishu_msgs.json",
    f"https://open.larksuite.com/open-apis/im/v1/messages?container_id_type=chat&container_id={chat_id}&page_size=50&sort_type=ByCreateTimeDesc",
    "-H", f"Authorization: Bearer {token}"
])

# Step 2: parse from file — avoids Python stdout/buffer truncation
with open("/tmp/feishu_msgs.json", "r", encoding="utf-8") as f:
    data = json.load(f)

messages = data["data"]["items"]
```

### Parse message body by type

```python
from datetime import datetime
import json

for msg in reversed(messages):  # oldest first
    sender_id = msg.get("sender", {}).get("id", "")
    msg_type = msg.get("msg_type", "")
    body = msg.get("body", {}).get("content", "")
    ts = int(msg.get("create_time", 0)) // 1000
    dt = datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")

    try:
        body_parsed = json.loads(body)
        if "text" in body_parsed:
            text = body_parsed["text"]           # plain text message
        elif "content" in body_parsed:
            text = str(body_parsed["content"])   # post (rich text) — list of element arrays
        else:
            text = str(body_parsed)
    except Exception:
        text = body  # system messages: body is already a plain dict string

    print(f"[{dt}] {sender_id} ({msg_type}): {text[:200]}")
```

### Message types
| `msg_type` | Body format | Notes |
|---|---|---|
| `text` | `{"text": "plain string"}` | Simplest |
| `post` | `{"content": [[{tag, text, style}, ...]]}` | Rich text; content is list of paragraph arrays |
| `system` | Python dict string (not valid JSON) | Group events: user added, name changed |
| `file` / `image` | `{"file_key": "..."}` or `{"image_key": "..."}` | Binary assets |

### Identify bot vs user messages
- Bot messages: `sender.id` = app's `app_id` (e.g. `cli_xxxx`) or `sender_type = "app"`
- User messages: `sender.id` = `open_id` starting with `ou_`
- System messages: `sender.id` is empty string

---

## References

- `references/mtr-avis-base-provision.md` — exact field schema and table IDs for the MTR-AVIS Incident Tracker Base
