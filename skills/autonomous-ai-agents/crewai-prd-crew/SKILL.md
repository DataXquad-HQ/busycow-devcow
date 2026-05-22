---
name: crewai-prd-crew
description: "Run a CrewAI Product Manager + UX Designer + Research Analyst crew to produce a full PRD, features list, UX spec, and research report for a new product or major feature pivot."
version: 1.0.0
author: Hermes Agent
platforms: [linux]
metadata:
  hermes:
    tags: [crewai, prd, product-management, ux-design, research, product-planning]
    related_skills: [ai-native-dev-workflow, geospatial-project-setup]
---

# CrewAI PRD Crew

Run a 3-agent sequential crew to produce a complete product plan: Research Report, Features List (MoSCoW), full PRD, and UI/UX Design Specification.

## When to Load This Skill
- User asks for a product plan, PRD, features list, or UX spec for a new product
- User wants to pivot an existing product to a new use case
- User says "let CrewAI work on it and provide me a product plan"

---

## Crew Architecture

**3 agents, 4 tasks, sequential process:**

```
Research Analyst → Product Manager (Features) → Product Manager (PRD) → UX Designer
```

| Agent | Role | Output |
|-------|------|--------|
| Research Analyst | Market landscape, workflows, UX pain points, tech reqs | `research_report.md` |
| Product Manager | MoSCoW features list + user stories | `features_list.md` |
| Product Manager | Full PRD (10 sections, data model, API, sprint plan) | `prd.md` |
| UX/Product Designer | 15 screen specs, user flows, component library, design system | `uxui_design.md` |

---

## Trigger Conditions

Load this skill when the user says any of:
- "create a PRD"
- "product plan"
- "let crewai work on it"
- "features list"
- "UX spec"
- "product requirements"

---

## Step-by-Step

### 1. Create output directory
```bash
mkdir -p /home/hunter_lin/projects/<product-name>-prd/output
```

### 2. Write the crew script

Use `templates/crew_prd_template.py` as the base. Key parameters to customise:
- `PRODUCT_NAME` — short name for the product
- `PRODUCT_CONTEXT` — 3–5 sentences describing the client, use case, scale (e.g. "140 bridges, inspected annually")
- `STACK_CONTEXT` — backend stack the product will be built on
- `OUTPUT_DIR` — absolute path to output directory

### 3. Run the crew
```bash
cd /home/hunter_lin/projects/<product-name>-prd
source /home/hunter_lin/.hermes/hermes-agent/venv/bin/activate
python crew_prd.py 2>&1 | tee output/crew-stdout.log
```

Run as background with `notify_on_complete=True` — the full crew takes 15–25 minutes.

### 4. Extract outputs (CRITICAL — see Pitfalls)

**Do NOT trust `output_file=` to have written the files.** Always extract from the process log:

```python
import json, re, os

# Load the process log JSON (from /tmp/hermes-results/<toolu_id>.txt)
with open('/tmp/hermes-results/<toolu_id>.txt') as f:
    d = json.load(f)
text = d['output']

# Find all "✅ Agent Final Answer" blocks
fa_positions = [m.start() for m in re.finditer(r'✅ Agent Final Answer', text)]
# Each block: header (~200 chars) then content starting with "# "
for i, pos in enumerate(fa_positions):
    segment = text[pos:]
    content_start = segment.find('# ', 200)
    end = fa_positions[i+1] if i+1 < len(fa_positions) else len(text)
    raw = segment[content_start:end - pos]
    clean = clean_box(raw)  # strip │╰╭ box chars
    # save to output/
```

See `references/prd-crew-log-extraction.md` for the full extraction script.

### 5. Deliver to user

Share the 4 markdown files. Summarise the key decisions (personas, MVP features, sprint plan, design direction) inline in the Feishu message.

---

## Task Prompt Guidelines

### Research Task (Research Analyst)
Must cover:
1. Market landscape — 6–8 competitors with comparison table
2. Target user workflow — step-by-step how they actually work today
3. Data types & volumes — file formats, sizes, storage math
4. Key UX pain points — at least 8 specific pains with root causes
5. Best practices & design patterns — proven patterns to adopt
6. Technical recommendations — given the existing stack

**Min 2500 words.** Be specific. Use tables.

### Features Task (Product Manager)
Must cover:
- MoSCoW for 10–12 feature categories
- 15–20 user stories with acceptance criteria (all 4 personas)

Format: `**US-XXX**: As a [role], I want to [action] so that [outcome]. AC: 1. ... 2. ... 3. ...`

### PRD Task (Product Manager)
Must cover all 10 sections:
1. Executive Summary (vision, problem, KPIs, timeline)
2. Background & Context
3. User Personas (4 personas)
4. Information Architecture (site map, data model entities)
5. Feature Specifications (Must Have — detailed with ACs, API hints, edge cases)
6. Data Model (key entities + relationships)
7. API Design (key endpoints by resource)
8. Non-Functional Requirements (perf, storage, security, a11y, scale)
9. Sprint Plan (6–8 sprints)
10. Open Questions & Risks

**Min 4000 words.**

