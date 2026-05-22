# AI-Native vs Human Team Comparison Framework

Use this when a stakeholder asks "how does this compare to a traditional dev team?" after a sprint series.

## What to measure

Pull from actual session logs:
- Wall-clock calendar time (git log first/last commit dates, journalctl service start times)
- Active human steering hours (not elapsed — count actual working sessions)
- Lines of code + tests + docs (find src tests docs -name "*.py" -o -name "*.md" | xargs wc -l)
- Test count and pass rate at each sprint gate
- Modules delivered (find src/ -name "*.py" | wc -l)

## Human team estimate methodology

Map each sprint to equivalent human work:
- 1 sprint of pure backend (services, tests, docs) ≈ 2 senior devs × 1 week
- 1 sprint with standards research + bilingual content ≈ add 0.5 weeks for domain expert
- Architecture + PRD ≈ 1 tech lead × 1 week
- QA gate per sprint ≈ 0.5 QA engineer × 1 week
- DevOps (systemd, monitoring) ≈ 0.5 devops × 1 week
- Total person-weeks → divide by team size to get calendar weeks

## Cost estimate

AI side:
- Anthropic API (Claude Code + CrewAI orchestration): ~$80–120 for a 6-sprint build
- VLM inference (OpenRouter/Nebius Qwen): ~$5–10 for test calls
- GCP VM (2 days, 8-core): ~$10
- Total: ~$100–140

Human side:
- Senior engineer fully-loaded cost (SF/HK market): ~$12,000–18,000/person/month
- 21 person-weeks at $15k/month average ≈ $70,000
- VM + infra (56 days): ~$560
- Total: ~$60,000–100,000

## Speed multiplier

Calendar time ratio: human_calendar_weeks / ai_calendar_days × 7
e.g. 7 weeks / 2 days = 24.5× faster

## What the AI approach cannot replace (always include this section)

- Domain knowledge (what hazard types matter for MTR FM operations)
- Stakeholder relationships (approving Phase 2 with MTR ops team)
- Product vision (bilingual requirement, standards citations as non-negotiable)
- Cultural context (Traditional Chinese as first-class requirement, not afterthought)
- Go/no-go judgment at each sprint gate
- Architecture decisions with long-term operational consequences

## MTR-AVIS reference numbers (Sprint 1–6 complete, May 2026)

| Metric | Value |
|---|---|
| Calendar time | 2 days |
| Human steering hours | ~10–11 hrs |
| Production modules | 38 Python files in src/avis/ |
| Total files (src+tests+docs+tools) | 75 |
| Tests delivered | 211 (0 failures) |
| Lines (src+tests+docs) | ~16,458 |
| AI cost | ~US$130 |
| Equivalent human cost | ~US$70,000 |
| Speed multiplier | ~25× |
| Cost multiplier | ~600× |
| PRD compliance after Sprint 6 | 95% |
| Sprints total | 6 (+ Sprint 7 Docker scoped but not executed) |

## Sprint test progression (useful for slide decks)

| Sprint | Tests | Gate |
|---|---|---|
| S1 | 52 | ✅ Core package |
| S2 | 116 | ✅ Escalation + Lark client |
| S3 | 116 | ✅ Systemd services, REST API |
| S4 | 136 | ✅ Taxonomy, 12 YOLO/Qwen prompts |
| S5 | 151 | ✅ RingBuffer, multi-frame VLM, image+clip |
| S6 | 211 | ✅ IM inline, token cache, load tests, scanner E2E |

## Latency reference (writer-only, YOLO not in loop)

| Step | Duration |
|---|---|
| POST /write → 202 | 0s |
| Qwen VLM inference | +1s |
| Auth token (uncached) | +6s |
| Image upload to Drive | +1s |
| Base write + IM send | +1s |
| **Total (uncached token)** | **~9s** |
| **Total (cached token, Sprint 6)** | **~3–4s estimated** |

True E2E (including YOLO) not measured — avis-scanner was inactive during tests (no RTSP source).
YOLO adds ~0.5–2s on GPU, ~3–8s on CPU.

## Sprint 7 (Web Control Panel) — scope launched, pending completion

| Item | Detail |
|---|---|
| Scope | Flask :8080 web control panel, 5 pages |
| Pages | Dashboard (KPI+charts), Tickets, Sources (3 tabs), Scopes, Settings |
| New tests | 244 new tests (target: 455 total) |
| New files | ~51 files, ~5,900 lines |
| Gate | 455+ tests, 0 failures, ≥85% coverage on src/avis/web/ |
| Status | Crew launched, awaiting completion |

## Crew composition for comparison (MTR-AVIS pattern)

| Sprint | Agents | Duration |
|---|---|---|
| Planning + PRD | PM + Architect (Claude Code) | ~2 hrs |
| S1–S3 | PM + Architect + Dev + QA + Reviewer | ~45 min each |
| S4–S6 | PM + Dev + QA + Reviewer (Architect removed — hit max_iter) | ~1–1.5 hrs each |
| S7 | PM + Dev + QA + Reviewer | ~est. 2–3 hrs |

**Key lesson on crew composition:** The Architect agent is valuable for pure planning tasks but consistently hits `max_iter` when it also needs to read files (15+ files in a sprint). Remove the Architect from development sprints — Claude Code explores the codebase autonomously via `FIRST: Read all existing source files...` prompt instruction. Keep Architect only for planning-only crews with no file-reading tools.

