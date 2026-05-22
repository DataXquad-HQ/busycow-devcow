# Google Docs: Real Tables via API — Insertion Pattern

Validated May 2026. Produces proper Google Docs tables from structured data using the Docs API batchUpdate.

---

## Core Challenge

The Docs API `insertTable` creates an empty table. You cannot pre-fill cells in the same request. And once a table is inserted, all subsequent character indices shift. Working bottom-up solves both problems.

---

## Proven 4-Step Pattern

### Step 1: Insert all text with `[TABLE_PLACEHOLDER]` markers

Build the full document as a list of typed segments:
- `{"type": "text", "content": "...\n"}`
- `{"type": "heading", "level": 1|2|3, "content": "..."}`
- `{"type": "table", "headers": [...], "rows": [[...], ...]}`

Emit all segments as one text blob. Wherever a table segment appears, emit the literal string `\n[TABLE_PLACEHOLDER]\n` instead.

Insert the entire blob in a single `insertText` request at index 1.

### Step 2: Apply heading styles

Re-fetch the doc. Walk `body.content` to find paragraph text → match against heading segment content → emit `updateParagraphStyle` requests with `namedStyleType: HEADING_1/2/3`.

### Step 3: Insert tables bottom-up (CRITICAL)

Find all `[TABLE_PLACEHOLDER]` paragraphs. Process them in **reverse order** (last to first). For each:

1. Re-fetch doc to get fresh indices (required — previous insertions shifted everything)
2. Find the placeholder paragraph → get its `startIndex`
3. `insertTable` at that position (`rows = len(data_rows) + 1` for header)
4. Re-fetch again to find the newly inserted table's cell paragraph indices
5. Build `insertText` requests for all cells, sorted **reverse by index**
6. Execute cell fills
7. Re-fetch once more, find the `[TABLE_PLACEHOLDER]` paragraph (now shifted), `deleteContentRange` it

### Step 4: Verify

Re-fetch final doc, confirm no `[TABLE_PLACEHOLDER]` strings remain.

---

## Working Script

Full implementation at: `~/projects/aquaoptima-roadmap/build_gdoc.py`

Key patterns from that script:

```python
# Table insertion at placeholder position
batch = [{"insertTable": {
    "rows": n_rows,    # includes header row
    "columns": n_cols,
    "location": {"index": insert_idx}
}}]
docs.documents().batchUpdate(documentId=DOC_ID, body={"requests": batch}).execute()

# Re-fetch to find cell indices — never guess, always re-fetch
doc_content = docs.documents().get(documentId=DOC_ID).execute()

# Cell fill: extract paragraph startIndex from each cell's content[0]
for r_idx, row_elem in enumerate(tbl.get("tableRows", [])):
    for c_idx, cell_elem in enumerate(row_elem.get("tableCells", [])):
        cell_start = cell_elem["content"][0]["startIndex"]
        # insertText at cell_start, reversed order

# Delete placeholder after table is filled
docs.documents().batchUpdate(documentId=DOC_ID, body={"requests": [{
    "deleteContentRange": {
        "range": {"startIndex": del_para["startIndex"], "endIndex": del_para["endIndex"]}
    }
}]}).execute()
```

---

## Pitfalls

- **Never guess indices** — always re-fetch the doc before each table's insertion. Insertions shift all subsequent indices.
- **Bottom-up order is mandatory** — if you insert the first table first, the placeholder positions for all later tables shift and you lose track of them.
- **Table startIndex after insert** — the inserted table appears at `insert_idx + 1` (the `\n` before it takes index 0). Add a fuzzy search: find any `"table"` element within ±2 of `insert_idx`.
- **Cell text at `content[0]["startIndex"]`** — not the cell's `startIndex`. Each cell has a `content` array; the first element is a paragraph; its `startIndex` is where you insert text.
- **Reversed cell inserts** — when filling multiple cells in one batchUpdate, sort by index descending. Otherwise early insertions shift later cells' indices within the same request.
- **Header row styling** — the API doesn't have a "bold first row" shortcut. Issue separate `updateTextStyle` requests for header cells if you need bold.

---

## Charts in Google Docs

Google Docs does not natively render charts. Options:
1. Create chart in Google Sheets → embed as linked image in Doc (updates when Sheet updates)
2. Generate chart as PNG (matplotlib/chart.js screenshot) → upload to Drive → `insertInlineImage` in Doc

For AquaOptima roadmap: Kevin confirmed **tables only, no charts** is the right scope.

---

## User Preference: Platform-First for Document Improvements

When the user asks to "improve" a document with better tables or visuals, always confirm their target platform first. Kevin's documents live in Google Docs — do NOT produce HTML artifacts unless explicitly requested. HTML was wrong; Google Docs with real tables was right.
