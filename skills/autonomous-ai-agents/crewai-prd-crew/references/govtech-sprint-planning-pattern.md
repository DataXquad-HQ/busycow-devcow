# GovTech Proposal → Sprint PRD Pattern

Session: 2026-05-20 (台水 AI 韌性工程管控系統)

## Context

When the input is a government procurement proposal (not a product idea), the standard 3-agent Research+PM+UX crew is overkill. Use a focused 2-agent crew: **PM (sprint decomposer)** + **Tech Architect (spec writer)**.

## Script Structure

```python
from crewai import Agent, Task, Crew, Process, LLM

llm = LLM(model="anthropic/claude-sonnet-4-5")

# ── Constants (hardcoded from Feishu doc read) ─────────────────────────────
PROPOSAL = """
<full proposal text — read from Feishu via Python requests, pasted here>
"""

SPRINT1_DONE = """
<what was already built in Sprint 1 — prevents PM from re-planning>
"""

STACK = """
<confirmed technology choices — PM/Architect must not invent alternatives>
- LLM: Gemini API (台智雲 interim)
- Workflow: Dify 0.10.2
- DB: Baserow 1.28
- Vector: Qdrant
- Agent: Hermes Agent
- Audit: GitHub auto-commit
- No DELETE on Baserow
"""

# ── Agents ─────────────────────────────────────────────────────────────────
pm = Agent(
    role="Product Manager & 提案書解析師",
    goal="將提案書5大情境轉換為Sprint 2-8 PRD，包含deliverable、KPI驗收標準",
    backstory="GovTech AI系統導入資深PM，熟悉台灣政府採購驗收",
    verbose=True, allow_delegation=False, llm=llm,
)

architect = Agent(
    role="系統架構師 & DevOps Lead",
    goal="為每個Sprint提供Dify/Baserow/Hermes/Qdrant具體技術規格",
    backstory="LLM應用系統架構師，產出可由Claude Code直接執行的規格",
    verbose=True, allow_delegation=False, llm=llm,
)

# ── Tasks ──────────────────────────────────────────────────────────────────
prd_task = Task(
    description=f"""
你是PM。以下是提案書、Sprint 1完成狀況、技術選型：

{PROPOSAL}
{SPRINT1_DONE}
{STACK}

規劃Sprint 2-8 PRD（繁體中文）。每Sprint包含：
1. Sprint目標（1句話）
2. 對應情境
3. Deliverables（可demo/截圖驗證）
4. Dify/Baserow/Hermes工作項目
5. 驗收標準（對應提案KPI）
6. 預估工作量
""",
    expected_output="Sprint 2-8 PRD，Markdown，繁體中文",
    agent=pm,
)

tech_task = Task(
    description=f"""
你是技術架構師。根據PM的Sprint PRD，為每個Sprint補充：
1. Dify技術規格（Workflow節點、Knowledge Base）
2. Baserow Schema（Table、欄位、Permission groups）
3. Hermes Agent模組（Python檔名、API調用）
4. Qdrant Collections（RAG相關Sprint）
5. GitHub Audit整合（情境五）
6. 新增env vars
7. Claude Code執行指令（1-3個）

技術選型固定：
{STACK}
""",
    expected_output="每Sprint技術規格，Markdown，繁體中文",
    agent=architect,
    context=[prd_task],
)

crew = Crew(
    agents=[pm, architect],
    tasks=[prd_task, tech_task],
    process=Process.sequential,
    verbose=True,
)

result = crew.kickoff()
with open("output/sprint_prd.md", "w") as f:
    f.write(str(result))
```

## Timing

- PM agent: ~3-4 min (7 sprints)
- Tech Architect: ~3-4 min (detail for each sprint)
- Total: ~8 min

## Output Shape

The Tech Architect's output (second task = final output) contains per-sprint:
- Dify Workflow YAML specs (node names, variables, response mode)
- Baserow table definitions with field types, required flags, options
- Python class stubs for `DifyClient` and `BaserowClient` 
- Qdrant vector dimension + payload schema
- `.env` variable additions

## Key Lessons

1. Hardcode proposal text as Python constant — don't use file reads in crew scripts
2. Proposal → Sprint PRD is a 2-agent crew (PM + Architect), not 4-agent
3. The Tech Architect produces actual code (Python client classes, YAML specs) — much more actionable than a generic PRD
4. Sprint 2 should always be "补齐 Sprint 1 缺口" — connect services, set API tokens, integration test
5. Output saved to `output/sprint_prd.md` (relative path, no doubling issue)
