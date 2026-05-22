# GCP Firewall Patterns for AI Dev VMs

## The Two Systems — Know Which One You're In

| System | URL fragment | Behaviour | When to use |
|---|---|---|---|
| **VPC Firewall Rules** | `networking/firewalls` | Takes effect immediately on save | ✅ Always use this for demo/dev VMs |
| **Cloud NGFW** | `net-security/firewall-manager/firewall-policies/...` | Rules are **floating** — must be attached to VPC network before they do anything | Enterprise / org-wide policy only |

**Symptom of wrong system:** Rule shows in console, `ss -tlnp` confirms service is listening on `0.0.0.0`, external access times out. Check the browser URL.

## Quick Fix — Create VPC Firewall Rule

Direct URL:
```
https://console.cloud.google.com/networking/firewalls?project=YOUR_PROJECT_ID
```

### For Demo (open to all):
| Field | Value |
|---|---|
| Name | `allow-netdata` / `allow-streamlit` |
| Direction | Ingress |
| Action | Allow |
| **Targets** | **All instances in the network** (avoids tag mismatch) |
| Source IPv4 ranges | `0.0.0.0/0` (demo) or `YOUR_IP/32` (production) |
| TCP port | `19999` / `8501` / `8080` |

### Via gcloud (fastest):
```bash
# Open port for all instances (demo)
gcloud compute firewall-rules create allow-netdata \
  --project=PROJECT_ID \
  --direction=INGRESS --action=ALLOW \
  --rules=tcp:19999 \
  --source-ranges=0.0.0.0/0 \
  --description="Netdata monitoring"

gcloud compute firewall-rules create allow-streamlit \
  --project=PROJECT_ID \
  --direction=INGRESS --action=ALLOW \
  --rules=tcp:8501 \
  --source-ranges=0.0.0.0/0 \
  --description="Streamlit dashboard"

gcloud compute firewall-rules create allow-avis-web \
  --project=PROJECT_ID \
  --direction=INGRESS --action=ALLOW \
  --rules=tcp:8080 \
  --source-ranges=0.0.0.0/0 \
  --description="AVIS web control panel"
```

## Tag Mismatch Trap

If you created rules targeting tag `dataxquad-dev` but the VM only has tags `http-server, https-server`, the rules will never fire.

**Check VM tags:**
```bash
curl -s -H 'Metadata-Flavor: Google' \
  http://metadata.google.internal/computeMetadata/v1/instance/tags
```

**Fix options (pick one):**
1. Add the tag to the VM: `gcloud compute instances add-tags INSTANCE --tags=dataxquad-dev --zone=ZONE`
2. Update the rule to use an existing tag: `gcloud compute firewall-rules update allow-netdata --target-tags=http-server`
3. Remove tag targeting — use "All instances" for simplicity

## Diagnosis Checklist

When external access times out:
```bash
# 1. Confirm service is running and listening on 0.0.0.0
ss -tlnp | grep PORT

# 2. Confirm it's accessible locally
curl -s --max-time 3 http://localhost:PORT | head -3

# 3. Confirm external IP
curl -s -H 'Metadata-Flavor: Google' \
  http://metadata.google.internal/computeMetadata/v1/instance/network-interfaces/0/access-configs/0/external-ip

# 4. Check VM network tags
curl -s -H 'Metadata-Flavor: Google' \
  http://metadata.google.internal/computeMetadata/v1/instance/tags

# 5. Check GCP console URL — are you in VPC Firewall Rules or Cloud NGFW?
```

If 1–3 pass and 4–5 show tag/system mismatch → firewall is the problem, not the service.

## MTR-AVIS VM Reference (Kevin's setup)

| Port | Service | Status |
|---|---|---|
| 8766 | avis-writer (Flask API) | Internal only — no GCP rule needed |
| 8080 | avis-web (control panel) | Open for demo |
| 19999 | Netdata monitoring | Open for demo |
| 8501 | Streamlit dashboard | Open for demo |

VM external IP: `YOUR_VM_IP`
VM network tags (actual): `http-server`, `https-server`
