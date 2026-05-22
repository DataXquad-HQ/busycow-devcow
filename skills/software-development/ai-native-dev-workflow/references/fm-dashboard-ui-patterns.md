# FM Dashboard UI Patterns

Reference for building Facilities Management (FM) ticket dashboards.
Based on: ServiceNow FM, IBM Maximo, UpKeep, Limble CMMS, FMX.
Verified against MTR-AVIS control panel design (Sprint 7, 2026-05).

---

## Standard Page Layout

```
┌──────────────────────────────────────────────────────────────┐
│  [KPI Card] [KPI Card] [KPI Card] [KPI Card] [KPI Card]     │ ← Row 1
├──────────────────────┬───────────────────────────────────────┤
│  Incidents by Type   │  Ticket Volume (Last 30 Days)        │ ← Row 2
│  (Horizontal Bar)    │  (Line: Detected vs Resolved)        │
├──────────────────────┼───────────────────────────────────────┤
│  Severity Breakdown  │  Status Distribution                 │ ← Row 3
│  (Donut)             │  (Donut)                             │
├──────────────────────┴───────────────────────────────────────┤
│  Recent Tickets Table                                        │ ← Row 4
└──────────────────────────────────────────────────────────────┘
```

---

## KPI Cards (Top Row — 5 cards)

| Card | Value | Sub-label |
|---|---|---|
| Open Tickets | Integer | ↑/↓ vs last 7 days |
| Active / In Progress | Integer (highlight if CRITICAL) | — |
| Overdue / SLA Breach | Integer (red if > 0) | % of total open |
| Resolved This Week | Integer | ↑/↓ vs prior week |
| SLA Compliance Rate | Percentage | Target: 95% |

**Card design pattern:**
- White card with subtle shadow
- Left border or top bar in status colour (blue/amber/red/green)
- Large number (32–48px font)
- Trend delta in muted text below

---

## Status Workflow (5-stage, demo-friendly)

```
OPEN → ACKNOWLEDGED → IN PROGRESS → RESOLVED → CLOSED
Blue    Purple          Amber          Green      Grey
```

Side branch: IN PROGRESS → ON HOLD (waiting for parts/approval)

**Badge colours (Tailwind):**
- OPEN: `bg-blue-100 text-blue-800`
- ACKNOWLEDGED: `bg-purple-100 text-purple-800`
- IN PROGRESS: `bg-amber-100 text-amber-800`
- ON HOLD: `bg-orange-100 text-orange-800`
- RESOLVED: `bg-green-100 text-green-800`
- CLOSED: `bg-gray-100 text-gray-600`

**Mapped to MTR-AVIS status values:**
- ACTIVE (Lark Base) → show as OPEN or IN PROGRESS depending on whether acknowledged
- REVIEW (Lark Base) → show as ACKNOWLEDGED (pending human review)
- After IM card button tap → RESOLVED or FALSE ALARM (maps to CLOSED)

---

## Ticket Table Columns (Standard)

| Column | Width | Notes |
|---|---|---|
| Ticket ID | narrow | e.g. `INC-001`, camera_id |
| Incident Type | medium | icon + label e.g. 🚪 Fire Door Blocked |
| Location | medium | station + location |
| Severity | narrow | coloured badge |
| Status | narrow | pill badge |
| Confidence | narrow | percentage |
| Detected At | medium | relative: "2 hours ago" |
| SLA Deadline | medium | red if overdue |
| Actions | narrow | View, Acknowledge icons |

**UX patterns:**
- Row click → right-side slide-out drawer (NOT full page navigation)
- Sticky header while scrolling
- Filter bar: Status / Severity / Incident Type / Date range
- Inline status change via dropdown on badge

---

## Charts

### 1. Incidents by Category (Horizontal Bar)
- X: count (0–50), Y: incident types
- Single accent colour or severity-coloured bars
- Sorted descending by count

### 2. Ticket Volume Over Time (Line)
- X: last 30 days, Y: count
- Two series: Detected (solid) + Resolved (dashed)
- Used by ServiceNow ("Incident Trend")

### 3. Severity Breakdown (Donut)
- Segments: Critical/High/Medium/Low
- Centre: total count
- Legend: right or below with count + %
- Colours: red/orange/yellow/blue

### 4. Status Distribution (Donut)
- Segments: Active/Review/Resolved/False Alarm
- Mapped from Lark Base `status` field

**Chart library recommendation:** Chart.js (CDN, no build step) — works natively with Flask/Jinja2 + htmx. No Node.js required on server.

---

## Ticket Detail Drawer (Slide-out Panel)

When a row is clicked, a right-side drawer (400–600px) shows:

```
← Back   INC-001   [ACTIVE] badge
─────────────────────────────────
Incident: Fire Door Blocked 防火門堵塞
Camera:   CAM-CENTRAL-P3-01
Location: Concourse Level 2, North
Severity: 🔴 CRITICAL
Detected: May 16, 2026 03:19
SLA Due:  May 16, 2026 04:19 ⚠️ 30 min left
─────────────────────────────────
Confidence: YOLO 0.91 | Qwen 0.88
─────────────────────────────────
EN Description:
  Fire exit on Level 2 North is obstructed...
  NFPA 101 §19.2.1 violated.
─────────────────────────────────
繁中 Description:
  北翼二樓消防出口受阻...
─────────────────────────────────
[▶ View Clip]  [📸 View Image]
─────────────────────────────────
[Acknowledge ✅]  [False Alarm ❌]
```

