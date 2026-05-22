---
name: physics-informed-ml
description: "Physics-Informed Neural Networks (PINNs) and hybrid physics-ML architectures: framework selection, graph neural networks for physical systems, differentiable physics layers, and deployment on edge hardware."
version: 2.0.0
author: Hermes Agent
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [pinn, gnn, physics, pytorch, pyg, modulus, jax, water-network, dPHM-PINN, dPHM, dPL, aquaoptima, iot]
    related_skills: [serving-llms-vllm, ai-native-dev-workflow]
---

# Physics-Informed ML

Design and implement hybrid neural-physics architectures — PINNs, graph PINNs, differentiable physics layers. Covers framework selection, dPHM-PINN for physical network modelling, and deployment to constrained edge hardware (Jetson).

Load this skill when: designing a PINN backbone, choosing between NVIDIA Modulus / JAX / PyTorch+PyG, building differentiable physics constraints, or modelling physical networks (water, gas, power) as graphs.

## AquaOptima Model Naming Convention (settled May 2026)

All three models are AquaOptima-proprietary adaptations of published research frameworks:

| AquaOptima name | Research origin | What changed |
|---|---|---|
| **dPHM-PINN** | stgPINN framework | Physics loss term = dPHM (Hazen-Williams + Hardy-Cross), not generic PDE. GATv2Conv + GRU backbone. |
| **dPHM** | dMC concept | Replaced Muskingum-Cunge (open-channel) with Hazen-Williams + Hardy-Cross (pressurised pipe). |
| **dPL** | dPL framework | Single-site: calibrates C-factors + pump curves from live SCADA. Evolves to dPHM-PL at Series A. |
| **dPHM-PL** | dPL framework | Series A extension: GATv2Conv+GRU encoder predicts calibration params from network context → feeds dPHM. Eliminates per-site manual calibration at 100+ stations. |

**Do NOT use ST-GPINN** — that was the generic research framework name. The AquaOptima model is dPHM-PINN.
**Do NOT use dMC** — Muskingum-Cunge is wrong physics for pressurised pipes. The correct model is dPHM.

### When to customise a research framework vs adopt as-is

- **stgPINN → dPHM-PINN**: Light integration. Plug dPHM into the physics residual loss slot. Not a rebuild. Do now (seed stage).
- **dPL → dPHM-PL**: Swap HBV hydrology with dPHM as the process model. Medium effort. Defer to Series A (100+ stations) when per-site manual calibration becomes a bottleneck.
- **Decision rule**: customise when the generic framework's physics assumptions are wrong for your domain. Adopt as-is when only the loss term needs domain-specific data.

---

## Framework Selection: NVIDIA Modulus vs JAX vs PyTorch + PyG

### Decision table

| Criterion | NVIDIA Modulus | JAX | PyTorch + PyG |
|---|---|---|---|
| **Best for** | Mesh-based PDE (CFD, FEM, heat) | Pure autodiff research, dMC-style physics | **Graph topology models (ST-GPINN)** |
| Graph convolution (GNN) | ❌ Not native — mesh-centric | Via `Jraph` (thin, manual) | ✅ Native (`GCNConv`, `GATConv`, `SAGEConv`) |
| Temporal graphs | ❌ | Build yourself | ✅ `torch_geometric_temporal` |
| Differentiable physics layers | ✅ Good | ✅ Best (`jit + vmap + grad`) | ✅ Sufficient (`autograd`) |
| Jetson Orin NX deployment | ✅ (NVIDIA HW) | ⚠️ ARM JIT immature | ✅ Official JetPack PyTorch wheels |
| Existing PyTorch v1 codebase | N/A | Full rewrite | ✅ Zero migration cost |
| Vendor lock-in | 🔒 NVIDIA only | None | None |
| Community / ecosystem | Medium | Large (research) | **Largest GNN ecosystem** |

### When to use each

