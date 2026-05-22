# Known Pitfalls

Collected from production use. Every entry here burned real time.

---

## CrewAI

### 1. CALL commands in backstory → 87+ exploration calls
**Symptom:** Dev agent runs `ls`, `cat`, `grep` in a loop until max_iter is exhausted. Output is `ValueError: None or empty`.
**Cause:** CALL blocks in `backstory` — LLM treats them as context and explores first.
**Fix:** Move all CALL blocks to `task.description`. Backstory describes what NOT to do.

### 2. `Agent()` without `llm=` raises `ValueError: OPENAI_API_KEY is required`
**Cause:** CrewAI defaults to OpenAI if no LLM is specified. Even if `ANTHROPIC_API_KEY` is set.
**Fix:** Always pass `llm=crew_llm` explicitly to every Agent.

### 3. Wrong model names → immediate 404 crash
**Examples of broken names:** `claude-haiku-3-5`, `claude-sonnet-4-5-20251001`, `claude-haiku-3-5-sonnet-20241022`
**Fix:** Always verify with `anthropic.Anthropic().models.list()` before writing crew.

### 4. `max_iter=20` for dev agents → timeouts
**Fix:** `max_iter=8` for dev agents (2-3 Claude Code calls). `max_iter=5` for reviewers.

### 5. `task.output_file` with absolute paths outside project → permission error
**Fix:** Use `output_file=str(OUTPUT_DIR / "filename.md")` with `OUTPUT_DIR.mkdir(parents=True, exist_ok=True)`.

### 6. CrewAI 1.14.4 does NOT use LiteLLM
**Symptom:** `LITELLM_AVAILABLE=False`. Model prefix `anthropic/` routes to `AnthropicCompletion` directly.
**Fix:** Always use `anthropic/<model-id>` format. Don't try to use LiteLLM-style config.

---

## Claude Code CLI

### 7. `claude doctor` hangs in non-PTY
**Fix:** Use `claude auth status --text` + `claude -p "hello" --max-turns 1` instead.

### 8. `--max-turns 30` not enough for Graphify
**Fix:** Always use `--max-turns 40+` for graphify operations.

### 9. Claude Code binary path
On Hermes VM: `~/.hermes/node/bin/claude`. On other machines: `which claude`.

---

## OpenHands SDK

### 10. `await conv.run()` crashes
**Cause:** `LocalConversation.run()` is synchronous (returns None).
**Fix:** Use `conv.run()` — no await.

### 11. `LocalConversation.run(task_string)` crashes
**Cause:** `run()` takes no arguments.
**Fix:** `conv.send_message(task)` BEFORE `conv.run()`.

### 12. `LocalWorkspace(path=...)` crashes
**Fix:** Kwarg is `working_dir`, not `path`. `LocalWorkspace(working_dir='/tmp/foo')`.

### 13. OpenHands requires Python 3.12
**Fix:** Install from deadsnakes PPA on Ubuntu 22.04.

---

## Docker

### 14. Plain `docker` fails on GCP VM
**Cause:** No docker group membership. `/var/run/docker.sock` is root:docker.
**Fix:** Always use `sudo docker` in scripts and crew commands.

### 15. OpenHands named volume → PermissionError on `/.openhands/.jwt_secret`
**Cause:** OpenHands runs as `enduser` (uid 1000), named volumes mount as root.
**Fix:** Use host-path bind mount with `chmod 777`.
```yaml
volumes:
  - /home/user/project/.openhands-state:/.openhands
```

### 16. OpenHands Docker: `docker.all-hands.dev` DNS fails on GCP
**Fix:** Use `ghcr.io/all-hands-ai/openhands:latest` and `ghcr.io/all-hands-ai/runtime:latest`.

### 17. Port 3000 occupied on GCP VM
**Fix:** Map OpenHands to host port 3100: `"3100:3000"`.

---

## GBrain

### 18. `npm install -g gbrain` installs WRONG package
**Cause:** npm name is squatted by unrelated GPU library.
**Fix:** Always `git clone https://github.com/garrytan/gbrain ~/gbrain`.

### 19. `bun link` does NOT create a shell binary
**Fix:** Create `~/.local/bin/gbrain` wrapper manually (see setup.sh).

---

## gstack

### 20. `./setup` fails: `bun is required but not installed`
**Fix:** `PATH=$PATH:~/.bun/bin ./setup` — bun not in default PATH after install.

---

## Graphify

### 21. `graphify .` is not a valid command
**Fix:**
```python
import sys, os
sys.argv = ['graphify', 'extract', '.', '--backend', 'claude']
from graphify.__main__ import main
main()
```

### 22. PyPI package name is `graphifyy` (double-y)
**CLI command** is `graphify` (single y). Install: `pip install graphifyy`.

---

## GitHub

### 23. Fine-grained PATs for org repos return 404
**Fix:** Use classic PAT (`ghp_...`) with `repo` scope for org repos.

### 24. GITHUB_TOKEN env var overrides `gh` account
**Symptom:** `gh auth status` shows the env var token, not your configured account.
**Fix:** `unset GITHUB_TOKEN` before running gh commands, then re-set if needed.

---

## Caddyfile

### 25. Bare hostname → HTTPS redirect loop
**Fix:** Prefix with `http://`: `http://my.domain { ... }` — not bare `my.domain { ... }`.

### 26. `handle` blocks must be multi-line
```caddyfile
# ✅ correct
handle /api/* {
    reverse_proxy backend:8000
}

# ❌ fails: "Unexpected next token after '{'"
handle /api/* { reverse_proxy backend:8000 }
```

### 27. Caddyfile site address must use container port, not host port
**Fix:** Use `:80 { ... }` inside container, not `:8088 { ... }` (the host port).