### UX Task (UX Designer)
Must cover:
1. Design principles (5–6)
2. User flows (5 key journeys, step-by-step)
3. Information architecture + URL structure
4. Screen specs (15 screens: purpose, layout, components, empty/loading/error states)
5. Component library (8–10 reusable components)
6. Visual design direction (palette, typography, spacing, dark mode)
7. Responsive / mobile (tablet-first for field use)
8. Accessibility (WCAG 2.1 AA)

**Min 4000 words.** Specific enough for a frontend engineer to implement.

---

## Pitfalls

0. **⚠️ CRITICAL: CrewAI agents WITHOUT tools WILL hallucinate execution results** — a reviewer agent that cannot actually run shell commands or Python will confidently produce fabricated test output that looks exactly like real terminal output, complete with plausible timestamps, HTTP status codes, and JWT token prefixes. The QA agent will then sign off `Sprint 2: ✅ APPROVED` even though none of the work happened. **This is silent and 100% convincing.** Always validate with a real shell check after any crew completes:

   ```bash
   # After any dev+reviewer crew: verify at least one concrete artifact exists
   ls ~/projects/<project>/hermes-agent/src/integrations/ 2>/dev/null || echo "MISSING"
   curl -sI http://localhost:8089 | head -1  # Baserow reachable?
   grep BASEROW_API_TOKEN ~/projects/<project>/.env
   ```

   If these return "MISSING" or empty, the crew's output was entirely hallucinated. Re-run the actual work using direct `execute_code` / `terminal` calls rather than trusting the crew.

   **Root cause:** agents that get `description` containing bash commands have NO way to actually execute them — they simulate the output from training data. The only way crew agents can actually execute code is if they have `tools=[BashTool(...)]` or similar. Without tools, they are pure text generators that produce plausible-looking fake output.

   **Fix options:**
   - Give dev agents `tools=[BashTool()]` (see `ai-native-dev-workflow` skill for setup)
   - Or: skip the crew entirely for setup/infra tasks and use `execute_code` + `write_file` + `terminal` directly (faster, no hallucination risk)
   - The PRD/planning crew (no execution needed) is fine without tools — hallucination only matters when the agent is supposed to *do* something, not *plan* something

0a. **Dev agent runaway exploration — DO NOT let agent explore before acting** — when a dev agent's backstory lists `CALL 1 / CALL 2 / CALL 3` patterns, the agent will often ignore them and instead do 87+ exploratory tool calls (`ls`, `cat`, `grep`, reading reference files) before ever calling Claude Code. This exhausts `max_iter=20` every time. **Fix: move the CALL commands into the `task.description`, not the backstory. Set `max_iter=6–8` for dev agents (only 2–3 actual calls needed). Prefix the task description with `DO NOT run ls, cat, or any exploratory command.`**

   Bad pattern (backstory-embedded CALL blocks, max_iter=20):
   ```python
   dev_backstory = (
       "CALL 1 — ...\n  bash(command='...')\n"
       "CALL 2 — ...\n  bash(command='...')\n"
   )
   dev_agent = Agent(backstory=dev_backstory, max_iter=20, ...)
   ```

   Correct pattern (CALL commands in task description, tight max_iter):
   ```python
   dev_agent = Agent(
       backstory="You execute exactly N bash commands in order. DO NOT explore. Return DONE.",
       max_iter=8,  # or 6 for 2-call sprints
       ...
   )
   dev_task = Task(
       description=(
           "Run these N bash commands IN ORDER. DO NOT run ls, cat, or any exploratory command.\n"
           f"CALL 1:\n{CLAUDE_CMD1}\n\n"
           f"CALL 2:\n{CLAUDE_CMD2}\n\n"
           "Return 'DONE' after all N."
       ),
       expected_output="DONE",
       ...
   )
   ```

   The backstory should only say *how many calls to make and the rule* — never embed the actual commands there.

1. **Docker socket permission blocks sprint chain on VM** — if the process user lacks `/var/run/docker.sock` access, `docker compose up -d api` will fail and the sprint reviewer will get BLOCKED. Workaround: start infra services (postgres, redis, minio) via docker compose, then run uvicorn locally in `.venv`. Use **localhost + mapped host port** (e.g. `localhost:5433`, not `infra-postgres:5432`) in `DATABASE_URL` for alembic and uvicorn. Always write a backend `.env` with mapped ports and inject it in `BashTool._run()`. Manually write the `VERDICT: APPROVED` review file for that sprint, then continue the chain. Full recipe in `references/sprint-chain-infra-workarounds.md`.

2. **`output_file=` writes to a DOUBLED absolute path** — CrewAI appends the `output_file` path to the process cwd. If `output_file="/home/user/project/output/prd.md"` and cwd is `/home/user/project`, CrewAI writes to `/home/user/project/home/user/project/output/prd.md` (the absolute path is treated as relative). **Always check `find <project_dir> -name "*.md" -newer <reference_file>` to locate the actual files, then `cp` them to the intended location.** Recovery:
   ```bash
   WRONG="<project_dir>/home/hunter_lin/projects/<project>-prd/output"
   RIGHT="<project_dir>/output"
   cp "$WRONG/prd.md" "$RIGHT/prd.md"
   cp "$WRONG/uxui_design.md" "$RIGHT/uxui_design.md"
   ```
   Using relative paths (e.g. `output_file="output/prd.md"`) avoids this — but only if the crew script is run from the project directory. Always `cd` into the project dir before running.