**Use NVIDIA Modulus** only if you're solving a continuous-space PDE over a 2D/3D mesh (CFD, structural analysis, temperature field). For network topology models it fights you — its PINN abstractions assume point-sampling in continuous space, not graph message passing.

**Use JAX** only if you need higher-order autodiff, exotic vmapped physics sweeps, or are building a standalone differentiable physics module without a GNN. JAX's `jit + grad + vmap` is elegant for pure dMC. But: mixing JAX with PyG requires a full GNN rewrite, and Jetson ARM JIT support is not production-ready (2026).

**Use PyTorch + PyG** for any graph-topology physical system model. No contest for water/gas/power network architectures.

---

## dPHM-PINN: AquaOptima's Physics-Informed GNN for Water Networks

### Architecture

```
Input: Graph G = (nodes, edges)
  nodes = junctions, pump stations, tanks, pressure zones
  edges = pipe segments (diameter, length, roughness C, length L)
  features = sensor observations at nodes (pressure, flow)
  virtual nodes = no sensor; state inferred by dPHM-PINN from neighbours

dPHM-PINN layers:
  1. GATv2Conv spatial encoder (3 layers) — attention on both node state AND edge attrs
  2. GRU temporal encoder (2 layers, 32-step window = 2.7h at 5-min SCADA)
  3. dPHM physics residual loss during training (not just inference validation)
  4. Multi-task output heads:
       → Pump speed setpoints — 24h optimised schedule per VFD
       → Demand forecast — 24h per-node demand prediction

Training loss:
  Total Loss = MSE(prediction, sensor_data) + λ · dPHM_residual(P̂, Q̂)

dPL (Differentiable Parameter Learning — single site):
  Backprop SCADA errors through dPHM to update:
    pipe roughness C-factors (initial: PVC=150, cast iron=100)
    pump head-flow curve coefficients (tracks pump aging)
  15-min update cycle. EMA α=0.95, ±20% bounds, drift alert >15% shift in 72h.
```

### Recommended stack (PyTorch + PyG)

```
dPHM-PINN backbone:        torch_geometric — GATv2Conv
Temporal layers:           GRU (torch.nn) over 32-step sliding window
dPHM physics layer:        Custom PyTorch autograd module — Hazen-Williams + Hardy-Cross
dPL calibration:           PyTorch autograd on dPHM params — no extra tooling
Physics loss:              dPHM residual as extra loss term during training
Jetson deploy:             ONNX → TensorRT (INT8) — <35ms inference
Retraining (IT server):    Standard PyTorch training loop on GX10
```

### dPHM as a differentiable PyTorch module (skeleton)

```python
import torch
import torch.nn as nn

class dPHM(nn.Module):
    """
    Differentiable Pressurised Hydraulic Model.
    Hazen-Williams head loss + Hardy-Cross network balance.
    Physical parameters (C, pump curves) are learnable via dPL.
    """
    def __init__(self, n_pipes: int):
        super().__init__()
        # Learnable pipe roughness C-factors (Hazen-Williams)
        # Initial values: PVC=150, cast iron=100, ductile iron=130
        self.log_C = nn.Parameter(torch.log(torch.full((n_pipes,), 130.0)))

    def hazen_williams_headloss(self, Q, L, D):
        """
        Head loss: h = 10.67 * L * Q^1.852 / (C^1.852 * D^4.87)
        Q: flow [m³/s], L: length [m], D: diameter [m]
        """
        C = torch.exp(self.log_C).clamp(50, 200)  # physical bounds
        return 10.67 * L * torch.abs(Q).pow(1.852) * torch.sign(Q) / (C.pow(1.852) * D.pow(4.87))

    def forward(self, Q, L, D, demands):
        """
        Returns head loss residuals for physics loss computation.
        Hardy-Cross convergence handled outside for gradient stability.
        """
        h_loss = self.hazen_williams_headloss(Q, L, D)
        # Flow continuity residual at each node
        continuity_residual = ...  # sum of flows at each junction minus demand
        return h_loss, continuity_residual

def dphm_physics_loss(h_residuals, continuity_residuals, lambda_weight=0.1):
    """Physics residual loss term added to MSE during training."""
    return lambda_weight * (
        torch.mean(h_residuals ** 2) + torch.mean(continuity_residuals ** 2)
    )
```

