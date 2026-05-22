# Graphify Phase 0 — Invocation Pattern

## The Problem
Claude Code agents building `GRAPH_REPORT.md` reliably exhaust their turn budget reading files and produce only a skeleton (4 lines). Confirmed failure at `--max-turns 60`: agent read ~40 files, hit the limit, wrote nothing meaningful.

## The Fix: Write-First Prompt

Always structure the Graphify prompt as an ordered sequence of (write → read → update) steps, not (read everything → write at the end).

### Prompt Template

```
You are building a knowledge graph report for <PROJECT>. Use WRITE-FIRST: write each section to graphify-out/GRAPH_REPORT.md IMMEDIATELY as you gather each piece of data. Do NOT read everything first then write.

STEP 1 — Write section headers NOW before reading anything:
Write graphify-out/GRAPH_REPORT.md with this full skeleton immediately:
# <PROJECT> Knowledge Graph Report

## 1. Executive Summary
[TO FILL]

## 2. God Nodes (Most-Imported Modules)
[TO FILL]

## 3. Service Dependency Map (Docker)
[TO FILL]

## 4. Backend Module Import Graph
[TO FILL]

## 5. FastAPI Router → Service Dependencies
[TO FILL]

## 6. Database Model Relationships
[TO FILL]

## 7. Frontend Component Tree
[TO FILL]

## 8. API Route ↔ Frontend Client Map
[TO FILL]

## 9. Config & Env Var Map
[TO FILL]

## 10. Surprises & Risks
[TO FILL]

## 11. Sprint N Readiness Checklist
[TO FILL]

STEP 2 — Read docker-compose.yml → update section 3 in the file immediately
STEP 3 — Read services/gx-api/requirements.txt and all Python files → update sections 2, 4, 5, 6 immediately after reading each file
STEP 4 — Read frontend package.json and all .tsx/.ts files → update sections 7, 8 immediately
STEP 5 — Read core/config.py → update section 9 immediately
STEP 6 — Fill section 10 (surprises) and section 11 (readiness) based on all findings
STEP 7 — Write graphify-out/graph.json as a compact node-edge JSON (nodes=files, edges=imports/depends-on)

CRITICAL: After EVERY bash read command, immediately write the findings to the relevant section of GRAPH_REPORT.md. Never batch reads. Read one file → write findings → read next file.
```

### Invocation

```bash
CLAUDE=/home/hunter_lin/.hermes/node/bin/claude
cd /path/to/project

$CLAUDE -p "$(cat /tmp/graphify-prompt.txt)" \
  --allowedTools "Bash,Read,Write" \
  --max-turns 80 \
  > dev-output/graphify-log.txt 2>&1
```

- `--max-turns 80` with write-first: sufficient (GX-GeoShare completed in ~5.5 min, 308 lines)
- `--max-turns 60` with read-then-write: fails (4-line skeleton only)
- Run in background with `notify_on_complete=True`

## Post-Build Steps

### 1. Verify report quality
```bash
wc -l graphify-out/GRAPH_REPORT.md   # expect 200+ lines
head -20 graphify-out/GRAPH_REPORT.md  # check executive summary exists
```

### 2. Store in GBrain
Use `put`, NOT `import` (import requires a directory, not a single file):
```bash
gbrain put <project-name>/graph-report < graphify-out/GRAPH_REPORT.md
# Returns: {"slug": "...", "status": "created_or_updated", "chunks": N}
```

### 3. Update CLAUDE.md
Rewrite CLAUDE.md to embed the graph findings (preserve the `<!-- gitnexus:start -->` block):
- Add `## ⚠️ MANDATORY — Read Before ANY Code Change` section with `graphify-out/GRAPH_REPORT.md` first
- Add `## God Nodes` section with top 5 high-impact files + inbound import counts
- Add `## Known Bugs` section for any bugs the graph surfaced
- Update repository layout to match actual post-sprint structure (not scaffold placeholders)

### 4. Commit (graphify-out/ is gitignored — CLAUDE.md is not)
```bash
git add CLAUDE.md
git commit -m "chore: Phase 0 ingestion — GitNexus + Graphify knowledge graph"
```

## What a Good GRAPH_REPORT.md Contains

For a FastAPI + React stack, the 11 sections should produce:
- **God Nodes**: modules imported by 5+ others (config.py, authStore.ts, registry_client.py)
- **Service Dependency Map**: ASCII art of Docker service graph with health-gate annotations
- **Module Import Graph**: layered ASCII showing routers → services → core → external
- **Frontend Component Tree**: page → component tree with store/API dependencies annotated
- **API Route ↔ Client Map**: table of every frontend function → HTTP verb → URL → backend handler
- **DB Model Relationships**: ERD in ASCII with FK notation
- **Config & Env Var Map**: table of every setting → default → which modules use it
- **Surprises & Risks**: bugs, dead code, missing wiring, implicit coupling
- **Readiness Checklist**: what's done vs what Sprint N needs to build

## Reviewer Hallucination Fix

When a Claude Code reviewer returns BLOCKERs that contradict actual file state:
1. **Do NOT re-run the same prompt** — the reviewer will hallucinate again from the same context
2. Run manual `grep` checks to confirm what's actually on disk
3. If the code IS correct, force the reviewer to grep first, quote output, then verdict:

```bash
$CLAUDE -p "Follow these EXACT steps:
STEP 1: Run 'grep -n \"<pattern>\" <file>' and paste FULL output
STEP 2: Based ONLY on step 1 output (not prior assumptions), answer YES/NO + quote exact lines
STEP 3: Write verdict to dev-output/review-notes.md" \
  --allowedTools "Read,Write,Bash" \
  --max-turns 20
```

This pattern resolved 3 false BLOCKERs in GX-GeoShare Sprint 2 (reviewer had hallucinated stale state for VerticalDatumDialog null init, gxClient URL paths, and MSL in backend whitelist — all were correct on disk).