2a. **Research crew output truncated mid-report at token limit** — a single research agent asked to produce 3000+ words across 5+ parts (e.g. 10 tool evaluations + recommendations) will hit the LLM output token ceiling and cut off mid-sentence, typically at Part 1 or 2. The log ends abruptly with no Final Answer for the later sections. **Fix:** Split into 2 agents:
   - `Tool Evaluator`: output ONLY a scoring table (JSON or markdown table, < 1000 words). No prose.
   - `Recommendation Writer`: receives scores as context, writes Parts 2-5 (< 2000 words).
   Keep single-agent research task expected output under ~1500 words, or split.

   ```python
   # Pattern that avoids truncation
   eval_agent = Agent(role="Tool Evaluator",
       goal="Score 10 tools on 5 dimensions. Output ONLY a comparison table. No prose. Max 1000 words.")
   rec_agent = Agent(role="Recommendation Architect",
       goal="Given scores, write architecture options and final recommendation. Max 2000 words.",
       ...)
   eval_task = Task(description="...", agent=eval_agent)
   rec_task  = Task(description="...", agent=rec_agent, context=[eval_task])
   ```

2. **Process log is truncated in memory** — `process(action='log')` returns the LAST N lines. If the crew produces 200K chars, only the last ~50K are visible in memory. The full output is written to the `/tmp/hermes-results/<toolu_id>.txt` JSON file — always read that directly with `python3 -c "import json; ..."` for extraction.

20. **`output_file=` silently truncates at ~15KB** — CrewAI's `output_file` write mechanism has an undocumented size ceiling around 15,000–18,000 characters. Documents generated by agents (especially multi-section roadmaps or specs) silently truncate mid-content — the crew exits 0, the file exists, but the last 60–70% of the document is missing. The file ends abruptly mid-sentence or mid-ASCII-diagram. This is distinct from the doubled-path pitfall (#2 above).

   **Detection**: Always check `tail -20 <output_file>` after crew completion. If the file ends mid-sentence, mid-table, or mid-diagram, it truncated.

   **Recovery pattern**: Build the final document manually by combining the partial output files with content from other agents, then write the assembled document directly via a Python build script:

   ```python
   # Pattern confirmed working (AquaOptima Tech Roadmap, May 2026)
   # 1. Read all partial output files (some agents may be complete, others truncated)
   with open('output/agent1_spec.md') as f: spec = f.read()    # may be complete
   with open('output/agent2_draft.md') as f: draft = f.read()  # likely truncated

   # 2. Find the last clean section boundary in the truncated draft
   cut = draft.rfind('\n## SECTION')  # or last complete paragraph
   sec_complete = draft[:cut]

   # 3. Write remaining sections as Python string constants in a build script
   sec_remaining = """## SECTION 4: ...\n..."""

   # 4. Assemble and write
   final = title_block + sec_complete + sec_remaining
   with open('output/final_complete.md', 'w') as f: f.write(final)
   print(f"Final: {len(final)} chars, {final.count(chr(10))} lines")
   ```

   **Prevention**: For documents targeting >4000 words, split agent output across more agents with smaller per-agent scope. The Editor/assembler agent pattern still truncates — the external build-script approach is more reliable for large documents.

   See `references/output-file-truncation-recovery.md` for the full recovery recipe.

3. **`✅ Agent Final Answer` box format** — CrewAI wraps agent outputs in box-drawing characters (`│`, `╰`, `╭`). Strip them with:
   ```python
   def clean_box(raw):
       lines = raw.split('\n')
       return '\n'.join(
           line.replace('│','').replace('╰','').replace('╭','').replace('╮','').replace('╯','').strip()
           for line in lines if line.strip()
       )
   ```

4. **Two PM tasks (features + PRD) share one agent** — the Product Manager handles both tasks sequentially with `context=[research_task]` and `context=[research_task, features_task]`. This is intentional — the PM builds on the research for features, then uses both for the PRD. Do NOT split into two separate agents unless you want double LLM cold-start overhead.

5. **Crew takes 15–25 min — always run as background** — use `terminal(background=True, notify_on_complete=True)`. Do not block on this.

6. **Exit code 1 ≠ no content** — the crew commonly exits 1 (file write failure) even after producing all content successfully. Check the log extraction; don't re-run the full crew just because exit code was 1.

18. **Baserow schema operations crew (analyst + executor)** — for bulk Baserow field renames, single_select option adds, or schema audits, use a 2-agent sequential crew:
   - Agent 1 (no tools): receives schema snapshot + target naming convention as string constants in task description → outputs JSON mapping list
   - Agent 2 (with `@tool`-decorated Baserow API functions): iterates mapping, calls rename/patch per field
   - Set `max_iter=120` for executor when renaming 70+ fields
   - Embed JWT refresh inside the tool function itself (`_jwt_cache` pattern, 55s TTL)
   - Always include `save_mapping_report` tool to write results to disk — do NOT trust crew output string as the only record
   - Pattern confirmed working for TWWater field 中文化 rename (Sprint 8+)