---

## Data Source: Lark Base Fields → UI Columns

Mapping from MTR-AVIS actual Lark Base field names to dashboard display:

| Lark Base field | Dashboard label | Notes |
|---|---|---|
| `camera_id` | Camera | e.g. CAM-CENTRAL-01 |
| `defect_type` | Incident Type | map to EN label + emoji |
| `severity` | Severity | critical/high/medium/low → badge |
| `location` | Location | free text |
| `status` | Status | ACTIVE/REVIEW → badge |
| `confidence_score` | Confidence | show as % |
| `detected_at` | Detected | ms epoch → relative time |
| `vlm_description` | VLM Description | truncate at 80 chars in table |
| `raw_payload` | ZH Description | description_zh stored here |
| `clip_url` | Clip | ▶ Play link |
| `detection_image` | Image | `[{file_token: ...}]` → Drive download |

**Polling:** Dashboard queries Lark Base every 60s via `GET /bitable/v1/apps/{token}/tables/{table_id}/records?page_size=50&sort=[{"field_name":"detected_at","desc":true}]`. Add a manual Refresh button for demo use.

---

## Web Control Panel — Source Input Page (3 tabs)

For demo-friendly AI video inspection systems, the "Add Source" page should offer 3 tabs:

| Tab | Source type | Use case | Anbot-Y readiness |
|---|---|---|---|
| 📷 RTSP | `source_type: "rtsp"` | Fixed IP cameras | Sprint 8 (pending ASTRI API) |
| 🔗 Webhook | `source_type: "webhook"` | Robot RMS pushes frames to `/write` | Ready NOW — endpoint exists |
| 🎬 Video / Link | `source_type: "mock_rms"` | Pre-recorded MP4, URL, YouTube | Ready NOW — best for demo |

The webhook tab is the most important for robot integrations: it means the robot's RMS platform just needs to POST to `http://<server>:8766/write` and the pipeline runs immediately — no RTSP URL needed.

---

## Anbot-Y Video Integration (ASTRI Robot)

**Key finding from Anbot-Y Product Specification V1.5:**
- Camera: 1920×1080, 25× optical zoom, 360° horizontal PTZ
- Communication: 4G / WiFi
- Video: "one channel of visible light video real-time streaming and display"
- **RTSP NOT mentioned** — video accessed via RMS (Robot Management System) proprietary platform
- Historical video: cloud-based storage via RMS

**Integration options ranked by feasibility:**

| Option | Method | Status |
|---|---|---|
| RMS REST API (frame polling) | Official REST, auditable | Ask ASTRI for API docs |
| RMS SDK/Webhook (push frames) | Real-time push | Ask ASTRI for Python SDK |
| Screen capture of RMS dashboard | Immediate, fragile | Interim POC only |

**Questions to ask ASTRI before coding:**
1. Does RMS expose REST API for live frame retrieval? (URL, auth, rate limits)
2. Is there a Python 3.9+ SDK?
3. Can RMS push frames/events to an external webhook URL?
4. Frame format: JPEG / H.264 / raw RGB?
5. If no API: can ASTRI provide a recorded patrol MP4 for testing?

**Interim testing pattern (no robot needed):**
```python
class MockRMSSource:
    """Simulates Anbot RMS API with 4G jitter."""
    def __init__(self, video_path, robot_id):
        self.cap = cv2.VideoCapture(str(video_path))
    def read_frame(self):
        time.sleep(random.uniform(0.2, 0.5))  # simulate API latency
        if random.random() < 0.02: return False, None  # 2% drop
        return self.cap.read()
```

Use existing test MP4s or request a real patrol recording from MTR operations.

---

## Minimum-Decision Risk Reduction Pattern

When Kevin applies "all minimum" decisions to a Sprint 7 web control panel, here is how each minimum choice maps to risk reduction:

| Minimum Decision | Reduces Which Risk | How |
|---|---|---|
| Active table only (not both) | Lark API rate limiting | Halves API calls per dashboard refresh |
| Taxonomy minimal schema (9 fields) | Taxonomy import data loss | Simpler import = fewer mapping errors |
| Video URL only (no yt-dlp) | Complexity/upload risk | Eliminates yt-dlp dependency entirely |
| 30-day taxonomy.py fallback | Import data loss | System falls back if Lark Base empty/corrupt |

**Result:** At demo scale (12 Active records, 2 Review records), Lark API rate limiting is NOT a real risk even without caching — well under 100 QPS limit. The 3 HIGH risks from the planning crew become: 0 HIGH + 3 MEDIUM/LOW after minimum decisions.

## Auto-refresh Pattern (60s)

```html
<!-- htmx auto-refresh every 60s -->
<div hx-get="/api/dashboard/stats"
     hx-trigger="every 60s"
     hx-swap="innerHTML"
     hx-target="#kpi-cards">
  <!-- KPI cards rendered here -->
</div>

<!-- Alpine.js "last updated" counter -->
<div x-data="{ lastUpdate: Date.now(), elapsed: 0 }"
     x-init="setInterval(() => elapsed = Math.round((Date.now()-lastUpdate)/1000), 1000)"
     @htmx:after-swap="lastUpdate = Date.now(); elapsed = 0">
  <span x-text="`Last updated: ${elapsed}s ago`" class="text-xs text-gray-400"></span>
  <button hx-get="/api/dashboard/stats" hx-target="#kpi-cards">Refresh</button>
</div>
```
