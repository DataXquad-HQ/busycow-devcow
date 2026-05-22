# Hermes Host VM Profile (as of May 2026)

## Hardware
| Spec | Value |
|---|---|
| Platform | Google Cloud Platform (GCP) |
| OS | Ubuntu 22.04 (Linux 6.8.0-1054-gcp) |
| CPU | AMD EPYC 7B12, 8 cores |
| RAM | 31 GB total (~30 GB available) |
| Disk | 194 GB root (`/dev/root`), ~186 GB free |

## Runtime
| Tool | Version / Notes |
|---|---|
| Hermes Agent | v0.13.0 (2026.5.7) |
| Python | 3.11.15 (via `~/.local/bin/python3.11`) |
| Node.js | v22.22.3 (via `~/.hermes/node/bin/node`) |
| npm | 10.9.8 |
| uv | installed at `~/.local/bin/uv` |
| git | 2.34.1 |
| curl | 7.81.0 (OpenSSL/3.0.2) |

## Installed CLI Tools
| Tool | Purpose |
|---|---|
| ffmpeg / ffprobe | Video/audio processing |
| jq | JSON processing |
| rg (ripgrep) | Fast content search |
| sqlite3 | Local DB |

## Notably Absent
- Docker (not installed)
- gh (GitHub CLI) — not installed
- yt-dlp — not installed
- conda, Rust, Go — not installed
- nginx, redis, postgresql — not installed

## Key Paths
- Hermes config: `~/.hermes/config.yaml`
- Hermes env/API keys: `~/.hermes/.env`
- Hermes skills: `~/.hermes/skills/`
- Claude Code binary: `~/.hermes/node/bin/claude`
- Node global modules: `~/.hermes/node/lib/node_modules/`

## Active Model
- Default: `claude-sonnet-4-6` via Anthropic provider
- Connected platform: Feishu (Lark) via websocket

## Auth Notes
- `ANTHROPIC_API_KEY` is set in `~/.hermes/.env` — reuse for Claude Code, no separate key needed.
- `claude doctor` hangs on this host; use `claude --version` + a live `-p` test to verify health.
