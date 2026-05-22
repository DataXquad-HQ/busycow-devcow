# MTR-AVIS Base Provision — Field Schema Reference

Provisioned: 2026-05-16  
Base URL: https://cjpg0xp67g6h.jp.larksuite.com/base/AhBVb8Dgjags31slLvqjre5zpw7  
Base Token: `AhBVb8Dgjags31slLvqjre5zpw7`

## Active Incidents Table (`tbletwX3mWUsXfAb`)

| Field | Type | Code |
|---|---|---|
| incident_id | Text | 1 |
| station | Single Select | 3 |
| line | Single Select | 3 |
| location | Text | 1 |
| detected_at | DateTime | 5 |
| defect_type | Single Select | 3 |
| severity | Single Select | 3 |
| confidence_score | Number | 2 |
| status | Single Select | 3 |
| camera_id | Text | 1 |
| clip_url | URL | 15 |
| thumbnail_url | URL | 15 |
| vlm_description | Text | 1 |
| vlm_model | Text | 1 |
| assigned_to | Text | 1 |
| resolved_at | DateTime | 5 |
| resolution_notes | Text | 1 |
| false_positive | Checkbox | 7 |
| notify_sent | Checkbox | 7 |
| raw_payload | Text | 1 |

## Review Queue Table (`tblia1ohADzZYSEu`)

| Field | Type | Code |
|---|---|---|
| incident_id | Text | 1 |
| station | Single Select | 3 |
| line | Single Select | 3 |
| location | Text | 1 |
| detected_at | DateTime | 5 |
| defect_type | Single Select | 3 |
| severity | Single Select | 3 |
| confidence_score | Number | 2 |
| review_status | Single Select | 3 |
| reviewer | Text | 1 |
| reviewed_at | DateTime | 5 |
| clip_url | URL | 15 |
| thumbnail_url | URL | 15 |
| vlm_description | Text | 1 |
| review_notes | Text | 1 |
| escalated | Checkbox | 7 |
| escalation_reason | Text | 1 |
| active_incident_id | Text | 1 |

## Notes
- DateTime fields created WITHOUT `property` to avoid `DateFieldPropertyError (1254084)`
- App: Hermes (`cli_aa8c6865f439de15`) — app owns the Base, so write access is automatic
- `FEISHU_DOMAIN=lark` → use `open.larksuite.com` endpoint
- Both `open.larksuite.com` and `open.feishu.cn` return the same token for this app
