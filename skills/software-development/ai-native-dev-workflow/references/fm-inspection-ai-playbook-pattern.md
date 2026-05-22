# FM Inspection AI Playbook Pattern

Learned from MTR-AVIS project (rail transit facility AI video inspection system).
Applicable to any AI-driven FM inspection pipeline: airports, hospitals, retail, transit.

## Architecture Pattern

```
YOLO-World (open-vocab detection)
    → IncidentType enum
    → VLM (multi-frame, standards-grounded prompt)
    → TicketSpec (FM language, bilingual EN+ZH)
    → Lark/CMMS write (image + video clip attached)
    → IM alert (CRITICAL/HIGH only)
    → Escalation monitor (SLA polling)
```

## YOLO-World vs Standard YOLO

YOLO-World takes **text prompts** instead of fixed class IDs. This means:
- Detection coverage is defined by a list of natural-language strings
- Changing what you detect = editing a Python dict, not retraining
- Multiple prompts can map to the same IncidentType (3–5 per type)
- Prompts should be **specific and observable**: "object blocking fire door" not "hazard"

Pattern for `_PROMPT_TO_INCIDENT` dict:
```python
_PROMPT_TO_INCIDENT: dict[str, IncidentType] = {
    # 3-5 prompts per incident type, ordered specific→general
    "luggage trolley cart in front of fire exit door": IncidentType.FIRE_DOOR_BLOCKED,
    "box or package leaning against emergency exit":   IncidentType.FIRE_DOOR_BLOCKED,
    "object blocking fire door":                       IncidentType.FIRE_DOOR_BLOCKED,
    ...
}
FACILITY_PROMPTS: list[str] = list(_PROMPT_TO_INCIDENT.keys())
# Then: model.set_classes(FACILITY_PROMPTS)
```

## VLM Multi-Frame Pattern

Single frame → high false positive rate for temporal incidents (loitering, abandoned luggage, distress).

**Ring buffer → 10s clip → 6 frames → multi-image Qwen call:**
```
FrameRingBuffer(maxlen=150)  # 150 frames @ 30fps = 5s pre-detection
    ↓ on detection
snapshot() + 5s post-capture → ffmpeg → 10s .mp4 clip
    ↓
ffmpeg_frames(clip, fps=0.6, max_frames=6) → [6 JPEGs]
    ↓
QwenProvider.analyze_multi([6 frames], incident_type)
```

Qwen prompt framing for multi-frame: use "this sequence of images" not "this image". Add temporal assessment criteria:
- "How long has the item been stationary? (assess across image sequence)"
- "Is the person showing signs of movement or responsiveness across the image sequence?"
- "What is the estimated dwell time based on image sequence analysis?"

## Standards-Grounded Qwen Prompt Structure

Always include in the Qwen prompt for FM inspection:
1. **Inspector role statement** — "You are a certified FM inspector under [STANDARD §SECTION]"
2. **Visual criteria** — numbered list of observable conditions to assess (4–5 items)
3. **Violation thresholds** — what constitutes CRITICAL vs HIGH vs MEDIUM
4. **Required JSON schema** — `{"confidence": float, "severity": str, "violation_standard": str, "description": str}`
5. **Description requirements** — "3 professional FM sentences describing observed condition, violation, and recommended action"

Store all prompt templates in `taxonomy.py` as `QWEN_PROMPTS: dict[str, str]` keyed by `incident_type.value`. Inject from taxonomy into `_build_prompt()` — never hardcode in the VLM module.

## Standards Reference (Rail Transit FM)

