# E2E Testing Pattern — AI-Native Pipeline

Validated approach for end-to-end testing a detection → ticket → IM pipeline
(e.g. MTR-AVIS: scanner → writer → Lark Base + Feishu IM).

---

## Pre-Flight Checks

```bash
# 1. Service health
curl -s http://localhost:8766/health
# → {"status":"ok","version":"2.0.0"}

# 2. Confirm field names in Lark Base (ALWAYS do this first)
python3 -c "
import requests, os
# load env ...
token = get_token()
headers = {'Authorization': f'Bearer {token}'}
r = requests.get(f'https://open.larksuite.com/open-apis/bitable/v1/apps/{BASE_TOKEN}/tables/{ACTIVE_TABLE}/fields',
    headers=headers, params={'page_size': 50}, timeout=10)
print([f.get('field_name') for f in r.json().get('data', {}).get('items', [])])
"
# → ['Text', 'defect_type', 'severity', 'confidence_score', 'status', 'vlm_description', ...]
```

---

## Test 1: REVIEW path (with frame, Qwen involved)

Use a real incident photo if available. With a synthetic/solid-color frame, Qwen returns
low confidence (~0.1–0.3) → combined conf drops below threshold → REVIEW (no IM alert).

```bash
FRAME_B64=$(base64 -w0 /path/to/real/photo.jpg)  # or omit entirely for YOLO-only
EVENT_ID="E2E-REVIEW-$(date +%s)"
CAMERA_ID="CAM-E2E-REVIEW-$(date +%s)"  # unique per run to bypass dedup

curl -s -X POST http://localhost:8766/write \
  -H "Content-Type: application/json" \
  -d "{
    \"event_id\": \"$EVENT_ID\",
    \"camera_id\": \"$CAMERA_ID\",
    \"station\": \"Test Station\",
    \"line\": \"TWL\",
    \"location\": \"Platform A — Test Location\",
    \"detected_at\": \"$(date -u +%Y-%m-%dT%H:%M:%SZ)\",
    \"incident_type\": \"fire_door_blocked\",
    \"confidence_yolo\": 0.45,
    \"frame_base64\": \"$FRAME_B64\"
  }"
```

Check logs: `decision=REVIEW`, record in REVIEW table, no IM send.

---

## Test 2: ACTIVE path + IM alert (no frame → YOLO-only)

Omitting `frame_base64` skips Qwen entirely → combined_conf = confidence_yolo.
Use confidence_yolo ≥ DETECTION_THRESHOLD (default 0.60) to guarantee ACTIVE.

```bash
CAMERA_ID="CAM-E2E-ACTIVE-$(date +%s)"  # unique per run — CRITICAL for dedup bypass

curl -s -X POST http://localhost:8766/write \
  -H "Content-Type: application/json" \
  -d "{
    \"event_id\": \"E2E-ACTIVE-$(date +%s)\",
    \"camera_id\": \"$CAMERA_ID\",
    \"station\": \"Kowloon Tong\",
    \"line\": \"KTE\",
    \"location\": \"Exit A2 — Fire Door Bay\",
    \"detected_at\": \"$(date -u +%Y-%m-%dT%H:%M:%SZ)\",
    \"incident_type\": \"fire_door_blocked\",
    \"confidence_yolo\": 0.91
  }"

# Expected: HTTP 202
# Service logs (8–12s later):
#   POST https://open.larksuite.com/.../records "HTTP/1.1 200 OK"
#   POST https://open.larksuite.com/.../messages "HTTP/1.1 200 OK"
#   decision=ACTIVE ticket_id=recXXX
```

Check Feishu group for IM alert card.

---

## Verify Lark Base Record

```python
r = requests.get(
    f'https://open.larksuite.com/open-apis/bitable/v1/apps/{BASE_TOKEN}/tables/{ACTIVE_TABLE}/records/{record_id}',
    headers=headers, timeout=10
)
fields = r.json().get('data', {}).get('record', {}).get('fields', {})
# Verify: defect_type, severity, confidence_score, status, vlm_description, location, camera_id
```

If fields are blank (all `—`), the writer is using wrong field names → align with actual schema.

---

## Common Failure Modes

| Symptom | Root Cause | Fix |
|---|---|---|
| 202 accepted but no record | Dedup hit (same camera_id) | Use unique camera_id per test |
| Record exists but all fields blank | Writer field names don't match Base schema | Check via fields API, align writer.py |
| `decision=REVIEW` when expecting ACTIVE | Qwen lowered combined confidence | Omit frame_base64 for YOLO-only path |
| No IM alert despite ACTIVE | Severity below HIGH/CRITICAL threshold | Ensure confidence_yolo ≥ 0.85 for CRITICAL |
| IM sent but wrong content | Lark card template uses wrong field | Check im_client.py card template |
| Record created but `detected_at` empty | ISO string passed instead of ms epoch | Use `int(time.time() * 1000)` |

---

## Log Monitoring

```bash
# Follow writer service logs in real time
sudo journalctl -u avis-writer -f --no-pager

# Key log lines to look for:
# Queuing event event_id=... camera_id=...       ← received
# POST https://openrouter.ai/...                 ← Qwen called (if frame sent)
# POST https://open.larksuite.com/.../records    ← Lark Base written
# POST https://open.larksuite.com/.../messages   ← IM sent (ACTIVE only)
# decision=ACTIVE ticket_id=recXXX               ← success ACTIVE
# decision=REVIEW ticket_id=recXXX               ← success REVIEW
# skipped=True                                   ← dedup hit — use different camera_id
```
