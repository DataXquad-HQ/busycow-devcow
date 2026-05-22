# Google Docs API — Rich Document Construction with Tables

## The Core Problem

`gws` CLI and `docs append` only handle plain text. For structured documents
with real tables, headings, and formatting, you must use the Docs API
`batchUpdate` directly via Python.

## Proven Pattern: Segment-Build → Text-First → Tables Bottom-Up

### Why bottom-up?

The Docs API uses **character indices** that shift every time you insert
content. Inserting a table at index 500 pushes everything after it forward.
If you inserted top-to-bottom, the second table's index is now wrong.
Bottom-up insertion keeps all earlier indices stable.

### Step-by-step

```python
# 1. Define segments as a list: heading | text | table
SEGMENTS = []
def H1(t): SEGMENTS.append({"type":"heading","level":1,"content":t})
def P(t=""): SEGMENTS.append({"type":"text","content":t+"\n"})
def TABLE(headers, rows): SEGMENTS.append({"type":"table","headers":headers,"rows":rows})

# 2. Build full_text — replace every TABLE with a unique placeholder
TEXT_PLACEHOLDER = "\n[TABLE_PLACEHOLDER]\n"
full_text = ""
for seg in SEGMENTS:
    if seg["type"] == "text":    full_text += seg["content"]
    elif seg["type"] == "heading": full_text += seg["content"] + "\n"
    elif seg["type"] == "table":   full_text += TEXT_PLACEHOLDER

# 3. Insert all text in ONE batchUpdate call (index 1)
docs.documents().batchUpdate(
    documentId=DOC_ID,
    body={"requests": [{"insertText": {"location": {"index": 1}, "text": full_text}}]}
).execute()

# 4. Apply heading styles (updateParagraphStyle, namedStyleType=HEADING_1/2/3)
#    Match by paragraph text content → get startIndex/endIndex from doc re-fetch

# 5. For each table, working REVERSED (last → first):
#    a. Re-fetch doc to get fresh indices
#    b. Find first [TABLE_PLACEHOLDER] paragraph
#    c. insertTable at placeholder's startIndex
#    d. Re-fetch doc to find the table element
#    e. Fill cells bottom-up (sorted by startIndex descending)
#    f. Re-fetch doc, delete the [TABLE_PLACEHOLDER] paragraph
```

### Finding an inserted table

After `insertTable`, the table element appears at or near `insert_idx`:
```python
for elem in body_content:
    if "table" in elem and abs(elem["startIndex"] - insert_idx) <= 3:
        table_elem = elem
        break
# Fallback: widen tolerance to 20 chars if not found
```

### Filling cells

Extract cell paragraph startIndex from `tableRows → tableCells → content[0]`:
```python
for r_idx, row in enumerate(tbl["tableRows"]):
    for c_idx, cell in enumerate(row["tableCells"]):
        para_start = cell["content"][0]["startIndex"]
        # insertText at para_start for each non-empty cell
```

Sort all insertText requests by index **descending** before executing — same
bottom-up principle within the table.

### Updating existing tables (replace content)

To rewrite an existing table (not insert a new one):
```python
def find_table(body_content, n_cols, first_header_text):
    """Find by column count + first header cell text."""
    for elem in body_content:
        if "table" not in elem: continue
        if elem["table"].get("columns") != n_cols: continue
        rows = elem["table"].get("tableRows", [])
        first_cell_text = "".join(
            r.get("textRun",{}).get("content","")
            for r in rows[0]["tableCells"][0]["content"][0]["paragraph"]["elements"]
        )
        if first_header_text.lower() in first_cell_text.lower():
            return elem

# To update: for each cell, deleteContentRange (existing text) then insertText (new text)
# Process cells bottom-up (sorted by para_start descending)
```

## Rate Limiting

Docs API write quota: **60 writes/minute/user** (per project).
Large documents (20+ tables, 200+ segments) will hit this.

### Proven safe_update wrapper:
```python
from googleapiclient.errors import HttpError
import time

def safe_update(requests, retries=6, delay=12):
    for attempt in range(retries):
        try:
            docs.documents().batchUpdate(
                documentId=DOC_ID, body={"requests": requests}
            ).execute()
            return
        except HttpError as e:
            if e.resp.status == 429:
                wait = delay * (attempt + 1)
                print(f"Rate limited — waiting {wait}s...")
                time.sleep(wait)
            else:
                raise
    raise Exception("Max retries exceeded")
```

Also add `time.sleep(2–3)` between each table operation proactively.

### Resume pattern

If the script hits quota mid-run, it's safe to resume — just run a
"resume" script that:
1. Re-fetches the doc
2. Counts remaining `[TABLE_PLACEHOLDER]` occurrences
3. Processes only those

```python
placeholder_count = sum(
    1 for elem in body_content
    if "paragraph" in elem and "[TABLE_PLACEHOLDER]" in
    "".join(r.get("textRun",{}).get("content","")
            for r in elem["paragraph"].get("elements",[]))
)
```

## replaceAllText for global string substitution

Useful for post-build cleanup (remove placeholder language, fix labels):
```python
safe_update([{
    "replaceAllText": {
        "containsText": {"text": "old string", "matchCase": True},
        "replaceText": "new string",
    }
}])
```
Batch these in groups of 8 with `time.sleep(3)` between batches.

## Heading Style Application

```python
HEADING_MAP = {1: "HEADING_1", 2: "HEADING_2", 3: "HEADING_3"}
requests = [{
    "updateParagraphStyle": {
        "range": {"startIndex": p["start"], "endIndex": p["end"]},
        "paragraphStyle": {"namedStyleType": HEADING_MAP[level]},
        "fields": "namedStyleType"
    }
}]
```

Match paragraphs by stripping whitespace from both sides before comparing.
Apply all heading requests in a single batchUpdate to minimise quota usage.

## Pitfalls

- **Never insert tables top-to-bottom** — indices shift and all subsequent
  inserts land in the wrong place.
- **Always re-fetch the doc** before finding a table element — stale indices
  cause silent wrong-location inserts.
- **Heading matching can fail** if the same text appears twice — use section
  context or line number proximity as a tiebreaker.
- **Table cell text may include a trailing `\n`** — strip before comparing,
  use `len(current_text)` not `len(full_cell_content)` when deleting.
- **`insertTable` index off-by-one** — the table appears at `insert_idx + 1`
  in some doc states. Use `abs(elem["startIndex"] - insert_idx) <= 3` tolerance.
- **Charts in Google Docs are not natively supported** — only via Sheets embed
  as a linked image. Tables only for rich structured documents.
