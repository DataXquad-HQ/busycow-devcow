# Drone-Only Infrastructure Inspection — Standards Framework

Discovered during InfraInspect TWC project (May 2026). Key lesson: always validate
whether a standard actually applies to the survey method before embedding it in a PRD.

---

## The Mistake to Avoid

**CNS 12891** (混凝土結構檢測評估與補強規範) is frequently cited for concrete infrastructure
inspection in Taiwan — but it requires **physical contact methods** that drone cameras
cannot perform:

| CNS 12891 Requirement | Drone? | Why Not |
|-----------------------|--------|---------|
| Hammer sounding test (打音試驗) | ❌ | Physical contact |
| Schmidt rebound hammer | ❌ | Physical contact |
| Core sampling (鑽心取樣) | ❌ | Destructive |
| Rebar cover depth (covermeter) | ❌ | Instrument contact |
| Carbonation depth test | ❌ | Destructive/chemical |
| Visual surface inspection | ✅ | Core drone capability |
| Crack width measurement | ⚠️ | Only if GSD ≤ 1mm/px |

**CNS 12891 is the correct standard for PHYSICAL on-site inspection** triggered by drone findings — not for the drone survey itself.

---

## Correct Framework for Drone-Only Visual Survey

### Primary Standard
**ISO 13822:2010** — Bases for design of structures: Assessment of existing structures
- Level 1 (Preliminary): purely visual, non-intrusive → **drone maps perfectly here**
- Level 2 (Detailed): close-up visual + basic measurements → **drone covers ~70%**
- Level 3 (In-depth): material testing, structural analysis → requires physical

**Product positioning:** InfraInspect is an ISO 13822 Level 1-2 Visual Assessment Tool.

### Drone Survey Quality
**UK PAS 125:2021** — Specification for the Delivery of Surveys Using Unmanned Aircraft
- Defines minimum GSD for crack detection: ≤ 1mm/px for cracks ≥ 0.3mm wide
- Required image overlap, georeferencing accuracy, flight planning requirements

### Crack Width Visual Classification
Taken from PAS 125 + CIRIA guidance, usable without physical measurement:
- < 0.1mm — hairline, not measurable from drone
- 0.1–0.3mm — visible at 1mm/px GSD
- 0.3–1.0mm — clearly visible, reliably detectable by AI
- > 1.0mm — obvious crack, high confidence AI detection

### Concrete Repair Reference (for recommendations)
**EN 1504** series — Products and systems for protection and repair of concrete structures
- EN 1504-9: General principles for use of products and systems
- Useful for recommending repair methods in inspection reports

---

## Two-Tier Inspection Framework (Recommended Product Design)

```
TIER 1 — Annual Drone Visual Survey (InfraInspect)
  Standard: ISO 13822 Level 1-2
  Detects: surface cracks, spalling, corrosion staining, joint leakage
  Output: Defect map, V1-V5 severity, trend vs last year

       ↓ IF Severity V3+ detected ↓

TIER 2 — Physical On-Site Inspection (triggered, dispatched)
  Standard: CNS 12891 (Taiwan) / EN 1504 / ASTM
  Confirms: crack depth, rebar status, material strength
  Output: Structural assessment, repair specification
```

---

## Recommended 5-Level Visual-Only Severity Scale

Designed for drone imagery — criteria are visual/measurable from photos only.

| Level | 中文 | Name | Visual Criteria | Action | Re-inspect |
|-------|------|------|----------------|--------|------------|
| V1 | 輕微 | Negligible | Hairline cracks <0.1mm, surface staining | Monitor | Annual |
| V2 | 輕度 | Minor | Cracks 0.1-0.3mm, spalling <100cm² | Next inspection | Annual |
| V3 | 中度 | Moderate | Cracks 0.3-1mm, spalling >100cm², rebar staining | Physical insp. | 6 months |
| V4 | 重度 | Serious | Cracks >1mm, active spalling, rebar exposure | Physical insp. | 1 month |
| V5 | 緊急 | Critical | Structural displacement, active leakage, multiple large cracks | Immediate + shutdown | 72 hours |

**Colours:** V1=#52B788 V2=#F9C74F V3=#F8961E V4=#F3722C V5=#D62828

---

## Water Aqueduct Bridge (水管橋) Specific Defect Types

Distinct from road bridges due to: pipeline load, water pressure, constant moisture, scour risk.

| Category | 中文 | Defect Types |
|----------|------|-------------|
| STRUCTURAL | 結構 | 裂縫 Crack, 剝落 Spalling, 蜂窩 Honeycombing, 鋼筋外露 Rebar Exposure |
| COATING | 塗層 | 塗層劣化 Coating Degradation, 鏽蝕 Corrosion Staining |
| JOINT | 接縫 | 接縫滲漏 Joint Leakage, 接縫張開 Joint Opening, 白華 Efflorescence |
| FOUNDATION | 基礎 | 沖刷 Scour, 基礎裸露 Foundation Exposure, 沉陷 Settlement |
| GEOMETRIC | 幾何 | 撓曲變形 Deflection, 傾斜 Tilt |

---

## Taiwan-Specific References

- **Water Resources Agency (水利署)** — regulates inspection frequency and reporting for water infrastructure
- **CNS 3376** — 混凝土結構設計規範 (Structural Concrete Design Code) — for interpreting structural findings
- **CNS 12891** — apply ONLY after V3+ triggers physical inspection

## Drone Survey Technical Requirements (for PRD NFRs)

To reliably detect V2+ defects (cracks ≥ 0.1mm):
- Minimum GSD: ≤ 1mm/pixel
- Image overlap: ≥ 80% front, ≥ 70% side
- Flight altitude: determined by camera focal length to achieve target GSD
- Weather: wind < 8m/s, no rain, visibility > 1km
