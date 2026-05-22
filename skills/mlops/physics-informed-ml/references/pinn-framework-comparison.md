# PINN Framework Comparison: Modulus vs JAX vs PyTorch+PyG
*Context: AquaOptima ST-GPINN water network control model, May 2026*

## The question
Which framework to use as the PINN backbone for ST-GPINN: NVIDIA Modulus, JAX, or PyTorch + PyG?

## Verdict: PyTorch + PyG

ST-GPINN is fundamentally a **graph topology model**, not a mesh-based PDE solver.
PyG is the only framework with native graph convolution, temporal message passing, and Jetson Orin support.

---

## NVIDIA Modulus — Why NOT

- Built for **mesh-based PDE solvers**: CFD, heat transfer, structural FEM
- PINN abstractions assume you're sampling points in continuous 2D/3D space to satisfy a PDE residual
- No native graph convolution, temporal message passing, or virtual-node spatial propagation
- You'd fight the framework's mesh-centric assumptions to build a graph topology model
- Vendor lock-in to NVIDIA (acceptable on Jetson, but limits research portability)
- **Only revisit for v3** if you need to model 2D pressure field diffusion across a district mesh

## JAX — Why NOT (for full ST-GPINN)

Strengths:
- `jit + grad + vmap` is the cleanest autodiff API for differentiable physics
- Excellent for a standalone dMC module research prototype
- Higher-order gradients available natively

Blockers for production use:
- PyG is PyTorch-native — mixing JAX + PyG requires rewriting the entire GNN layer from scratch
- Jetson Orin ARM JIT (`jax.jit`) compilation not production-ready as of 2026
- Full rewrite cost from existing PyTorch v1 codebase
- **Valid use**: pure dMC/dPL physics engine as a standalone research prototype, no GNN

## PyTorch + PyG — Why YES

| ST-GPINN component | PyG solution | Effort |
|---|---|---|
| Graph structure (nodes=junctions, edges=pipes) | `torch_geometric.data.Data` | Low |
| Spatial message passing | `GATConv`, `GATv2Conv`, `SAGEConv` | Low |
| Temporal ST component | `torch_geometric_temporal` — `A3TGCN`, `TGCN` | Low |
| dMC differentiable physics layer | Custom `nn.Module` with `autograd` | Medium |
| dPL param calibration | PyTorch `autograd` on physics params | Medium |
| Multi-task output heads | `nn.Linear` on graph readout | Low |
| Jetson Orin NX deploy | Official JetPack PyTorch wheels | Low |
| ASUS GX10 retraining (Blackwell) | PyTorch 2.x CUDA | Low |
| Continuity with v1 codebase | Zero migration | Free |

---

## Component mapping to libraries

```
backbone:     torch_geometric (GATConv or SAGEConv)
temporal:     torch_geometric_temporal (A3TGCN)
physics:      custom nn.Module for Muskingum-Cunge (~200 LOC)
calibration:  autograd on dMC params (no extra lib)
physics loss: residual term in training loop
inference:    torch2trt or ONNX → TensorRT for Jetson
```

---

## Physical background: Muskingum-Cunge equations

The dMC layer implements flood routing (mass + momentum conservation) through pipes:

```
Q_out(t) = C0·Q_in(t) + C1·Q_in(t-1) + C2·Q_out(t-1)

where:
  C0 = (dt - 2KX) / (2K(1-X) + dt)
  C1 = (dt + 2KX) / (2K(1-X) + dt)
  C2 = (2K(1-X) - dt) / (2K(1-X) + dt)
  K  = travel time [hrs] — learnable via dPL (log-parameterised, always positive)
  X  = attenuation factor [0, 0.5] — learnable via dPL (sigmoid-bounded)
  dt = timestep [hrs]

Conservation check: C0 + C1 + C2 = 1 (mass balance)
```

dPL continuously updates K and X (and pump curve params) by backpropagating SCADA prediction errors through this layer. Parameter bounds: ±20% of baseline.

---

## Deployment path to Jetson Orin NX

1. Train on GX10 (Blackwell) or cloud GPU in PyTorch
2. Export: `torch2trt` for TensorRT optimisation, or ONNX for flexibility
3. Deploy `.engine` file to Jetson — inference via TensorRT Python API
4. dPL runs in PyTorch on-device (continuous background, lighter than inference)
5. Weight updates signed on GX10, transferred via conduit, integrity-checked before load

Inference latency (estimated):
- Yilan (10–20 nodes): 1–5 sec on Orin NX 16GB
- District (50–100 nodes): 5–15 sec on Orin NX 16GB
- Municipal (200 nodes): 10–25 sec on AGX Orin 64GB
