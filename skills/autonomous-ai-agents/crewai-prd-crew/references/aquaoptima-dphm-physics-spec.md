# AquaOptima — dPHM Physics Specification

## What is dPHM
dPHM (Differentiable Pressurised Hydraulic Model) is AquaOptima's proprietary physics layer
that replaced the incorrect Muskingum-Cunge open-channel module. Defined in May 2026.

## Why Muskingum-Cunge is Wrong for Pressurised Pipes
- Muskingum-Cunge models gravity-driven, free-surface, open-channel flow
- Pressurised pipes have no free surface; flow driven by pressure gradient ∇P
- Correct physics: Darcy-Weisbach head loss, Hazen-Williams approximation, Hardy-Cross node balance
- Water hammer exists but irrelevant at 5-minute SCADA control intervals

## Governing Equations

### Darcy-Weisbach Head Loss (pipe segments)
```
h_f = f · (L/D) · (v²/2g)
f  = Darcy friction factor (Colebrook-White or Swamee-Jain explicit approx)
```
Problem for autograd: log() in Swamee-Jain can explode when flow Q → 0. Use Hazen-Williams instead.

### Hazen-Williams (practical PyTorch implementation)
```
h_f = 10.67 · L · Q^1.852 / (C^1.852 · D^4.87)
C   = roughness coefficient (learnable parameter in dPL)
     New PVC=150, Cast Iron=100, Asbestos Cement=120, Old CI=80
```
Valid for turbulent flow 10⁴ < Re < 10⁷ (municipal water mains). Use `torch.abs(Q)**1.852 * torch.sign(Q)` for autograd stability.

### Node Continuity (Hardy-Cross)
```
Σ Q_in - Σ Q_out = demand_node   (for all junction nodes)
```

### Energy Loop Closure
```
Σ h_f (around any loop) = 0    (Kirchhoff's voltage law for hydraulics)
```

### Pump Head-Flow Curve (quadratic affinity law)
```
H_pump = a₀·ω² + a₁·ω·Q + a₂·Q²
ω      = pump speed ratio (0-1), learnable coefficients a₀, a₁, a₂ via dPL
```

## PyTorch Implementation Skeleton
```python
class dPHM(torch.nn.Module):
    def __init__(self, pipe_lengths, pipe_diameters, n_pumps):
        super().__init__()
        # Learnable physical parameters (dPL updates these)
        self.C_factors = nn.Parameter(torch.ones(len(pipe_lengths)) * 120.0)  # roughness
        self.pump_curves = nn.Parameter(torch.randn(n_pumps, 3))  # [a0, a1, a2] per pump
        self.pipe_lengths = pipe_lengths    # fixed structural
        self.pipe_diameters = pipe_diameters  # fixed structural

    def hazen_williams_loss(self, Q):
        eps = 1e-6  # prevent zero-flow gradient explosion
        k = 10.67 * self.pipe_lengths / (self.C_factors**1.852 * self.pipe_diameters**4.87)
        return k * torch.sign(Q) * (torch.abs(Q) + eps)**1.852

    def forward(self, demands, pump_speeds, edge_index, max_iter=20, tol=1e-4):
        # Newton-Raphson solve for flows Q and heads H
        Q = torch.zeros(n_pipes); H = torch.zeros(n_nodes)
        for _ in range(max_iter):
            h_f = self.hazen_williams_loss(Q)
            h_pump = self._pump_heads(Q, pump_speeds)
            F_cont = self._continuity_residual(Q, demands)
            F_energy = self._energy_residual(Q, H, h_f, h_pump)
            F = torch.cat([F_cont, F_energy])
            if torch.norm(F) < tol: break
            J = torch.autograd.functional.jacobian(lambda x: ..., torch.cat([Q, H]))
            delta = torch.linalg.solve(J, -F)
            Q += delta[:n_pipes]; H += delta[n_pipes:]
        return Q, H
```

## dPL Bounds (critical for stability)
| Parameter | Physical Meaning | Allowed Range | Update Rule |
|-----------|-----------------|---------------|-------------|
| C-factor | Pipe roughness | [80, 150] | EMA α=0.95 per 15-min cycle |
| Pump a₀ | Shutoff head coefficient | [0.8×init, 1.2×init] | EMA α=0.95 |
| Pump a₁ | Linear head-flow coeff | [0.8×init, 1.2×init] | EMA α=0.95 |
| Pump efficiency | Derived from curve | [0.60, 0.95] | Clamped post-update |

Drift alert: if any parameter changes >15% in 72 hours → raise flag to IT server.

## Integration with ST-GPINN Training Loss
```
L_total = L_data + λ · L_physics

L_data    = MSE(predicted_pressure, actual_pressure) + MSE(predicted_flow, actual_flow)
L_physics = ||F_continuity||² + ||F_energy_loops||²  (dPHM residuals on ST-GPINN outputs)
λ         = 0.1 initially, tune upward if model violates physics frequently
```

## Cold-Start Protocol (key product differentiator)
| Week | Mode | Physics Used | ST-GPINN Running? | Expected Energy Savings |
|------|------|--------------|------------------|------------------------|
| 0 (Day 1) | Physics Prior | Standard C-factor tables + manufacturer pump curves | No | ~10-14% |
| 1-2 | Rapid Calibration | dPL calibrating C from live SCADA residuals | No | 15-18% |
| 3 | ST-GPINN Training | Pre-calibrated dPHM as physics constraint | Training (shadow) | — |
| 4 | Full Autonomous | dPHM + ST-GPINN + dPL | Yes (primary) | 18-22% |

**Key advantage**: Standard hydraulic C-factor tables (published by AWWA) are sufficient as Day-1 priors.
No historical data needed. Faster than EPANET (weeks of engineer time) and pure ML (3-6 months data).

## Minimum Viable Sensor Configuration
| Site Class | Minimum Sensors | Virtual Nodes | Pressure RMSE |
|------------|-----------------|---------------|---------------|
| Single pump station (~15 nodes) | 1P + 1F | 7-12 inferred | ±0.12 bar |
| District network (30-80 nodes) | 1P + 1F per pump station | 60-70% inferred | ±0.18 bar |
| Municipal zone (80-200 nodes) | 1P + 1F per pressure zone | 40-50% inferred | ±0.22 bar |

P = pressure transducer, F = flow meter

## Validation Target
dPHM must be validated against EPANET 2.2 on Yilan topology before Phase 2 starts.
Pass criteria: pressure RMSE < 0.05 bar across all nodes, gradient flow confirmed (no NaN/inf).
