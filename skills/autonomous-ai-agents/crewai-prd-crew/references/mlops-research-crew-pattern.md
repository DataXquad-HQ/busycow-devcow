# MLOps Closed-Loop Research Crew Pattern

Session: May 2026 — InfraInspect MLOps integration research (X-AnyLabeling + MLflow + PyTorch).

## When to Use This Pattern

User asks to **research and plan** MLOps integration into an existing product — NOT to build it yet.
Trigger phrases: "research on improvements", "see how we can integrate", "plan the integration".

This is a **pure research crew** (no BashTool, no execution) — 3 agents produce architecture + UX + sprint plan documents.

## Crew Architecture

```
MLOps Architect → UX Integration Designer → Sprint Planner
     (sequential, each builds on previous context)
```

| Agent | Inputs | Output |
|-------|--------|--------|
| MLOps Architect | Codebase context (models, routers, DB schema) + requirements | Architecture doc: ASCII diagram, data flow, tech choices with rationale, risk table |
| UX Integration Designer | Architecture + design system tokens | UX spec: component names, props interfaces, layout descriptions, interaction states |
| Sprint Planner | Architecture + UX | Sprint plan: exact file paths, migration names, curl-testable ACs, package deps |

## Key Context to Inject

Before writing the crew, read and inject into task descriptions:
1. **Current DB models** (defect.py, etc.) — 60 lines each
2. **Current routers** — endpoint list
3. **Current UX doc** — design system tokens, existing components
4. **Domain context** — who uses it, what data flows, what the closed loop achieves

```python
CURRENT_MODELS   = Path("backend/app/models/defect.py").read_text()[:3000]
CURRENT_UXUI     = Path("dev-output/UXUI_V2.md").read_text()[:4000]
CODEBASE_CONTEXT = f"""
=== STACK ===
Backend: FastAPI + SQLAlchemy async + PostgreSQL + MinIO
Frontend: React + Vite + TypeScript + CesiumJS

=== MODELS ===
{CURRENT_MODELS}

=== DOMAIN ===
<3-5 sentences about what the product does and the closed-loop goal>
"""
```

## Task Description Structure

Each task must embed `SPRINT_SCOPE` with full requirements at the end — NOT separately injected via `context=[]` alone. The context mechanism passes task *output* not *requirements*, so requirements must be in `description`.

```python
task_architecture = Task(
    description=(
        "Research and design ...\n\n"
        "1. DATA FLYWHEEL: ...\n"
        "2. X-ANYLABELING: ...\n"
        ...
        + SPRINT_SCOPE_MLOPS  # append full requirements at end
    ),
    expected_output="800-1200 word architecture document",
    agent=mlops_architect,
)

task_ux = Task(
    description=("Design UI/UX additions...\n" + SPRINT_SCOPE_MLOPS),
    expected_output="700-1000 word UX spec",
    agent=ux_integration_designer,
    context=[task_architecture],  # gets arch output as additional context
)

task_sprint = Task(
    description=("Write sprint plan...\n" + SPRINT_SCOPE_MLOPS),
    expected_output="1000-1500 word SPRINT_PLAN_MLOPS.md",
    agent=sprint_planner,
    context=[task_architecture, task_ux],
)
```

## Output Extraction

```python
outputs = []
for i, task_output in enumerate(crew.tasks):
    if hasattr(task_output, 'output') and task_output.output:
        outputs.append(f"## Task {i+1} Output\n\n{task_output.output.raw}")

final_md = f"# Research Report\n\n{'chr(10).join(outputs)'}"
Path("dev-output/MLOPS_RESEARCH.md").write_text(final_md)
```

## Technology Choices (validated for InfraInspect pattern)

| Decision | Choice | Rationale |
|----------|--------|-----------|
| X-AnyLabeling integration | Deep-link / session file download | It's a PyQt6 desktop app — not web-embeddable. Generate `.xal` JSON with MinIO presigned URLs, Manager downloads and opens locally |
| MLflow hosting | Same host, SQLite backend, local artifact store | No cloud dependency; `mlflow server --backend-store-uri sqlite:///mlflow.db --default-artifact-root ./mlruns --port 5001` |
| Training framework | Ultralytics YOLOv8n (CPU mode) | Fast to retrain on CPU/small GPU; COCO format native; `pip install ultralytics==8.3.0 torch==2.4.0+cpu` |
| Training job runner | `subprocess.Popen` from FastAPI background task | Avoids asyncio event loop blocking; simpler than Celery for single-VM setup |
| SSE progress stream | `sse-starlette` EventSourceResponse | One-way push sufficient; lighter than WebSocket; `pip install sse-starlette` |
| Auto-retrain threshold | 50 new confirmed defects since last training | Configurable; enough data for meaningful improvement without constant retraining |
| Active learning strategy | `priority_score = (1 - ai_confidence)*0.6 + (is_reclassified)*0.4` | Simple uncertainty + human correction weighting |

## Sprint Numbering Note

When prior sprints exist (e.g. 1–16 for a product), MLOps sprints continue from 17. The research output should name them Sprint 17–20 (4 sprints) for the full closed-loop pipeline:
- S17: Data Flywheel (annotation_status, COCO export, queue badge)
- S18: MLflow + SSE (training_jobs, model-health endpoint, UI panels)
- S19: PyTorch Training + Model Registry (real training script, infer endpoint)
- S20: X-AnyLabeling + Active Learning + E2E (session API, import API, queue page)

## Timing

Research crew (no tools, pure generation): ~15–20 min for 3 agents × 800-1200 words each. Run as background with `notify_on_complete=True`.