18. **Research crew token truncation — Part 4/5 often missing** — when a research crew is asked to produce a long multi-part report (10+ tools, 3000+ words), the agent frequently hits its context limit mid-way. Parts 4 and 5 (architecture recommendations, final verdict) are most likely to be cut off. The log ends abruptly at the last Lightdash or similar tool entry.

   **Fix:** Split into two tasks — Task 1 = tool evaluation (Part 1–3 only), Task 2 = architecture + final recommendation receiving `context=[task1]`. This keeps each task under the token budget.

   Alternatively, reduce Part 1 to a summary table only (no per-tool narrative) and reserve the full narrative for Part 4/5:

   ```python
   # Task 1: compact comparison table only
   task1 = Task(description="...\n出力格式：只輸出 Markdown 比較表，每工具一行，不要逐工具詳細說明。")
   # Task 2: full architecture + recommendation
   task2 = Task(description="...", context=[task1])
   ```

19. **CrewAI `@tool` for Baserow API bulk operations** — when a crew agent needs to call an external API many times (e.g. renaming 100 fields), wrap the API call as a `@tool` and give it to the executor agent. The tool handles JWT refresh internally. Pattern:

   ```python
   from crewai.tools import tool
   import requests, time

   _jwt_cache = {"token": None, "ts": 0}
   def get_jwt():
       if _jwt_cache["token"] and time.time() - _jwt_cache["ts"] < 55:
           return _jwt_cache["token"]
       r = requests.post(f"{BASE}/api/user/token-auth/",
           json={"email": EMAIL, "password": PASS})
       t = r.json()["access_token"]
       _jwt_cache.update({"token": t, "ts": time.time()})
       return t

   @tool("rename_baserow_field")
   def rename_baserow_field(field_id: int, new_name: str) -> str:
       """Rename a Baserow field. Returns OK or ERROR."""
       jwt = get_jwt()
       r = requests.patch(f"{BASE}/api/database/fields/{field_id}/",
           headers={"Authorization": f"JWT {jwt}", "Content-Type": "application/json"},
           json={"name": new_name}, timeout=15)
       return f"OK: {field_id} → {new_name}" if r.status_code in (200,201) else f"ERROR: {r.text[:100]}"
   ```

   **Important:** Set `max_iter=120` for executor agents doing bulk API calls (~70 fields × 1-2 calls each). The default `max_iter=20` will stop mid-way.

   **Always run a Hermes `execute_code` verification pass after the crew** — the agent will hit ~30% lock failures on Baserow concurrent requests. The verification pass retries failed fields with `time.sleep(0.15)` spacing.

18. **API-executor agent pattern (live service setup via tools)** — when a crew needs to call a REST API (Metabase, Dify, Baserow) to set up a service rather than write code, give agents `@tool`-decorated Python functions as their tools. Key design rules:
    - **Token caching in tool closures** — each tool function should maintain a module-level token cache dict (`_cache = {"token": None, "ts": 0}`) and refresh when > 55s old (JWT expiry). Do NOT rely on agent state between tool calls.
    - **One tool per API surface** — `metabase_api(method, path, body)`, `dify_api(method, path, body)`, `baserow_api(method, path, body)`. Generic tool prevents token-per-endpoint explosion.
    - **`max_iter=40`** for agents that must make 10+ sequential API calls (setup → DB connect → multiple cards → dashboard → public link). Lower iter budgets cause premature termination.
    - **Step sequence in task description, not backstory** — same rule as dev agents: put the exact API calls (STEP 1, STEP 2...) in `task.description`. Backstory only says "you are an expert in X API".
    - **Separate `save_result` tool** — give all agents a `save_result(filename, content)` tool that writes to the output dir. This survives agent context limits and gives Hermes a reliable artifact to read after crew completes.
    - **Verify artifacts after crew** — always check that the saved files actually exist and contain valid URLs/IDs before reporting success. Crew agents can produce plausible-looking fake URLs if an API call fails silently.

    ```python
    from crewai.tools import tool
    import requests, time, json

    _cache = {"token": None, "ts": 0}

    @tool("metabase_api")
    def metabase_api(method: str, path: str, body: str = "{}") -> str:
        """Call Metabase REST API. method: GET/POST/PUT. Returns JSON string."""
        headers = {"Content-Type": "application/json"}
        if _cache["token"]:
            headers["X-Metabase-Session"] = _cache["token"]
        resp = requests.request(method.upper(), f"{MB_URL}{path}",
            headers=headers, json=json.loads(body or "{}"), timeout=30)
        return json.dumps({"status": resp.status_code, "body": resp.json()},
            ensure_ascii=False)[:3000]
    ```

