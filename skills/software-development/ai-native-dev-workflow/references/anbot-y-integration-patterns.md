# Anbot-Y Robot — Video Integration Patterns

## Spec Summary (V1.5, 2023)

| Spec | Value |
|---|---|
| Camera | 1920×1080, 25x optical zoom, PTZ (360° H, ±90° V), IR night fill |
| Communication | 4G / WiFi |
| Video | "One channel of visible light video real-time streaming and display" |
| Video storage | Cloud-based via RMS |
| Deployment | Cloud (default) or Private (customised) |

## Critical Finding: NOT a Simple RTSP Camera

The Anbot-Y routes ALL video through ASTRI's **RMS (Robot Management System)** proprietary platform. There is NO explicit RTSP endpoint in the spec.

## Integration Options (ranked by feasibility)

| Option | Method | Effort | Production Ready |
|---|---|---|---|
| **A — Webhook push** | Configure RMS to POST detection events + JPEG frames to `/write` endpoint | **Zero** — endpoint exists today | ✅ Yes |
| **B — RMS REST API** | Poll RMS API for latest frame (if API exists) | Medium — need ASTRI docs | ✅ Yes if API available |
| **C — RMS SDK** | Python SDK that receives live frames | Medium — need SDK from ASTRI | ✅ Yes if Python 3.9+ |
| **D — Screen capture** | cv2 capture of RMS dashboard browser window | Low effort | ❌ Fragile, POC only |

## Recommended Integration for MTR-AVIS

### Phase 1 (Now — no ASTRI dependency): Webhook
The avis-writer already has `POST /write` at `:8766`. Configure Anbot RMS to POST detection events here:
```json
{
  "event_id": "evt_<uuid>",
  "camera_id": "ROBOT-MTR-CENTRAL-01",
  "station": "Central",
  "line": "TKL",
  "location": "Concourse Level 2",
  "incident_type": "fire_door_blocked",
  "confidence_yolo": 0.87,
  "detected_at": "2026-05-16T10:30:00Z",
  "frame_base64": "<base64 JPEG>"
}
```
No code changes needed. Just give ASTRI the endpoint URL + `X-Writer-Token` header value.

### Phase 2 (Sprint 8 — pending ASTRI docs): RMS Adapter
Build `src/avis/sources/rms_source.py` with same interface as RTSP source:
```python
class RMSVideoSource:
    def __init__(self, robot_id: str, rms_api_key: str, rms_api_url: str):
        ...
    def read_frame(self) -> tuple[bool, np.ndarray]:
        # Poll RMS API for latest frame
        ...
```

## Questions to Ask ASTRI Before Sprint 8

1. Does RMS expose a REST API for live frame retrieval? (URL, auth method, rate limits)
2. Is there a Python SDK? (version, pip install command)
3. Can RMS POST frames/events to an external webhook URL?
4. What frame format does the API return? (JPEG, H.264, raw RGB)
5. Can we get a test RMS account with one robot's video feed?
6. If no API — can ASTRI provide a 5-min recorded MP4 from a real patrol?

## Interim Testing Strategy (No Robot Required)

Use a pre-recorded MP4 served as simulated source:

```python
class MockRMSSource:
    """Simulates Anbot RMS API for testing — plays back MP4 with 4G jitter."""
    def __init__(self, video_path: Path, robot_id: str):
        self.cap = cv2.VideoCapture(str(video_path))
        self.robot_id = robot_id
    
    def read_frame(self) -> tuple[bool, np.ndarray]:
        import time, random
        time.sleep(random.uniform(0.2, 0.5))  # simulate 4G latency
        if random.random() < 0.02:            # simulate 2% packet loss
            return False, None
        return self.cap.read()
```

Or serve an MP4 as fake RTSP via ffmpeg:
```bash
ffmpeg -re -i sample_mtr.mp4 -f rtsp -rtsp_transport tcp rtsp://localhost:8554/test
```

## Source Type Enum for Scanner

When implementing the scanner with multi-source support:
```python
source_type: "rtsp" | "rms" | "mock_rms" | "video_url" | "webhook"
```

The `webhook` source type means the robot pushes to `/write` — no scanner process needed for that camera.

## Control Panel Sources Page Design

3-tab design to cover all current integration patterns:
- **Tab RTSP** — for future Anbot-Y if ASTRI provides RTSP URL
- **Tab Webhook** — shows `/write` endpoint URL + token (Anbot RMS pushes here NOW)  
- **Tab Video/URL** — pre-recorded patrol MP4 for demo and testing

The Webhook tab requires zero code — it's a read-only display of the existing endpoint.
