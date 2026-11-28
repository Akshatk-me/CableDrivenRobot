# Early exploration (V0/V1)

The first, self-contained scripts from before `sim/cdpr/` existed, kept for the record of how
the design got here. Frame dimensions are hard-coded (500 x 500 x 300 mm), not read from
`params.yaml`, so they do not track the current design. For current results use `sim/notebooks/`.

| Script | What it shows | Output |
|---|---|---|
| `interactive_sim.py` | Sliders for X, Y and cable length; solves the platform height and tilt that fit four equal cables | window |
| `tension_surface.py` | Peak cable tension over the workspace as a 3D surface | `tension_surface.png` (saved by hand) |
| `accel_limit_plot.py` | Max acceleration before a cable goes slack vs anchor height, per payload | `accel_limit.png` |

```
uv run python sim/early/interactive_sim.py
```