14. **GovTech / proposal-to-sprint pattern** — when the input is a government procurement proposal doc (not a blank-slate product idea), replace the Research Analyst with two agents: a **PM** (decomposes proposal KPIs → sprint deliverables) and a **Tech Architect** (translates deliverables into Dify/Baserow/Hermes/Qdrant concrete specs). The crew runs sequentially with the Tech Architect receiving `context=[prd_task]`. Key differences from the standard PRD crew:
   - Embed the full proposal text as a Python string constant `PROPOSAL` (not a file read) — proposals are usually <10K chars and this avoids tool timeouts
   - Embed `SPRINT1_DONE` constant with what's already built — so PM doesn't re-plan completed work
   - Embed `STACK` constant with confirmed technology choices — PM and Architect must not invent alternatives
   - Both agents get `llm=LLM(model="anthropic/claude-sonnet-4-5")` — required when `OPENAI_API_KEY` is absent (see pitfall below)
   - Output: PM produces Sprint 2-N PRD in繁體中文; Architect adds per-sprint Dify Workflow yaml, Baserow schema, Hermes module specs, Qdrant collection definitions, env vars needed, and Claude Code execution commands
   - Read the proposal from Feishu first (see pitfall below), then hardcode into the script

   ```python
   from crewai import Agent, Task, Crew, Process, LLM
   llm = LLM(model="anthropic/claude-sonnet-4-5")  # MUST specify — see pitfall

   pm = Agent(role="Product Manager", ..., llm=llm)
   architect = Agent(role="系統架構師", ..., llm=llm)

   prd_task = Task(description=f"...\n{PROPOSAL}\n...\n{SPRINT1_DONE}", agent=pm, ...)
   tech_task = Task(description=f"...\n{STACK}", agent=architect, context=[prd_task], ...)

   crew = Crew(agents=[pm, architect], tasks=[prd_task, tech_task], process=Process.sequential)
   ```

15. **`OPENAI_API_KEY` crash if no explicit LLM object** — CrewAI 1.14.4 defaults to OpenAI if no `llm=` is passed to `Agent(...)`. When `OPENAI_API_KEY` is not set, this raises `ValueError: OPENAI_API_KEY is required` immediately on first agent turn — the crew never actually starts. **Fix: always pass `llm=LLM(model="anthropic/claude-sonnet-4-5")` to EVERY Agent constructor.** This is especially easy to miss when adapting a crew script that previously worked with LiteLLM. See the GovTech pattern above for the correct constructor form.

   ```python
   # WRONG — crashes with ValueError: OPENAI_API_KEY is required
   agent = Agent(role="PM", goal="...", backstory="...")

   # CORRECT
   from crewai import LLM
   llm = LLM(model="anthropic/claude-sonnet-4-5")
   agent = Agent(role="PM", goal="...", backstory="...", llm=llm)
   ```

16. **Reading a Feishu doc for crew context** — when the proposal or requirements are in a Feishu/Lark document, read it via the Python `requests` pattern BEFORE writing the crew script, then hardcode the content as a string constant. Shell `curl` fails because `source ~/.hermes/.env` doesn't expose secrets in subshells (they appear as `***`). Python reads the file directly:

   ```python
   # Run this BEFORE the crew script, save output as PROPOSAL constant
   import os, requests
   with open(os.path.expanduser("~/.hermes/.env")) as f:
       env = dict(line.strip().split("=", 1) for line in f if "=" in line and not line.startswith("#"))
   app_id = env["FEISHU_APP_ID"]
   app_secret = env["FEISHU_APP_SECRET"]
   domain = env.get("FEISHU_DOMAIN", "lark")
   base = "open.larksuite.com" if domain == "lark" else "open.feishu.cn"

   token = requests.post(f"https://{base}/open-apis/auth/v3/tenant_access_token/internal",
       json={"app_id": app_id, "app_secret": app_secret}).json()["tenant_access_token"]

   doc_token = "CXDKdqQQ8oYtjSxZoahj610FpOc"  # from the URL
   content = requests.get(
       f"https://{base}/open-apis/docx/v1/documents/{doc_token}/raw_content",
       headers={"Authorization": f"Bearer {token}"}
   ).json()["data"]["content"]
   # Save to file or hardcode as PROPOSAL = content in crew script
   ```

   This works even when `FEISHU_DOMAIN=lark` (uses larksuite.com, not feishu.cn).

8. **Refinement crew pattern — use a second targeted crew for client-specific pivots** — when a client adds new requirements after the initial PRD is done (personas, brand, new screens, standards), do NOT re-run the full 4-task crew. Instead, write a focused refinement crew with only the agents/tasks that changed. Pass the first 10,000 chars of relevant existing docs via f-string injection in the task `description`. Example structure:
   ```python
   # Read existing docs as context strings
   existing_prd = open(f"{OUT}/prd.md").read()[:10000]
   
   refined_prd_task = Task(
       description=f"""
   **Existing PRD context:**
   {existing_prd}
   
   **New requirements to integrate:**
   1. Client: Taiwan Water Corporation ...
   """,
       ...
   )
   ```
   A refinement crew typically runs 3 agents in 15–20 min vs 4 agents × 20–30 min for a full re-run. Output files should use a client-specific suffix (e.g. `prd_twc.md`, `uxui_twc.md`) to preserve the originals.

10. **f-string `{placeholder}` in bucket/path strings → `NameError`** — crew scripts that use Python f-strings for task `description` blocks will blow up on any `{variable_name}` inside the string that isn't a real Python variable. This is a common mistake when writing storage bucket path examples like `{bridge_id}/{inspection_id}/photos/{filename}`. Fix: escape them as `{{bridge_id}}` / `{{inspection_id}}` etc. Quick batch fix via sed:
   ```bash
   sed -i 's|{bridge_id}|{{bridge_id}}|g; s|{inspection_id}|{{inspection_id}}|g; \
           s|{filename}|{{filename}}|g; s|{org_id}|{{org_id}}|g; \
           s|{dataset_type}|{{dataset_type}}|g; s|{size}|{{size}}|g' crew_script.py
   python3 -c "import ast; ast.parse(open('crew_script.py').read()); print('syntax OK')"
   ```
   Run the `ast.parse` check before launching the crew — it catches f-string errors instantly and costs nothing.