### Why GATv2Conv over GATConv or SAGEConv for WDNs

GATv2Conv computes attention as `a(Wh_i || Wh_j)` — both source and target node states influence each edge weight. For WDNs, a 500mm trunk main and a 100mm residential stub behave completely differently hydraulically depending on which direction flow is going. GATv2Conv learns this asymmetry. GATConv and SAGEConv do not.

### Node count guide (affects compute sizing)

| Scale | Node count | Edge device | Inference cycle |
|---|---|---|---|
| Single station (e.g. Yilan) | 10–20 | Jetson Orin NX 16GB | 1–5 sec |
| District network | 30–80 | Jetson Orin NX 16GB | 5–15 sec |
| Municipal zone | 80–200 | Jetson AGX Orin 64GB | 10–25 sec |
| City-wide utility | 200–500 | AGX Orin ×2 or server | 25–60 sec |

**Node = network junction point, NOT a device or sensor.** One pump station = typically 1 node (station-level granularity) unless per-pump instrumentation exists.

---

## AquaOptima Hardware Reference (v2 Architecture)

### Edge OT IPC (Control Room)
- **Single station:** NVIDIA Jetson Orin NX 16GB — ~USD 1,200–1,800 (module + carrier + enclosure)
- **District/municipal:** NVIDIA Jetson AGX Orin 64GB — ~USD 2,500–3,500
- OS: Ubuntu 22.04 LTS (JetPack SDK) + PREEMPT_RT kernel
- Deploy: `torch2trt` or ONNX → TensorRT for optimised inference

### Management Server (IT / Retraining)
- **Device:** ASUS Ascent GX10 (NVIDIA Blackwell GB10, 128GB LPDDR5x, ~1 PFLOPS INT8)
- **Local SLM:** Gemma 4 27B-A4B MoE via Ollama (~24GB INT4, leaves 104GB for retraining)
- **Retraining:** Single station 3–6h; district 8–18h; city-wide 36–60h
- **Two GX10 + ConnectX-7 RDMA** = 256GB unified memory for city-wide without cloud
- Cost: ~USD 3,000–4,000

---

## Training Effort Estimate

| Phase | What | Effort |
|---|---|------|
| Data prep | SCADA → graph topology mapping, node/edge features | 1–2 weeks |
| dPHM module | Differentiable Hazen-Williams + Hardy-Cross in PyTorch | 1 week |
| dPHM-PINN prototype | GATv2Conv + GRU + dPHM physics loss on historical data | 2–3 weeks |
| dPL calibration | Wire dPHM params as learnable, add continuous update loop | 1 week |
| Multi-task heads | Setpoint + demand forecast output heads | 1 week |
| Validation (shadow) | Parallel dPHM-PINN vs MPC, ≥4 weeks shadow mode | 4 weeks |
| **Total prototype → validated** | | **~10–12 weeks** |

## MLOps at Seed Stage: Skip MLflow

At seed stage (1–2 sites, 1 model), MLflow is over-engineering. Replace with:

```
Model registry: MinIO (S3) + signed manifest JSON
  manifest fields: {model_version, sha256, ed25519_sig, site_id, trained_at, rmse}
  retain last 3 versions per site
  deployed version tracked in fleet database (FastAPI/PostgreSQL)
```

Add MLflow at Series A when: 5+ sites with different model versions, A/B testing between versions, or 2+ engineers training concurrently.

## References

- `references/pinn-framework-comparison.md` — detailed Modulus vs JAX vs PyG analysis (AquaOptima context)
- `references/aquaoptima-model-architecture.md` — dPHM-PINN / dPHM / dPL / dPHM-PL design rationale and stgPINN/dPL customisation decisions