| Standard | Scope | Key Sections |
|---|---|---|
| APTA RT-FS-S-003-02 | Rail transit facility inspection | Fire doors §4.6, Liquid spill §4.4, Facility obstruction §4.3, Abandoned baggage §5.1 |
| NFPA 101 (Life Safety Code) | Egress, fire protection, occupancy | Fire doors §19.2.1, Abandoned baggage §7.1, Person in distress §11.8, Occupancy load §7.3 |
| ASTM E2018-15 | Property condition assessment | Liquid intrusion §6.2, Hazardous conditions documentation |
| ISO 41001:2018 | FM system standard | Demand-response §8.4, Risk-based surveillance §8.2 |
| UNIFORMAT II (ASTM E1557) | Building element classification | C20 (stairs/egress), C10 (interior construction) for obstruction location |

## SLA Hours (Standards-Derived, Not Synthetic)

| Incident | SLA | Standard |
|---|---|---|
| FIRE | Immediate (0 min) | NFPA 101 + APTA §7.1 |
| PERSON_IN_DISTRESS | 5 min response | ISO 41001:2018 §8.4, NFPA 101 §11.8 |
| INTRUSION / UNAUTHORIZED_ACCESS | Immediate | APTA §3.2 |
| ABANDONED_LUGGAGE | 10 min response | APTA §5.1, NFPA 101 §7.1 |
| FIRE_DOOR_BLOCKED | 30 min clearance | APTA §4.6, NFPA 101 §19.2.1 |
| LIQUID_SPILL | 15 min containment | APTA §4.4, ASTM E2018 §6.2 |
| OCCUPANCY_VIOLATION | 15 min crowd mgmt | NFPA 101 §7.3 |
| VANDALISM | 20 min response | APTA §6.1 |
| FACILITY_OBSTRUCTION | 30 min | APTA §4.3, UNIFORMAT II C20 |
| LOITERING | 30 min if persistent | APTA §5.2 |
| GENERAL_ANOMALY | 30 min investigation | ISO 41001:2018 §8.2 |

## FM-Language Description Template Structure

Professional FM ticket descriptions are 3 sentences:
1. **What was detected** — objective, location, camera ID
2. **Why it matters** — violation reference (standard + section), risk description
3. **Required action** — who must respond, within what time, to achieve what outcome

Example (FIRE_DOOR_BLOCKED):
> "A fire egress obstruction has been detected at [LOCATION] (Camera: [CAMERA_ID]). An object has been identified within the immediate threshold zone of a fire-rated door, reducing available clear egress width in potential violation of NFPA 101 §19.2.1 and APTA RT-FS-S-003-02 §4.6. Immediate clearance is required; the Fire Safety Officer and Station Operations team must respond within 30 minutes to restore unimpeded egress in accordance with the prescribed Life Safety Code requirements."

Store templates in `taxonomy.py` as `FM_DESCRIPTION_TEMPLATES: dict[str, str]` with `{LOCATION}` and `{CAMERA_ID}` placeholders.

## Taxonomy.py as Single Source of Truth

Everything FM-domain-specific lives in `taxonomy.py`:
- `INCIDENT_TYPE_ZH` — bilingual translations
- `SEVERITY_ZH` — bilingual severity levels
- `TEAM_ZH` — bilingual team names
- `PLAYBOOK_SLA` — response time hours by severity
- `PLAYBOOK_TEAM` — responsible team by incident type
- `PLAYBOOK_ACTION` — required action by incident type
- `PLAYBOOK_STANDARDS` — standard + section by incident type
- `QWEN_PROMPTS` — full VLM prompt templates by incident type
- `FM_DESCRIPTION_TEMPLATES` — 3-sentence EN templates by incident type
- `sla_deadline(severity, detected_at) -> datetime` — pure function

None of these are in the VLM module, the scanner, or the API. Any FM knowledge change = one file. Adding a 13th incident type = add to taxonomy.py only.

## Lark Image Attachment — Two Separate Upload Paths

There are **two distinct image upload APIs** with incompatible tokens. Using the wrong one causes silent failure or HTTP 400.

| Where image goes | Endpoint | Returns | Use in |
|---|---|---|---|
| **Base record attachment** | `/drive/v1/medias/upload_all` | `file_token` | `fields["attachment_field"] = [file_token]` |
| **IM card inline image** | `/im/v1/images` (POST, `image_type=message`) | `image_key` | `{"tag":"img","img_key":image_key}` |

