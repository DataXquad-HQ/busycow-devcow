# Baserow Dashboard Alternatives — BI Tool Comparison

Research conducted May 2026 for twwater-ai project.

## Summary Recommendation
**Metabase CE + Hermes cron** is the right choice for self-hosted BI on top of Baserow (PostgreSQL backend) in a PoC/early-commercial stage.

## Tool Comparison Table

| Tool | Dashboard/Chart | Scheduled Reports | Form/Input | Deploy | Cost | Verdict |
|---|---|---|---|---|---|---|
| **Metabase CE** | ⭐⭐⭐⭐⭐ | ❌ (paid only) | ❌ | Easy (1 container) | Free | **Recommended** |
| Apache Superset | ⭐⭐⭐⭐⭐ | ✅ free | ❌ | Hard (4+ containers, 4GB RAM) | Free | Overkill for PoC |
| Redash | ⭐⭐⭐⭐ | ⚠️ weak | ❌ | Medium | Free | Inactive project |
| Grafana | ⭐⭐⭐⭐ | ✅ (OSS) | ❌ | Medium | Free/Paid | Time-series focused, awkward for tabular |
| Appsmith | ⭐⭐ | ❌ | ⭐⭐⭐⭐⭐ | Medium | Free | Use for form UIs, not BI |
| Budibase | ⭐⭐ | ❌ | ⭐⭐⭐⭐⭐ | Medium | Free | Same as Appsmith |
| NocoDB | ❌ | ❌ | ⭐⭐⭐ | Easy | Free/Paid | No chart/dashboard at all |
| Lightdash | ⭐⭐⭐⭐ | ❌ (paid) | ❌ | Medium | Free/Paid | Requires dbt project |

## Why NOT Apache Superset for this stack
- Requires: web server + Celery worker + Redis + Chromium (for PDF export)
- RAM minimum: 4GB just for Superset; twwater-ai stack already uses ~3GB
- PDF export needs headless Chrome — adds complexity
- Deployment takes ~1 hour; Metabase takes ~15 minutes
- Configuration file required (`superset_config.py`) — not trivial

## Metabase CE Limitations + Workarounds

### Scheduled Reports (❌ paid feature)
**Workaround:** Hermes cron + Metabase Public Dashboard URL
```
every Monday 08:00 UTC (= 16:00 Taiwan time)
  → Playwright headless: screenshot public dashboard URL
  → send PNG to Feishu group
```
Cost: zero. Requires Playwright installed on VM.

Alternative: Python + psycopg2 + matplotlib directly — skip Metabase entirely for auto-reports.

### No form/input interface
**Workaround:** Baserow Form view (free, mobile-friendly, public URL, no login required)
- Works for contractor weekly fill-ins
- Chinese field names now set — ready for demo

## GCP Firewall Note
**CRITICAL:** GCP VMs block all non-default ports by default.
After deploying Metabase on port 3002, Dify on 8088, Baserow on 8089 — ALL are blocked from the internet until you create a firewall rule.

**gcloud CLI** requires `compute.firewalls.create` IAM permission — often missing on developer accounts.
**Manual fix via GCP Console:**
VPC → Firewall → Create rule → TCP: 8088, 8089, 3002 → source: 0.0.0.0/0

If `gcloud compute firewall-rules create` returns "insufficient authentication scopes" — go to Console, not CLI.
