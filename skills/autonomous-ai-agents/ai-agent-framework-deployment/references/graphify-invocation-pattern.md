# Graphify Invocation Pattern

## How graph building actually works (updated 2026-05-15)

The `graphify` CLI **cannot build graphs with a `graphify .` command**. However, graph building CAN be triggered via the internal `__main__` entry point using the `extract` subcommand.

### Method 1: Direct Python invocation (PREFERRED — no Claude Code needed)

```bash
set -a; source ~/.hermes/.env; set +a
cd /path/to/repo
python3 -c "
import sys, os
sys.argv = ['graphify', 'extract', '.', '--backend', 'claude']
os.chdir('/path/to/repo')
from graphify.__main__ import main
main()
" > dev-output/graphify-log.txt 2>&1 &
```

Run in background with notify:
```python
terminal(
  "set -a; source ~/.hermes/.env; set +a\ncd /repo\npython3 -c \"\nimport sys, os\nsys.argv = ['graphify', 'extract', '.', '--backend', 'claude']\nos.chdir('/repo')\nfrom graphify.__main__ import main\nmain()\n\" > dev-output/graphify-log.txt 2>&1",
  background=True, notify_on_complete=True
)
```

Output when working:
```
[graphify extract] scanning /path/to/repo
[graphify extract] found 10 code, 13 docs, 0 papers, 0 images
[graphify extract] AST extraction on 10 code files...
[graphify extract] semantic cache: 10 hit / 3 miss
[graphify extract] semantic extraction on 3 files via claude...
[graphify extract] wrote graphify-out/graph.json: 227 nodes, 316 edges, 14 communities
[graphify extract] tokens: 6,967 in / 6,843 out, est. cost (~claude): $0.1235
```

### Method 2: Claude Code skill (fallback — slower, uses more turns)

Only use this if Method 1 fails. Set `--max-turns 40` minimum — 30 is not enough for larger repos.

```bash
claude -p "Run the /graphify skill on this repository. Build the full knowledge graph, output graph.json, GRAPH_REPORT.md, graph.html to graphify-out/." \
  --allowedTools "Bash,Read,Write,Edit" \
  --max-turns 40 \
  > dev-output/graphify-log.txt 2>&1
```

**Known failure mode:** `--max-turns 30` causes exit code 1 with `Error: Reached max turns (30)`. Use 40+.

## Available backends for `extract`

```bash
python3 -c "sys.argv=['g','extract','.','--backend','claude']; ..."     # uses ANTHROPIC_API_KEY
python3 -c "sys.argv=['g','extract','.','--backend','gemini']; ..."     # uses GEMINI_API_KEY
python3 -c "sys.argv=['g','extract','.','--backend','openai']; ..."     # uses OPENAI_API_KEY
python3 -c "sys.argv=['g','extract','.','--backend','ollama']; ..."     # local, no key needed
```

## Timing

- `gitnexus analyze` — synchronous, ~5s for most repos. Run first.
- `graphify extract . --backend claude` — 2–5 min, run in background. Cost ~$0.12 for a 10-file repo.
- Semantic caching: subsequent runs are faster (cache hits shown in output)

## What graphify CLI CAN do (post-build)

```bash
graphify path "NodeA" "NodeB" --graph graphify-out/graph.json
graphify explain "ComponentName" --graph graphify-out/graph.json
graphify add <url>     # fetch a URL and add to raw/, update graph
graphify serve         # start HTTP server for web UI
graphify wiki          # generate wiki from knowledge graph
```

## Output files

| File | Content |
|------|---------|
| `graphify-out/graph.json` | Queryable knowledge graph (nodes, edges, communities) |
| `graphify-out/GRAPH_REPORT.md` | God nodes, surprise edges, community summary, suggested questions |
| `graphify-out/.graphify_analysis.json` | Community labels + cohesion scores |
| `graphify-out/.graphify_extract.json` | Raw extraction data |
| `graphify-out/manifest.json` | File registry |

## GRAPH_REPORT.md — what to look for

- **God nodes** (most edges) = core abstractions, highest risk to change
- **Cohesion < 0.10** = community is doing too many things, candidate for splitting
- **Surprise edges** (INFERRED) = undocumented coupling worth investigating
- **Hyperedges** = multi-file functional groups (e.g. "entire pipeline flow")
- **Suggested Questions** = graph-specific queries the architecture is best positioned to answer
