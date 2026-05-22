# Twinspect by Twinsity — Competitive Analysis
_Scraped from twinsity.com, May 2025. Use as context when building drone inspection products._

## Company
- **Twinsity Technologies GmbH** — Munich, Germany
- **Founded 2020** — ex-founders of Aibotix (drone co acquired by Hexagon/Leica Geosystems)
- **Co-CEOs:** Fabien Chalas (Technical, ex-Fraunhofer + Aibotix) + Brock Ryder (Commercial, 30yr geospatial, ex-senseFly + Quantum Systems)
- **Funding:** €2.5M EU EIC Accelerator grant (July 2023)
- **Partnerships:** SPRINT Robotics Collaborative; Japan strategic partner (July 2024) — actively expanding Asia
- **Hosting:** AWS (isolated environments), GDPR compliant — European cloud
- **Pricing:** Not public — "Book a demo" model + free trial available
- **Languages:** EN, DE, NL, FR, ES, PT — NO Traditional Chinese yet

## Core Product: TWINSPECT
**Positioning:** "Digital twin 3D inspection platform for faster & streamlined inspections"
**Primary interface:** 3D photorealistic mesh viewer (engineering-grade, web-based, no install)
**Target:** Complex massive assets — bridges, facades, industrial structures

## Feature Inventory (from website + release notes 2024.6.0 + 2024.7.0)

| Feature | Detail | Quality |
|---------|--------|---------|
| 3D viewer | Photorealistic mesh, web browser, orbit/pan/zoom | ★★★★★ |
| Direct 3D annotation | Click mesh surface → place defect marker at exact 3D location | ★★★★★ |
| Image ↔ 3D sync | Click annotation → highlights on 3D model AND source images | ★★★★★ |
| Annotation tree | Hierarchical: element → defect type → individual, collapse/expand | ★★★★ |
| AI defect detection | Cracks + spalling auto-detection, shown as separate layer | ★★★★ |
| 6-level severity | Colour-coded (red=highest, blue=lowest); used in reports | ★★★★ |
| Image review checkmark | ✓ per image to track which photos reviewed | ★★★★ |
| Flexible polygon | Add/remove vertices freely on polygon annotations | ★★★★ |
| Project map view | Georeferenced model on map + annotation/AI overlay | ★★★★ |
| PDF report | Statistics page auto-generated (severity + type breakdown) | ★★★★ |
| CSV + JSON export | With GPS coordinates for geolocated projects | ★★★★ |
| Report annotation hide/show | Per-annotation or per-subset visibility for reports | ★★★ |
| Photogrammetry import | Pix4D, DJI Terra, Agisoft Metashape, RealityCapture, Bentley iTwin | ★★★★ |
| Multi-language | UI + report language independently selectable | ★★★ |
| Free trial | No demo-gate; lower adoption barrier | ★★★ |
| Collaboration | Real-time, any device, internal + external stakeholders | ★★★★ |

## What Twinspect Does NOT Have (InfraInspect advantages)
| Gap | Impact |
|-----|--------|
| ❌ No bridge/asset registry | No persistent infrastructure identity — project-based only |
| ❌ No inspection scheduling | No lifecycle (Planned→InProgress→Review→Approved) |
| ❌ No health score | No portfolio-level risk quantification |
| ❌ No portfolio dashboard | Cannot monitor 140 assets at once |
| ❌ No historical year-over-year comparison | Cannot track defect evolution across inspections |
| ❌ No standardised orthographic views | No top/bottom/left/right system |
| ❌ No Traditional Chinese | Not usable by Taiwan/China government clients |
| ❌ No water utility workflow | Generic platform — no pipeline-specific fields |
| ❌ European cloud only | No on-prem or Taiwan-local option |
| ❌ No inspection due alerts | No proactive maintenance scheduling |

## What Twinspect Does Better (gaps to close in InfraInspect)
| Feature | What to Adopt | Sprint |
|---------|--------------|--------|
| Direct 3D annotation | Add "Annotate" mode to CesiumJS tab — click mesh → DefectMarker with 3D coords | S5, M |
| Per-image review checkmark | `reviewed` bool + filter "All/Unreviewed/Reviewed" in Photos tab | S4, S |
| Annotation tree/hierarchy | Replace flat defect list with element→type→defect tree with eye-toggle | S5, M |
| Flexible polygon annotation | Add/remove vertices in orthographic canvas annotation tool | S5, M |
| JSON export (GeoJSON) | Add alongside CSV in Export System | S7, S |
| DJI Terra import support | Most common in Taiwan (DJI drone dominance) — add to upload validator | S3, S |
| Per-defect report visibility | `include_in_report` bool on Defect model; toggle in report wizard | S7, S |
| Stats page auto-generated in PDF | Render survey dashboard charts into PDF via headless renderer | S7, M |

## Strategic Positioning vs Twinspect
**InfraInspect is a vertical asset lifecycle platform; Twinspect is a horizontal inspection tool.**
- Twinspect wins on: 3D mesh quality, direct 3D annotation, image↔3D sync, annotation flexibility
- InfraInspect wins on: bridge registry, inspection lifecycle, health scoring, portfolio analytics, historical comparison, orthographic views, zh-TW bilingual, water utility specificity, on-prem/Taiwan cloud

**Positioning statement:** "InfraInspect is purpose-built for Taiwan Water Corporation's water aqueduct bridge inspection programme — combining drone data management, AI-assisted defect review, and multi-year health tracking in one platform optimised for the unique demands of pressurised water pipeline infrastructure."

## Source URLs
- https://www.twinsity.com (homepage)
- https://twinsity.com/twinspect-2024-6-0-release-notes/
- https://twinsity.com/twinspect-2024-7-0-release-notes/
- https://twinsity.com/about-us/
- https://twinsity.com/digital-bridge-inspection/