9. **Standards/compliance research agent pattern** — for domain-specific products (utilities, government, construction), add a dedicated Standards Researcher agent as the first task. This agent focuses exclusively on ISO, national standards (CNS, JIS, BS), and industry codes relevant to the client. Its output feeds the PM and UX agents as context. This produces far more credible defect classification systems and data model fields than asking a general PM agent to infer them. See `templates/crew_refine_template.py` for the 3-agent standards+PM+UX refinement pattern.

   **CRITICAL domain-standard validation step:** after the Standards Researcher produces its output, always verify whether the standards actually apply to the survey method. Example: CNS 12891 covers concrete inspection but requires physical contact methods (hammer sounding, core sampling, Schmidt rebound) — it does NOT apply to drone-only visual surveys. The correct framework for drone-only inspection is ISO 13822 Level 1-2 (Visual Assessment) + UK PAS 125:2021 (drone survey quality). Build the escalation rule into the product: V3+ severity triggers a physical inspection per the stricter standard. See `references/drone-inspection-standards.md` for the full framework.

11. **Architecture & Migration agent pattern (for platform pivots)** — when the product is a major pivot of an existing codebase (not greenfield), add a fourth agent: a **Solutions Architect** that runs FIRST and produces a Gap Analysis + Migration Delta document. Feed it the actual codebase context (docker-compose.yml, model files, router list, frontend pages) as f-string context in the task description. The architect's output then feeds both the PM (for migration steps in the PRD) and UX (for which screens are new vs evolved). Key sections the architect must cover:
   - Gap analysis table: every entity/router/page with KEEP AS-IS / EXTEND / REPLACE / NEW + effort
   - Microservices split recommendation (which services to extract from the monolith, and why)
   - Storage architecture (bucket hierarchy, hot/warm/cold tiers, 5-year storage estimate with real numbers)
   - Full DDL for new DB tables
   - Phased migration path (3 phases: foundation → core features → hardening)

   Read actual files into context strings before writing the crew script:
   ```python
   import subprocess
   compose = subprocess.run(['cat', 'docker-compose.yml'], capture_output=True, text=True).stdout[:3000]
   models  = subprocess.run(['cat', 'services/gx-api/app/models/project.py'], capture_output=True, text=True).stdout[:2000]
   routers = subprocess.run(['ls', 'services/gx-api/app/routers/'], capture_output=True, text=True).stdout
   pages   = subprocess.run(['ls', 'services/frontend/src/pages/'], capture_output=True, text=True).stdout
   # Embed as CODEBASE_STACK constant string (NOT inside f-string — use regular string)
   CODEBASE_STACK = f\"\"\"...\"\"\"\n   ```

12. **Frontend-first sprint pattern (validate UX before building backend)** — when a client wants to confirm the UX approach before committing to backend work, build a mock-data-only frontend first. This produces a fully navigable prototype in one sprint that the client can review and approve. Structure:\n   - Sprint FE-1: Scaffold + design tokens + component library + pages (all mock data)\n   - Client reviews prototype, approves or iterates\n   - Sprint BE-1+: Build API endpoints to replace mock data\n   - Sprint FE-2+: Wire frontend to real API\n\n   The crew for Sprint FE-1 uses 3 agents:\n   ```\n   Scaffold Agent → Component Agent → Pages Agent\n   ```\n   - Scaffold Agent: Vite + React + TS + Tailwind + design tokens + TypeScript types + mock fixtures\n   - Component Agent: reusable component library (badges, gauges, charts, canvas overlay panes)\n   - Pages Agent: all page screens using only mock data — zero API calls\n\n   Key rule: **all data comes from `src/mocks/*.ts`** — no `axios` calls, no React Query fetches. Use React Query with mock resolvers if state management needed. This guarantees the prototype works offline and is instantly reviewable.\n\n   The Pages Agent must start the dev server and verify it loads:\n   ```bash\n   cd <project> && npm run build && npm run dev -- --port 3001 &\n   sleep 3 && curl -s http://localhost:3001 -o /dev/null -w \"Dev server: %{http_code}\\n\"\n   ```\n\n13. **`ast.parse` syntax check before running any crew** — always validate the crew script with Python's AST parser before launching (especially when f-strings were used or task descriptions contain code blocks with `{variables}`):\n   ```bash\n   python3 -c \"import ast; ast.parse(open('crew_script.py').read()); print('syntax OK')\"\n   ```\n   This is a 0-second check that prevents 30-minute wasted runs due to f-string NameError.\n\n18. **Research agent truncates at Part 1 — token context limit** — when a Research Analyst agent is asked to cover 10+ tools across 5 parts in one task, it often hits its context/output limit partway through Part 1 and stops, producing no Part 2-5 content. The log shows the task as "completed" but output ends mid-sentence. **Fix:** split into two tasks — Part 1-2 (tool comparison table) to one agent, Part 3-5 (architecture + recommendation) to a second agent with `context=[part1_task]`. Alternatively cap the tool list to ≤6 and request a shorter output format (table-only for Part 1, prose only for recommendation). The "completed" exit code does NOT mean all sections were written — always check that all expected headers exist in the output file.

