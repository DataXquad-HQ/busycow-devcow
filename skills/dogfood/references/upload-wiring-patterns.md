# Upload Wiring Patterns — GX-GeoShare

Patterns where file upload functionality appears to exist in the UI but silently does nothing.
Recorded from GX-GeoShare Sprint 17 debugging.

---

## Pattern 1: Wrong props passed to upload component (silent no-op)

**Symptom:** The upload dropzone renders correctly. User can click it and select a file. No error appears. The file appears to "upload" with no feedback. After page refresh, no dataset appears.

**Root cause:** The parent page (`ProjectDetailPage`) passed props the component doesn't accept:
```tsx
// BROKEN — these props don't exist on UploadDropzone
<UploadDropzone
  projectId={projectId}          // ← UploadDropzone expected datasetId, not projectId
  onUploadComplete={...}         // ← UploadDropzone expected onUploadStarted + onUploadUpdated
/>
```
React silently ignores unknown props. The component's internal `handleUpload()` function references `datasetId` from its prop — which is `undefined` — so the upload call fires to `/api/v1/datasets/undefined/upload` and fails silently.

**Detection:** Compare the component's `interface Props` definition against the JSX usage in the parent page:
```bash
grep -n "interface.*Props\|Props {" services/frontend/src/components/UploadDropzone.tsx
grep -n "UploadDropzone" services/frontend/src/pages/ProjectDetailPage.tsx
```
If the prop names don't match, it's broken.

**Fix:** Align props — either the parent passes what the component expects, OR (better) redesign the component to accept `projectId` and handle dataset creation internally.

---

## Pattern 2: Missing dataset auto-creation step

**Symptom:** Upload fires to the API but returns 404 or "dataset not found" error. No file is stored.

**Root cause:** The GX-GeoShare upload flow requires a two-step process:
1. `POST /api/v1/projects/{projectId}/datasets` → creates a dataset record, returns `{id}`
2. `POST /api/v1/datasets/{datasetId}/upload` → uploads the file to the dataset

If step 1 is skipped, step 2 has no `datasetId` to target.

**Original (broken) design:** `UploadDropzone` accepted a `datasetId` prop, requiring the parent to pre-create the dataset before rendering the dropzone. This was never done.

**Fixed design:** `UploadDropzone` accepts `projectId` and auto-creates a dataset from the filename before uploading:
```tsx
// In handleUpload():
const dataset = await createDataset(projectId, baseName(file.name));
const datasetId = dataset.id;
// Then upload to the new datasetId
await uploadFile(datasetId, file, { onProgress: ... });
```

**Key implementation detail:** `baseName(filename)` strips the extension to use as the dataset name. `orthophoto_wgs84.tif` → dataset named `orthophoto_wgs84`.

---

## Pattern 3: Progress panel exists but never rendered

**Symptom:** Upload starts and completes (network tab shows success), but no progress bar appears. User has no feedback during upload.

**Root cause:** `UploadProgressPanel` component was fully implemented but never imported or rendered in `ProjectDetailPage`. The parent page had no `uploads` state array to pass to it.

**Fix:**
```tsx
// In ProjectDetailPage:
import UploadProgressPanel, { type UploadEntry } from "@/components/UploadProgressPanel";

// State:
const [uploads, setUploads] = useState<UploadEntry[]>([]);

// Handlers:
const handleUploadStarted = useCallback((entry: UploadEntry) => {
  setUploads(prev => [entry, ...prev]);
}, []);
const handleUploadUpdated = useCallback((entry: UploadEntry) => {
  setUploads(prev => prev.map(u => u.id === entry.id ? entry : u));
}, []);

// JSX — show panel only when uploads exist:
{uploads.length > 0 && (
  <UploadProgressPanel uploads={uploads} onUploadUpdated={handleUploadUpdated} />
)}
```

---

## Pattern 4: Dataset list doesn't refresh after upload

**Symptom:** File uploads successfully. Progress bar shows "Complete". Page never updates — "No datasets yet" remains.

**Root cause:** Upload completion calls `onUploadComplete()` (old API) or doesn't call `loadProjectAndDatasets()` at all.

**Fix:** Use `onDatasetCreated` callback fired immediately when the dataset is created (before file upload completes — so the dataset card appears instantly):
```tsx
<UploadDropzone
  projectId={projectId}
  onUploadStarted={handleUploadStarted}
  onUploadUpdated={handleUploadUpdated}
  onDatasetCreated={() => void loadProjectAndDatasets(projectId)}  // ← fires on dataset create
/>
```

---

## Pattern 5: DatasetPage upload overlay — stale `datasetId` prop after dropzone redesign

**Symptom:** Upload overlay on the DatasetPage (`⬆ Upload` button) renders the dropzone but does nothing when a file is selected. No API call visible.

**Root cause:** `DatasetPage` had a separate upload overlay (modal sheet) that still passed `datasetId={datasetId}` to `UploadDropzone` — the old prop interface — after `UploadDropzone` was redesigned to accept `projectId`. This second usage was missed during the redesign.

**Fix:** `DatasetPage` sits at route `/projects/:projectId/datasets/:datasetId`. Destructure both params:
```tsx
const { projectId, datasetId } = useParams<{ projectId: string; datasetId: string }>();
// Then:
<UploadDropzone
  projectId={projectId ?? ""}
  onUploadStarted={handleUploadStarted}
  onUploadUpdated={handleUploadUpdated}
/>
```

**Lesson:** When redesigning a component's prop interface, `grep -rn "ComponentName" src/pages/` to find ALL usages — not just the one you're actively editing. Stale prop usages in secondary pages are a common silent regression.

When upload appears to do nothing, always check these in order:
1. `grep -n "interface.*Props" Component.tsx` — what props does the component actually accept?
2. `grep -n "<Component" Page.tsx` — what props is the parent passing?
3. Do the names match? If not → silent no-op, no API call was ever made.
4. Only if props match → check network tab / backend logs.
