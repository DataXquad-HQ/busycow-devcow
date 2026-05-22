# GX-GeoShare Upload Pipeline Wiring Patterns

Session: 2026-05-18 Sprint 17 fix session

## The Three-Layer Upload Bug (all present simultaneously)

When a user drops a file and nothing happens, check all three layers:

### Layer 1: React Component Prop Mismatch (silent failure)

`ProjectDetailPage` was passing:
```tsx
<UploadDropzone
  projectId={projectId}         // ❌ wrong prop name
  onUploadComplete={...}        // ❌ wrong callback name
/>
```

`UploadDropzone` expected:
```tsx
interface UploadDropzoneProps {
  datasetId: string;            // ← what the old interface expected
  onUploadStarted: (entry) => void;
  onUploadUpdated: (entry) => void;
}
```

React silently drops unknown props. The component renders fine. No error. Nothing fires.

**Fix:** Changed `UploadDropzone` prop interface from `datasetId` to `projectId`.
The component now auto-creates a dataset before uploading.

### Layer 2: Missing `createDataset` API function

The upload flow is two-step:
1. `POST /api/v1/projects/{projectId}/datasets` → creates a Dataset record → returns `{id, name, status: "pending"}`
2. `POST /api/v1/datasets/{datasetId}/upload` → uploads file to registry

`gxClient.ts` had `uploadFile(datasetId, file, ...)` but NO `createDataset(projectId, name)`.

**Fix:** Added to `gxClient.ts`:
```typescript
export async function createDataset(projectId: string, name: string): Promise<Dataset> {
  const response = await gxClient.post<Dataset>(`/api/v1/projects/${projectId}/datasets`, { name });
  return response.data;
}
```

Dataset name is derived from the filename (without extension): `baseName(file.name)`.

### Layer 3: Dataset status never promoted

After successful upload, `Dataset.status` stayed `"pending"` forever because:
- The upload router pushed the file to DroneDB Registry
- Nobody updated the local DB record
- No polling mechanism existed to check Registry job status

**Fix in `upload.py`:**
```python
from app.models.project import Dataset, DatasetFile, DatasetStatus, Project  # add DatasetStatus

# After db.add(dataset_file), before await db.commit():
dataset.status = DatasetStatus.completed  # ← "completed" not "ready" or "complete"
await db.commit()
```

**Enum values** (from `models/project.py`):
```python
class DatasetStatus(str, enum.Enum):
    pending = "pending"
    processing = "processing"
    completed = "completed"
```

## Revised UploadDropzone Flow

```
User drops file
    ↓
validateFile(file) — extension check
    ↓
createDataset(projectId, baseName(filename))
    ↓ API call → POST /api/v1/projects/{id}/datasets
    ↓ returns Dataset with id
uploadFile(datasetId, file, { onProgress, cancelToken })
    ↓ API call → POST /api/v1/datasets/{id}/upload
    ↓ returns UploadResponse
if response.requires_vertical_datum:
    setPendingTiff → show VerticalDatumDialog
else:
    entry.status = "complete"
    onUploadUpdated(entry)
onDatasetCreated?.() — triggers ProjectDetailPage to refresh dataset list
```

## UploadProgressPanel Wiring

`UploadProgressPanel` exists as a component but must be explicitly wired in the parent page.
It needs two things from the parent:

```tsx
const [uploads, setUploads] = useState<UploadEntry[]>([]);

const handleUploadStarted = useCallback((entry: UploadEntry) => {
  setUploads(prev => [entry, ...prev]);
}, []);

const handleUploadUpdated = useCallback((entry: UploadEntry) => {
  setUploads(prev => prev.map(u => u.id === entry.id ? entry : u));
}, []);

// In JSX:
<UploadDropzone
  projectId={projectId}
  onUploadStarted={handleUploadStarted}
  onUploadUpdated={handleUploadUpdated}
  onDatasetCreated={() => void loadProjectAndDatasets(projectId)}
/>
{uploads.length > 0 && (
  <div className="mt-4">
    <h4 className="text-sm font-medium text-slate-600 mb-2">Upload Progress</h4>
    <UploadProgressPanel uploads={uploads} onUploadUpdated={handleUploadUpdated} />
  </div>
)}
```

## DatasetPage Upload Overlay Fix

`DatasetPage` has a separate upload overlay (the ⬆ Upload button in the top strip).
It uses `useParams` to get `datasetId` but needs `projectId` for `UploadDropzone`.
The route is `/projects/:projectId/datasets/:datasetId` so both are available:

```typescript
const { projectId, datasetId } = useParams<{ projectId: string; datasetId: string }>();
// ...
<UploadDropzone
  projectId={projectId ?? ""}
  onUploadStarted={handleUploadStarted}
  onUploadUpdated={handleUploadUpdated}
/>
```

## Diagnosis Checklist for "upload does nothing"

1. Check browser Network tab — did `POST /api/v1/projects/{id}/datasets` fire?
   - No → prop mismatch, `createDataset` not called
   - Yes but 404 → `_org_id()` mismatch (see org_id pitfalls below)
2. Did `POST /api/v1/datasets/{id}/upload` fire?
   - No → `createDataset` failed, upload abort path hit
   - Yes but dataset still `pending` → forgot `dataset.status = DatasetStatus.completed`
3. Check `dataset_files` table: `SELECT * FROM dataset_files WHERE dataset_id = '...'`
   - Empty → upload endpoint returned 404 or the file didn't pass validation
   - Has rows → upload worked, status update is the only missing piece

## org_id Pitfall (related to upload 404s)

All dataset routers do: `Project.org_id == org_id` in their `_load_dataset` query.
If `org_id = ""` (no-org user) and the router's `_org_id()` returns user_id instead,
the query does `Project.org_id == user_id` which never matches (projects have `org_id=""`).

**Always use the lenient pattern:**
```python
def _org_id(request: Request) -> str:
    # Empty string OK — single-tenant / no-org mode
    return getattr(request.state, "org_id", None) or ""
```

This matches how `projects.py` has always worked. Empty org_id = personal / single-tenant scope.
