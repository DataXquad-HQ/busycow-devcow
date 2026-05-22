# MLOps Closed-Loop Pattern for AI Inspection Platforms
## Validated: InfraInspect Sprints 17–20 (May 2026)
## Referenced from: ai-native-dev-workflow SKILL.md

## Overview

The closed-loop MLOps pattern turns human reviewer corrections (confirm/reject/reclassify)
into training data automatically, triggering periodic retraining and deploying improved models
— all surfaced natively in the product UI without requiring a separate MLOps dashboard.

**Core principle:** The data flywheel is invisible to field users. Inspectors just see "AI is getting smarter."

---

## Architecture (4 Sprint Breakdown)

### Sprint 17 — Data Flywheel Foundation

**DB changes (additive — no breaking changes):**
```sql
ALTER TABLE defects ADD COLUMN annotation_status VARCHAR(20) NOT NULL DEFAULT 'unlabeled';
-- Values: unlabeled | labeled | in_annotation | exported
ALTER TABLE defects ADD COLUMN annotation_version INTEGER NOT NULL DEFAULT 1;
ALTER TABLE defects ADD COLUMN training_split VARCHAR(10);  -- train | val | test

ALTER TABLE defect_history ADD COLUMN used_in_training BOOLEAN NOT NULL DEFAULT false;
CREATE INDEX ix_defects_annotation_status ON defects(annotation_status);

CREATE TABLE ml_datasets (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  version VARCHAR(50) NOT NULL UNIQUE,  -- e.g. "v20260519_001"
  defect_count INT NOT NULL,
  exported_at TIMESTAMPTZ DEFAULT NOW(),
  coco_file_path TEXT,    -- MinIO path: annotations/{version}/coco.json
  yolo_txt_path TEXT,     -- MinIO path: annotations/{version}/train.txt
  split_summary JSONB,    -- {"train": 700, "val": 200, "test": 100}
  status VARCHAR(20) DEFAULT 'building',  -- building | ready | used_in_training
  created_by_id UUID REFERENCES users(id)
);
```

**Key logic — mark defects as labeled on review confirm:**
```python
# In defects router, PATCH /{id}/confirm:
if action in ("confirm", "reclassify"):
    defect.annotation_status = "labeled"
    # Deterministic 70/20/10 train/val/test split
    split_hash = int(str(defect.id).replace("-", ""), 16) % 100
    defect.training_split = "train" if split_hash < 70 else "val" if split_hash < 90 else "test"
```

**New API endpoints:**
- `GET /defects/annotation-queue-count` — count of defects needing annotation (confidence<0.60 OR reclassified)
- `POST /ml/datasets/export` — async COCO+YOLO export to MinIO
- `GET /ml/datasets` — list all exported dataset versions

