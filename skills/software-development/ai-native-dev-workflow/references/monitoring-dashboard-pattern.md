# Monitoring Dashboard Pattern — Overnight AI Builds

Validated pattern for running a lightweight monitoring control centre alongside
an autonomous multi-sprint build so the user can observe progress in real time.

## Two-Service Stack

| Service | Port | Purpose |
|---|---|---|
| **Netdata** | 19999 | VM health: CPU, RAM, disk I/O, per-process (1s resolution) |
| **Streamlit** | 8501 | Project-specific: live logs, file progress tree, sprint status |

## Netdata — One-Line Install

```bash
curl https://get.netdata.cloud/kickstart.sh > /tmp/netdata-kickstart.sh
sh /tmp/netdata-kickstart.sh --non-interactive --dont-start-it
sudo systemctl start netdata && sudo systemctl enable netdata
# Verify
curl -s http://localhost:19999/api/v1/info | python3 -c "import sys,json; d=json.load(sys.stdin); print('version:', d.get('version'))"
```

Takes ~60s. Serves full real-time dashboard at `http://<IP>:19999` immediately.

## Streamlit Dashboard — monitor_app.py Pattern

Install: `/path/to/venv/bin/pip install streamlit -q`

Launch (background, headless):
```bash
terminal(background=True,
  command='/path/to/venv/bin/streamlit run monitor_app.py '
          '--server.port 8501 --server.address 0.0.0.0 '
          '--server.headless true --browser.gatherUsageStats false')
# Verify readiness
curl -s -o /dev/null -w "%{http_code}" http://localhost:8501/healthz
# → 200
```

## Streamlit App Structure (3-tab pattern)

```python
import streamlit as st
import subprocess, time, pathlib, glob

# ── Sidebar: system status ─────────────────────────────────────────────────
with st.sidebar:
    st.title("🚇 PROJECT NAME")
    cpu = subprocess.run(["bash","-c","top -bn1 | grep 'Cpu(s)' | awk '{print 100-$8}'"],
                         capture_output=True, text=True).stdout.strip()
    st.metric("CPU Usage", f"{float(cpu):.1f}%")
    st.progress(min(float(cpu)/100, 1.0))
    mem = subprocess.run(["bash","-c","free -m | awk '/Mem:/{printf \"%.0f/%.0f MB\", $3, $2}'"],
                         capture_output=True, text=True).stdout.strip()
    st.metric("RAM", mem)
    st.markdown("[Open Netdata →](http://IP:19999)")
    refresh_sec = st.slider("Auto-refresh (sec)", 2, 30, 5)

tab1, tab2, tab3 = st.tabs(["📋 Live Log", "📁 File Progress", "📈 Sprint Status"])

# ── Tab 1: Live log ────────────────────────────────────────────────────────
with tab1:
    log_files = sorted(glob.glob(f"{DEV_OUT}/*.log") + glob.glob(f"{DEV_OUT}/*.txt"),
                       key=os.path.getmtime, reverse=True)
    if log_files:
        selected = st.selectbox("Log file", log_files, format_func=lambda x: pathlib.Path(x).name)
        lines = st.number_input("Lines to tail", min_value=20, max_value=500, value=80)
        content = subprocess.run(["tail", f"-{lines}", selected], capture_output=True, text=True).stdout
        st.code(content, language="", wrap_lines=True)

# ── Tab 2: File tree ────────────────────────────────────────────────────────
with tab2:
    result = subprocess.run(["find", SRC_DIR, "-type", "f", "-name", "*.py",
                              "!", "-path", "*__pycache__*"], capture_output=True, text=True)
    py_files = sorted(f for f in result.stdout.strip().splitlines() if f)
    groups = {}
    for fp in py_files:
        rel = pathlib.Path(fp).relative_to(REPO)
        pkg = "/".join(rel.parts[:-1])
        groups.setdefault(pkg, []).append(rel.parts[-1])
    for pkg, files in sorted(groups.items()):
        with st.expander(f"📦 {pkg}/  ({len(files)} files)", expanded=True):
            for f in sorted(files):
                fp = pathlib.Path(REPO) / pkg / f
                size = fp.stat().st_size if fp.exists() else 0
                mtime = time.strftime("%H:%M:%S", time.localtime(fp.stat().st_mtime)) if fp.exists() else "-"
                st.markdown(f"&nbsp;&nbsp;`{f}` &nbsp; {size:,} bytes &nbsp; _{mtime}_",
                            unsafe_allow_html=True)

# ── Tab 3: Sprint status ────────────────────────────────────────────────────
with tab3:
    test_file = pathlib.Path(f"{DEV_OUT}/test-results.txt")
    if test_file.exists():
        content = test_file.read_text()
        lines = [l for l in content.splitlines() if "passed" in l or "failed" in l]
        if lines:
            summary = lines[-1]
            st.success(f"🧪 Tests: {summary}") if "failed" not in summary else st.error(f"🧪 Tests: {summary}")

# ── Auto-refresh ────────────────────────────────────────────────────────────
time.sleep(refresh_sec)
st.rerun()
```

## Headless Screenshot on GCP VMs (snap Chromium blocked by AppArmor)

Chromium installed via `snap` on Ubuntu 22.04 GCP VMs **cannot take screenshots** in headless mode — AppArmor blocks dbus/zygote access even with `--no-sandbox` and `xvfb-run`. Symptoms: `xdg-settings: not found`, `AppArmor policy prevents this sender`, zero-byte screenshot file after 120s timeout.

**Workaround: Pillow-based renderer (pure Python, always works)**

1. Fetch the page HTML with `curl -b "session=<cookie>" http://localhost:PORT/ui/PAGE`
2. Parse with BeautifulSoup to extract text content, nav items, headings, tables
3. Render a 1400×900 PNG with `PIL.Image` + `PIL.ImageDraw` + `PIL.ImageFont`
4. Send the PNG as a Feishu media attachment

```python
from PIL import Image, ImageDraw
import requests, subprocess

# Step 1: Save HTML
subprocess.run(["curl", "-s", "-b", f"session={cookie}", url, "-o", f"/tmp/page_{name}.html"])

# Step 2: Delegate rendering to a subagent
# (subagent reads HTML, renders Pillow image, saves to /tmp/avis_final_{name}.png)
```

The rendered Pillow screenshot shows actual page structure (sidebar, headings, cards, tables) accurately enough for stakeholder review. It won't show CDN-loaded CSS/JS but the content and layout are correct.

**Alternative for future:** Install `playwright` via pip (not snap) and use `playwright install chromium` — this installs a non-snap Chromium that is NOT restricted by AppArmor. But requires `pip install playwright` + `python3 -m playwright install chromium` (~300MB download).

## GCP Firewall Notes

Both ports need to be open in GCP VPC firewall:
- Port 19999 (Netdata)
- Port 8501 (Streamlit)

Without firewall rules, pages will time out even if the services are running.

Check: `curl -s -o /dev/null -w "%{http_code}" http://localhost:8501/healthz` — if 200
locally but timeout from browser, the firewall is the issue.

## URLs

```
http://<GCP_EXTERNAL_IP>:19999  → Netdata dashboard
http://<GCP_EXTERNAL_IP>:8501   → Streamlit project dashboard
```

Get GCP external IP: `curl -s ifconfig.me`