**`file_token` ≠ `image_key`. They cannot be swapped.** Using `file_token` as `img_key` in a Lark IM card returns HTTP 400 and the entire card send fails.

### Base record attachment
```python
r = requests.post(
    "https://open.larksuite.com/open-apis/drive/v1/medias/upload_all",
    headers={"Authorization": f"Bearer {token}"},
    files={
        "file":        ("frame.jpg", image_bytes, "image/jpeg"),
        "file_name":   (None, "frame.jpg"),
        "parent_type": (None, "bitable_image"),
        "parent_node": (None, app_token),  # Base app_token, NOT table_id
        "size":        (None, str(len(image_bytes))),
    }, timeout=30
)
file_token = r.json()["data"]["file_token"]
fields["detection_image"] = [file_token]  # array, not string
```

### IM card inline image
```python
r = requests.post(
    "https://open.larksuite.com/open-apis/im/v1/images",
    headers={"Authorization": f"Bearer {token}"},
    files={"image": ("frame.jpg", image_bytes, "image/jpeg")},
    data={"image_type": "message"}, timeout=30
)
image_key = r.json()["data"]["image_key"]
# Use in card element:
{"tag": "img", "img_key": image_key, "alt": {"tag": "plain_text", "content": "Detection"}, "mode": "fit_horizontal"}
```

### Decoupling IM from Base write
Always put `im_client.send_alert()` in a **separate try/except** from Base write. A card error (wrong token, malformed element) must not dead-letter the Base record. See `lark-base-api` skill for the full pattern.

## Taxonomy.py → Lark Base Migration (Sprint 7 Pattern)

When the ops team needs to edit detection scope without touching code, migrate `taxonomy.py` to a Lark Base taxonomy table. Pattern:

**New Lark Base table: `MTR_AVIS_Taxonomy`**

| Field | Type | Editable by |
|---|---|---|
| `incident_type` | Text (PK) | Admin only |
| `incident_name_zh` | Text | Ops team |
| `yolo_prompts` | Long text (comma-separated) | FM team |
| `qwen_prompt` | Long text | FM team |
| `fm_template_en` | Long text | FM team |
| `fm_template_zh` | Long text | FM team |
| `sla_response_hr` | Number | Ops team |
| `sla_resolution_hr` | Number | Ops team |
| `assigned_team` | Single Select | Ops team |
| `severity_default` | Single Select | Ops team |
| `standard_citation` | Text | FM/Safety officer |
| `confidence_threshold` | Number | FM team |
| `enabled` | Checkbox | Ops team |

**Migration CLI** (`tools/taxonomy_importer.py`): one-time read of `taxonomy.py` → write 12 rows to Lark Base. Scanner/writer reload taxonomy from Lark Base every 5 min (with local cache fallback if Lark unreachable). MTR ops edits the table → changes go live within 5 min, zero deployment needed.

**Validate button**: runs `validate_taxonomy.py` logic against current Lark Base data (not taxonomy.py). Shows PASS/FAIL per incident type in the UI.

## What Stays Synthetic vs Needs Real Data

| Data | Real MTR source needed? | Priority |
|---|---|---|
| YOLO text prompts | ✅ Yes — derive from actual station CCTV scenarios | HIGH |
| Standard codes in PLAYBOOK_STANDARDS | ✅ Yes — verify against actual MTR SOP docs | HIGH |
| SLA hours | ✅ Yes — get from MTR ops policy | HIGH |
| Bilingual ZH translations | ✅ Yes — verify with MTR FM terminology | MEDIUM |
| Team names in PLAYBOOK_TEAM | ✅ Yes — use actual MTR org names | MEDIUM |
| Qwen prompt visual criteria | Partially — generic criteria work, MTR-specific adds value | MEDIUM |
