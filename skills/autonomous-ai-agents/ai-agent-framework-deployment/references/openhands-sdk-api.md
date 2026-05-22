# OpenHands SDK API Reference (v1.7.0 / SDK v1.19.1)

## Package identity
- `pip install openhands-ai` installs the **SDK edition**, not the full web-server platform
- `openhands.__version__` = `"1.7.0"` but banner says `"OpenHands SDK v1.19.1"` — both refer to the same install
- Full web server (requires Docker) is a separate product

## Key classes (from `openhands.sdk`)

### `LocalWorkspace`
```python
LocalWorkspace(*, working_dir: str | Path, **kwargs)
# working_dir is REQUIRED keyword-only — not 'path'
```

### `Agent`
```python
Agent(
    llm: LLM,                         # required
    tools: list = [],                  # optional tool list
    system_prompt: str | None = None,  # optional
    # ... other optional fields
)
```

### `LLM`
```python
LLM(
    model: str,      # e.g. 'claude-haiku-4-5-20251001'
    api_key: str,    # ANTHROPIC_API_KEY value
)
```

### `LocalConversation`
```python
LocalConversation(
    agent: Agent,                        # required
    workspace: str | Path | LocalWorkspace,  # required
    callbacks: list[Callable] | None = None,  # event callbacks
    max_iteration_per_run: int = 500,
    persistence_dir: str | None = None,  # None = InMemoryFileStore (fine for scripts)
    # ... other optional fields
)
```

### Methods
```python
conv.send_message(message: str | Message, sender: str | None = None) -> None
conv.run() -> None        # SYNCHRONOUS — do NOT await
conv.close() -> None      # also synchronous
```

## Correct usage pattern (verified working)

```python
import os
from openhands.sdk import Agent, LLM, LocalWorkspace, LocalConversation

os.environ['OPENHANDS_SUPPRESS_BANNER'] = '1'

workspace = LocalWorkspace(working_dir='/tmp/my-task')
agent = Agent(llm=LLM(model='claude-haiku-4-5-20251001', api_key=os.environ['ANTHROPIC_API_KEY']))

events = []
conv = LocalConversation(agent=agent, workspace=workspace, callbacks=[lambda e: events.append(type(e).__name__)])

conv.send_message('Your task here')   # BEFORE run()
conv.run()                             # synchronous
conv.close()                           # synchronous

print('Events:', events)
```

## Common errors and fixes

| Error | Cause | Fix |
|---|---|---|
| `TypeError: LocalWorkspace.__init__() missing 1 required keyword-only argument: 'working_dir'` | Passed `path=` instead of `working_dir=` | Use `LocalWorkspace(working_dir='/tmp/foo')` |
| `TypeError: LocalConversation.run() takes 1 positional argument but 2 were given` | Called `conv.run('task string')` | Use `conv.send_message('task')` then `conv.run()` |
| `TypeError: object NoneType can't be used in 'await' expression` | Called `await conv.run()` in async context | `run()` is sync — remove `await` |
| `ImportError: cannot import name 'AppConfig' from 'openhands.core.config'` | Using old full-platform API | Use `OpenHandsConfig` (no AgentConfig); better: use SDK classes directly |
| `WARNING: No persistence_dir provided; falling back to InMemoryFileStore` | No persistence_dir passed | Harmless for scripts — suppress or pass a dir |

## Available top-level SDK exports (openhands.sdk)
Key ones: `Agent`, `AgentBase`, `AgentSettings`, `OpenHandsAgentSettings`, `LocalConversation`, `LocalWorkspace`, `RemoteConversation`, `RemoteWorkspace`, `LLM`, `Tool`, `ToolDefinition`, `Plugin`, `FileStore`, `LocalFileStore`, `Message`, `Event`, `Observation`

## Smoke test (verified 2026-05-16)
```bash
OPENHANDS_SUPPRESS_BANNER=1 ~/openhands-venv/bin/python << 'EOF'
import os
from openhands.sdk import Agent, LLM, LocalWorkspace, LocalConversation

os.environ['OPENHANDS_SUPPRESS_BANNER'] = '1'
# load key from ~/.hermes/.env
with open(os.path.expanduser('~/.hermes/.env')) as f:
    for line in f:
        line = line.strip()
        if line and not line.startswith('#') and '=' in line:
            k, v = line.split('=', 1); os.environ[k] = v

workspace = LocalWorkspace(working_dir='/tmp/oh-smoke')
agent = Agent(llm=LLM(model='claude-haiku-4-5-20251001', api_key=os.environ['ANTHROPIC_API_KEY']))
conv = LocalConversation(agent=agent, workspace=workspace)
conv.send_message('Print only: SMOKE_OK')
conv.run()
conv.close()
EOF
# Expected output includes "SMOKE_OK" and token usage line
```