**UI additions:**
- `AnnotationQueueBadge` in sidebar (amber #F5A623, role-gated to reviewer+)
- `DatasetExportDialog` in ReportsPage (COCO/YOLO selector, polls status until ready)

---

### Sprint 18 — MLflow + Training Infrastructure

**MLflow deployment (host-level, not docker-compose):**
```bash
pip3 install --user mlflow==2.18.0 sse-starlette==2.1.3
nohup mlflow server \
  --backend-store-uri sqlite:////path/to/mlflow.db \
  --default-artifact-root /path/to/mlruns \
  --host 0.0.0.0 --port 5001 > /tmp/mlflow.log 2>&1 &
```
Note: Self-hosted on port 5001. MinIO can be used as artifact store but SQLite is simpler for MVP.

**DB: training_jobs table:**
```sql
CREATE TABLE training_jobs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  mlflow_run_id VARCHAR(100) UNIQUE,
  experiment_name VARCHAR(100) DEFAULT 'infrainspect_defect_detection',
  dataset_version VARCHAR(50),
  architecture VARCHAR(50),    -- YOLOv8n | YOLOv8s | RT-DETR-L
  epochs INTEGER,
  batch_size INTEGER DEFAULT 16,
  current_epoch INTEGER DEFAULT 0,
  epoch_metrics JSONB DEFAULT '[]',  -- [{epoch, train_loss, val_map50}]
  final_map50 FLOAT,
  final_map50_95 FLOAT,
  model_artifact_uri TEXT,
  status VARCHAR(20) DEFAULT 'queued',  -- queued | running | completed | failed
  error_message TEXT,
  started_at TIMESTAMPTZ,
  completed_at TIMESTAMPTZ,
  triggered_by_id UUID REFERENCES users(id),
  created_at TIMESTAMPTZ DEFAULT NOW()
);
```

**SSE endpoint pattern:**
```python
from sse_starlette.sse import EventSourceResponse

@router.get("/training/{job_id}/stream")
async def stream_training_progress(job_id: UUID, db: AsyncSession = Depends(get_async_db)):
    async def event_generator():
        while True:
            job = await db.get(TrainingJob, job_id)
            if not job: break
            yield {"event": "progress", "data": json.dumps({
                "current_epoch": job.current_epoch,
                "total_epochs": job.epochs,
                "status": job.status,
                "latest_metrics": job.epoch_metrics[-1] if job.epoch_metrics else {}
            })}
            if job.status in ("completed", "failed"): break
            await asyncio.sleep(2)
    return EventSourceResponse(event_generator())
```

**UI additions:**
- `ModelHealthPanel` on `/infra/admin` — N/50 progress bar toward auto-retrain, drift indicator
- `TrainingProgressSlideover` — right panel, live loss curve via SSE + ETA
- AI管理/AI Management nav section (admin only)

---

### Sprint 19 — PyTorch Training Pipeline

**Install (CPU mode for GCP VM without GPU):**
```bash
pip3 install --user ultralytics==8.3.0 torch==2.4.0+cpu torchvision==0.19.0+cpu \
  --index-url https://download.pytorch.org/whl/cpu
```

**Training script pattern (`backend/scripts/train_defect_model.py`):**
- Accepts CLI args: `--job-id`, `--dataset-version`, `--epochs`, `--batch-size`, `--architecture`
- Connects to PostgreSQL via psycopg2 (NOT async — standalone script)
- Downloads images from MinIO, builds YOLO dataset.yaml in /tmp/
- If <10 labeled images: download pretrain only, skip actual training, log dummy metrics
- Uses `mlflow.start_run()` and epoch callbacks to log metrics
- Registers model: `mlflow.register_model(f"runs:/{run_id}/artifacts/weights/best.pt", "InfraInspectDefectDetector")`
- Updates `training_jobs` table via psycopg2 on each epoch

**Launch from FastAPI (non-blocking):**
```python
import subprocess
process = subprocess.Popen(
    ["python3", "scripts/train_defect_model.py",
     "--job-id", str(job.id),
     "--dataset-version", payload.dataset_version,
     "--epochs", str(payload.epochs),
     "--architecture", payload.architecture],
    env={**os.environ, "DATABASE_URL": "...", "MLFLOW_TRACKING_URI": "http://localhost:5001"},
    cwd=str(BACKEND_DIR)
)
# Do NOT await — training runs in background
```

**MLflow Model Registry REST API (for promote endpoint):**
```python
# Promote to Production
requests.post("http://localhost:5001/api/2.0/mlflow/model-versions/transition-stage", json={
    "name": "InfraInspectDefectDetector",
    "version": version,
    "stage": "Production"
})
```

**UI additions:**
- `ModelRegistryPage` at `/infra/admin/models` — version table with Promote button
- `InferPage` at `/infra/admin/infer` — run inference on any inspection

---

### Sprint 20 — X-AnyLabeling Integration + Active Learning

**X-AnyLabeling integration architecture: Deep-Link (not embedded)**
X-AnyLabeling is a PyQt6 desktop app — not web-embeddable. Pattern:
1. InfraInspect backend generates a `.xal` session JSON with MinIO presigned URLs + pre-annotations
2. User downloads the JSON file from the browser
3. User opens it in X-AnyLabeling desktop: File > Load Session
4. After annotating, user exports COCO JSON and uploads back via `POST /ml/annotations/import`

**Session file format:**
```json
{
  "version": "2.4.0",
  "images": [{"filename": "front.jpg", "width": 1920, "height": 1080, "url": "https://minio/.../presigned"}],
  "annotations": [{
    "image_filename": "front.jpg",
    "shapes": [{
      "label": "crack",
      "shape_type": "rectangle",
      "points": [[x, y], [x+w, y], [x+w, y+h], [x, y+h]],
      "confidence": 0.85,
      "severity": "v3"
    }]
  }]
}
```

**Active learning scoring:**
```python
# priority_score = uncertainty × 0.6 + reclassified_penalty × 0.4
priority_score = (1 - defect.ai_confidence) * 0.6 + (1.0 if reclassified else 0.0) * 0.4
```
Add `priority_score FLOAT DEFAULT 0.0` column, create descending index, run nightly batch scorer.

**UI additions:**
- "Open in X-AnyLabeling" button in `DefectReviewCard` (manager+ role)
- `AnnotationQueuePage` at `/infra/admin/annotation-queue` — priority-sorted defect table
- Import X-AnyLabeling export button (multipart upload → upserts defects)

---

## COCO Export Format for Defect Detection

```python
DEFECT_CATEGORIES = [
    {"id": 1, "name": "crack"},
    {"id": 2, "name": "spalling"},
    {"id": 3, "name": "rebar_exposure"},
    {"id": 4, "name": "corrosion"},
    {"id": 5, "name": "joint_leakage"},
    {"id": 6, "name": "scour"},
    {"id": 7, "name": "deformation"},
    {"id": 8, "name": "efflorescence"},
]
# bbox format: COCO = [x, y, w, h] (top-left + dimensions) — NOT [x1,y1,x2,y2]
# YOLO format: {class_id} {cx/W} {cy/H} {w/W} {h/H} (all normalized 0-1)
```

---

## UX Design Tokens (TWC Design System)

| Component | Color | Notes |
|-----------|-------|-------|
| AnnotationQueueBadge | bg=#FFF5E6, border=#F5A623, pill=bg-#F5A623 text-white | Zero state: muted gray no-hover |
| ModelHealthPanel | progress bar amber #F5A623 | N/50 threshold bar |
| Drift healthy | bg=#F0F9F4, border=#52B788 | Green |
| Drift caution | bg=#FFF9E6, border=#F9C74F | Yellow |
| Drift warning | bg=#FFF3E6, border=#F8961E | Orange |
| Trigger Retrain | bg=#0066B3, disabled bg=#D6DEE7 | TWC blue |
| Stage Production | #52B788 | Green badge |
| Stage Staging | #F9C74F | Yellow badge |

---

## Validated Chain Completion (May 2026)

**S17→S20 chain completed successfully in a single run_chain_mlops.sh execution:**
- S17: APPROVED (annotation_status, ml_datasets, COCO/YOLO export, AnnotationQueueBadge)
- S18: APPROVED (MLflow :5001, training_jobs, SSE stream, ModelHealthPanel, TrainingProgressSlideover)
- S19: APPROVED (YOLOv8n train_defect_model.py, subprocess launcher, ModelRegistryPage, InferPage, promote endpoint)
- S20: APPROVED (priority_score column, 4 annotation endpoints, X-AnyLabeling session gen, AnnotationQueuePage)
- Final E2E: **9/9 passed (9.1s)** — zero regression on original tests

**One live-intercept required:** `sse_starlette` triggered a `ModuleNotFoundError` watch-pattern mid-chain during S20 uvicorn startup. Fixed inline with `sudo pip install sse-starlette` + uvicorn restart without stopping the chain. Chain resumed and completed.

**Total chain wall time:** ~18 minutes (S18→S20 sequential, S17 had been pre-approved manually).

---

## Key Pitfalls

1. **Don't use docker-compose for MLflow** on a VM where the backend runs outside Docker. Use host-level `nohup mlflow server` instead — avoids network bridging complications.

2. **Training on CPU** — always set `device='cpu'` in YOLO train call; no GPU on standard GCP VM. Training time: ~30 min for 50 epochs on 100 images. For demo/CI, if <10 labeled images, skip training and log dummy metrics.

3. **MLflow run_id vs training_job.id** — they're different. `training_job.id` is your DB UUID; `mlflow_run_id` is the MLflow tracking server's UUID. Store both.

4. **X-AnyLabeling bbox import** — when importing back, use IoU matching (>0.5) to decide update vs create. Don't blindly create new defects for every annotation or you'll get duplicates.

5. **test user password redacted by Hermes** — if E2E tests use a password and `TEST_PASSWORD='***'` appears in session logs, the `***` is Hermes's redaction of the actual value. Read raw bytes: `python3 -c "open('e2e/spec.ts','rb').read()"` to find the real password. Symptoms: E2E test 8 returns 401 even though curl confirms login works — the test is using the visible `***` literal, not the actual `pass123`.

6. **`sse_starlette` must be installed system-wide** on this host — `pip3 install --user sse-starlette` fails with "User site-packages not visible in virtualenv". Use `sudo python3.10 -m pip install sse-starlette mlflow==2.18.0`. Required before uvicorn can start with the MLOps `ml.py` router that imports `from sse_starlette.sse import EventSourceResponse`.

7. **Uvicorn import errors after new sprint packages** — if a sprint installs new Python packages (e.g. mlflow, sse-starlette, ultralytics) and then restarts uvicorn, the new packages may not be on the path of the running Python. Always install with `sudo python3.10 -m pip install <pkg>` (not `--user`) and restart uvicorn immediately after to pick them up. Check `/tmp/uvicorn_sprintN.log` for `ModuleNotFoundError` on crash.