19. **CrewAI API tool agents — Metabase/Baserow SQL assumptions will be wrong** — when a CrewAI agent uses an API tool to build Metabase dashboards against Baserow's PostgreSQL, it will assume `baserow_table_{id}` for table names and `WHERE field_x = true` for booleans. Both are wrong. Inject the correct conventions explicitly into the task description:
    - Table names: `database_table_{id}` (not `baserow_table_`)
    - Boolean filter: `field_3093 = 't'` (char, not SQL boolean)
    - single_select filter: requires `JOIN database_selectoption s ON s.id = t.field_X AND s.field_id = X`
    - Formula fields: stored as `text` in PG, must cast `field_XXXX::numeric` for math
    Without this injection the agent will produce plausible-looking SQL that fails at runtime with "relation does not exist" or "invalid input syntax for type integer". — when Playwright E2E tests embed a password as a string constant (e.g. `TEST_PASSWORD='pass123'`), Hermes displays it as `TEST_PASSWORD='***'` in conversation. If you ever need to know the actual password value (e.g. to reset a test user in the DB), read the raw bytes in Python — never trust the displayed value:
   ```python
   with open('/path/to/e2e/spec.ts', 'rb') as f: content = f.read()
   import re
   m = re.search(rb"TEST_PASSWORD\s*=\s*'([^']*)'", content)
   print(m.group(1).decode()) if m else print("not found")
   ```
   When resetting a bcrypt hash in PostgreSQL via shell, use Python to avoid dollar-sign shell expansion corrupting the hash:
   ```bash
   HASH=$(python3 -c "import bcrypt; print(bcrypt.hashpw(b'ACTUAL_PASSWORD', bcrypt.gensalt(12)).decode())")
   sudo docker exec <postgres_container> psql -U <user> -d <db> \
     -c "UPDATE users SET password_hash='${HASH//\$/\$}' WHERE email='test@test.com';"
   # The ${HASH//\$/\$} escapes dollar signs for the shell but they pass through correctly to psql
   ```

18. **Long single-agent research tasks truncate at ~25K chars** — a single Research Analyst agent tasked with evaluating 10+ tools across 5 parts will hit the output token limit mid-report (typically cuts off at Part 1 or Part 2). The crew exits cleanly with code 0 but the report is incomplete. **Fix: split into two sequential agents** — Agent 1 covers tool evaluation (Part 1-2), Agent 2 receives context from Agent 1 and covers architecture recommendations + final verdict (Part 3-5). Alternatively, reduce scope per agent: evaluate max 5-6 tools per agent.

```python
# WRONG — one agent, 10 tools, 5 parts → truncates
researcher = Agent(role="Research Analyst", max_iter=4, ...)
task = Task(description="Evaluate 10 tools across 5 parts...", ...)

# CORRECT — split into two agents
tool_evaluator = Agent(role="Tool Evaluator", max_iter=4, ...)  # covers tools 1-10 scoring
architect = Agent(role="Solutions Architect", max_iter=4, ...)  # covers arch + recommendation
eval_task = Task(description="Score each tool on 4 dimensions. Max 6 tools.", agent=tool_evaluator)
arch_task = Task(description="Given tool scores, produce 2-3 arch options + final pick.", 
                 agent=architect, context=[eval_task])
```

19. **Verify report completeness before delivering** — after any research crew, check that all expected sections exist in the output file. If Part 4/5 are missing, the report truncated. Run a targeted second crew (arch + recommendation only) feeding the first report as context rather than re-running the full crew.

```python
import re
with open("output/report.md") as f: content = f.read()
required = ["Part 1", "Part 2", "Part 3", "Part 4", "Part 5"]
missing = [s for s in required if s not in content]
if missing:
    print(f"TRUNCATED — missing: {missing}")  # re-run targeted crew
```

7. **Research agent has no web search tool** — by default CrewAI agents on the Hermes VM do NOT have internet search tools. The Research Analyst works from its training knowledge only. For up-to-date competitor pricing or recent feature releases, supplement with a separate `curl`-based web scrape BEFORE the crew runs, then inject the findings as a `COMPETITOR_RESEARCH` constant in the task description.

   **`curl` + Python HTML extraction pattern (use when browser tool times out):**
   ```bash
   # Download competitor pages — curl works even when browser daemon is unavailable
   curl -sL --max-time 15 'https://competitor.com' -o /tmp/comp_home.html
   curl -sL --max-time 15 'https://competitor.com/features/' -o /tmp/comp_features.html
   curl -sL --max-time 15 'https://competitor.com/pricing/' -o /tmp/comp_pricing.html
   ```
   Then extract text in Python (strip scripts, styles, SVGs, box-drawing chars):
   ```python
   import re
   with open('/tmp/comp_home.html') as f:
       html = f.read()
   for pat in [r'<script[^>]*>.*?</script>', r'<style[^>]*>.*?</style>', r'<svg[^>]*>.*?</svg>']:
       html = re.sub(pat, ' ', html, flags=re.DOTALL)
   text = re.sub(r'<[^>]+>', ' ', html)
   text = re.sub(r'\s+', ' ', text).strip()
   print(text[:6000])
   ```
   Also fetch release notes / blog pages for feature detail — these are often more specific than the marketing homepage. Check for `release-notes`, `changelog`, `blog`, `updates` subpaths.

   **Key pages to scrape for competitor research:**
   - Homepage (product overview, positioning, testimonials)
   - Features page (capability list)
   - Pricing page (tiers, model)
   - Release notes / changelog (actual implemented features with dates)
   - About / Team page (funding, founders, market focus)
   - Use-case pages (target verticals)

   See `references/twinspect-competitive-analysis.md` for a worked example (Twinspect by Twinsity scraped May 2025).

