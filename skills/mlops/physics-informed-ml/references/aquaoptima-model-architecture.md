# AquaOptima Model Architecture — Design Rationale

## Why dPHM-PINN (not generic stgPINN)

stgPINN is a research framework. AquaOptima's version plugs dPHM's
Hazen-Williams + Hardy-Cross equations into the physics residual loss slot.
This is an **integration**, not a rebuild. Two key differences:

1. **Physics loss term IS dPHM** — not a generic PDE.
   `Total Loss = MSE(prediction, sensor_data) + λ · dPHM_residual(P̂, Q̂)`

2. **Dual-role dPHM** — used both as training loss source AND as inference-time
   hard constraint validator. Most PINNs do one or the other. Doing both forces
   physical validity at virtual (unmonitored) nodes throughout training.

## Why not adopt stgPINN or dPL as-is

| Framework | Generic assumption | AquaOptima problem | Fix |
|---|---|---|---|
| stgPINN | Generic PDE physics loss | Needs pressurised-pipe-specific physics | Plug dPHM into loss slot |
| dPL | HBV hydrology as process model | WDN needs Hazen-Williams + Hardy-Cross | Swap HBV → dPHM |
| dMC | Muskingum-Cunge (open channel) | Pressurised pipes ≠ open rivers | Replace entirely with dPHM |

## Why Muskingum-Cunge was wrong

Muskingum-Cunge is designed for open river flood routing. It models:
- Gravity-driven flow with a free surface
- Wave propagation
- Mass conservation only

Pressurised water mains operate on:
- Pressure-gradient-driven flow, pipes always full
- Energy balance (head loss) not wave propagation
- Mass AND energy conservation (Hardy-Cross)

MC was acceptable for single-station v1 proof of concept.
It is **invalid** for multi-station network modelling.

## dPHM-PINN vs dPHM-PL — When to build which

| Model | Trigger | Core change |
|---|---|---|
| dPHM-PINN | Now (single site, sparse sensors) | Add physics loss term to GNN training |
| dPHM-PL | 2028 (100+ stations) | GATv2Conv+GRU encoder *predicts* C-factors from network context → feeds dPHM. Eliminates per-station manual calibration. |

**Do not build dPHM-PL at seed stage.** At 1–2 sites, manual calibration
per station is fine. dPHM-PL earns its complexity only when calibration
becomes a deployment bottleneck at fleet scale.

## λ (physics loss weight) — Known open problem

The balance between MSE and physics residual loss is critical:
- Too high λ → model ignores sensor data, overfits to physics priors
- Too low λ → physics loss is decorative, virtual nodes can be wrong

No principled method exists yet for setting λ. Current approach:
manual tuning per site during shadow mode (M6). At 100+ stations,
this becomes a scaling risk — requires curriculum learning or adaptive λ.

## Hardy-Cross known limitations

Hardy-Cross solves **steady-state** flow balance. Limitations:
- Cannot model water hammer, surge events, rapid valve closures
- Convergence can fail on large (200+ node) looped networks with unusual demand
- Not suitable for transient hydraulic certification

For AquaOptima's current use case (pump speed optimisation, 5-min cycles),
steady-state is sufficient. Document this explicitly as a scope ceiling.

## Technology uniqueness assessment (honest)

| Component | Uniqueness | Reason |
|---|---|---|
| Cold-start protocol | ✅ Genuinely unique commercially | No ML competitor operates Day 1 from topology alone |
| dPHM physics core | ✅ Correct physics for domain | HW+HC for pressurised WDN — not novel in research but rare in production |
| dPHM-PINN dual-role | ✅ Unusual pattern | Training loss + inference constraint simultaneously |
| Multi-goal PID | ✅ Commercial differentiator | Trust unlock for regulated utility procurement |
| GATv2Conv + GRU | ⚠️ Published architecture | Not proprietary — Brody et al. 2021 |
| PINNs generally | ⚠️ Established since 2019 | Academic WDN-PINN papers exist (Zanfei 2022, TU Delft, MIT) |
| dPL calibration | ⚠️ Known technique | Application is domain-specific; method is not original |

**Real moat is:** cold-start protocol + Yilan 14-month track record + deployment playbook + data flywheel. Not the model architecture itself.

## Prototype build sequence (recommended)

Use **Claude Code** for all PyTorch/physics code — not CrewAI.
CrewAI cannot verify gradient stability or physics correctness.

```
Week 1:   CrewAI research crew → dPHM-PINN spec doc (research only)
Week 2-3: Claude Code: dPHM core (HW + HC) + unit tests vs EPANET
Week 4:   Claude Code: GATv2Conv + GRU + physics loss integration
Week 5:   Claude Code: dPL calibration loop
Week 6:   gstack QA gates → shadow mode ready
```

### Model routing for prototype build

- Opus 4: dPHM core, physics loss, gradient debugging, code review
- Sonnet 4: GNN architecture, dPL loop, unit tests, CrewAI agents
- o3: one-off verification of Hardy-Cross math derivation only

Hybrid cost estimate: ~$200–350 for 6-week prototype sprint.

## Multi-Goal PID — why it's a tech differentiator

Standard pump control: single objective (maintain minimum pressure).
AquaOptima PID: 6 simultaneous constraints with real-time conflict resolution:
  1. Pressure minimum (service compliance)
  2. Pressure maximum (burst/leakage prevention)
  3. Energy efficiency (BEP operation)
  4. Pump wear protection (speed range limits)
  5. Surge prevention (rate-of-change limit)
  6. SLA compliance (99%+ uptime)

Conflict resolution is deterministic, versioned, auditable.
This is what gets AquaOptima through conservative utility procurement committees.
The neural network is not in the IEC 62443 certification scope — the PID is.

## Data barrier reduction — version progression

| Version | Data to start | Time to first savings |
|---|---|---|
| v1 | 90+ days SCADA history | 3–6 months |
| v2 cold-start | Pipe topology map only | Day 1 (~10–14%) |
| v2 full | 2 weeks live SCADA | Week 4 (~18–22%) |
| 2028 (dPHM-PL) | Near zero — fleet priors | Day 1 from priors |

The data flywheel: each station's calibration data improves future deployments.
By 100 stations, new deployments self-calibrate in <24h with no engineer on site.