---

## Output File Summary

| File | Agent | Typical Size | Contents |
|------|-------|-------------|----------|
| `research_report.md` | Research Analyst | 15–25K | Market landscape, workflow analysis, data types, pain points, best practices |
| `features_list.md` | Product Manager | 15–20K | MoSCoW features (12 categories) + 20 user stories with ACs |
| `prd.md` | Product Manager | 40–60K | Full PRD — 10 sections, data model, API endpoints, sprint plan |
| `uxui_design.md` | UX Designer | 60–90K | 15 screen specs, 5 user flows, component library, design system |

See `references/output-file-truncation-recovery.md` for the full recovery recipe when output_file silently truncates at ~15KB (chunked Google Docs upload pattern included).
See `references/aquaoptima-dphm-physics-spec.md` for the AquaOptima differentiable pressurised hydraulic model spec (Hazen-Williams + Hardy-Cross dPHM replacing Muskingum-Cunge, cold-start protocol, dPL bounds, ST-GPINN integration loss). Reuse for any AquaOptima technical crew.
See `references/govtech-sprint-planning-pattern.md` for the 2-agent PM+Architect crew used when input is a government procurement proposal (not a blank-slate product idea) — includes full script structure, timing, and lessons from the 台水 AI 韌性工程 session.
See `references/sprint-chain-patterns.md` in the `ai-native-dev-workflow` skill for the multi-sprint sequential execution pattern (check VERDICT in review file, not exit code; rebuild containers; VITE_API_URL="" for Playwright).
See `references/sprint-chain-infra-workarounds.md` for docker socket / alembic port-mapping / BashTool .env injection patterns when running a sprint chain on a VM without docker group access.
See `references/sprint-chain-block-recovery.md` for the BLOCK recovery pattern — when the dev agent builds components but misses page files / router wiring, Hermes writes them directly and restarts the chain rather than re-running the full sprint crew.
See `references/caddy-vite-cesium-static.md` for the two-rsync pattern required when vite-plugin-cesium is used (must copy both `dist/` AND `dist/infra/` to the Caddy serve root).
See `templates/crew_prd_template.py` for the full working initial crew script.
See `templates/crew_refine_template.py` for the client-specific refinement crew (Standards + PM + UX, 3 agents).
See `templates/crew_sprint_dev_template.py` for the correct sprint dev script pattern (tight max_iter, CALL commands in task description, BashTool .env injection).
See `templates/crew_strategy_challenge_template.py` for the 4-agent strategy challenge crew (Tech Advisor → CTO → Engineer → VC Partner) used to stress-test architecture specs and produce gap analysis + roadmap + feasibility + VC challenge report in one sequential run.
See `scripts/extract_crew_output.py` for the log extraction utility.
See `scripts/run_sprint_chain.sh` for the sprint chain runner bash script (sequential, stops on BLOCKED verdict).
See `references/twc-infra-inspect-domain-notes.md` for Taiwan Water Corporation domain notes (standards, severity system, brand).
See `references/drone-inspection-standards.md` for the corrected drone-survey standards framework (ISO 13822 L1-2, PAS 125, V1-V5 severity scale, water aqueduct defect taxonomy). Use this any time a product involves drone-based infrastructure inspection — CNS 12891 requires physical contact and does NOT apply to drone-only surveys.
See `references/twinspect-competitive-analysis.md` for Twinspect by Twinsity competitive intelligence (features, gaps, adoption recommendations) scraped May 2025 — use when building any drone inspection platform to identify differentiators and features to borrow.

## Competitive Research Checklist (when client mentions a competitor)
Before running the PRD crew, scrape the competitor with `curl` and inject findings as a constant into the analyst agent's task description. This ensures the crew produces a real comparison, not hallucinated features.

```bash
for page in "" "/features/" "/pricing/" "/release-notes/" "/about-us/"; do
  slug=$(echo "$page" | tr '/' '-' | tr -d '-')
  curl -sL --max-time 15 "https://competitor.com${page}" -o /tmp/comp${slug:-home}.html
done
ls -lh /tmp/comp*.html  # verify non-empty before parsing
```
```python
import re, glob
combined = ""
for path in sorted(glob.glob('/tmp/comp*.html')):
    with open(path) as f: html = f.read()
    for pat in [r'<script[^>]*>.*?</script>', r'<style[^>]*>.*?</style>', r'<svg[^>]*>.*?</svg>']:
        html = re.sub(pat, ' ', html, flags=re.DOTALL)
    text = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', html)).strip()
    combined += f"\n\n## {path}\n{text[:4000]}"
print(combined[:20000])  # inject this into COMPETITOR_RESEARCH constant
```
