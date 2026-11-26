# Final presentation

```
just slides          # renders the CAD figures, then builds final.pdf
just slides-watch    # rebuild on every save
```

`final.pdf` is 22 slides, 16:9, and covers everything the brief asks for:
motivation, objectives, method, fabrication (our contribution only),
microcontroller, actuator and sensor specs with datasheet links, simulation
results, conclusions, justification for unmet objectives, take-home learnings,
and video slots.

## Dropping your photos in

Every placeholder is a dashed box reading **PHOTO** or **VIDEO**. Find the
`\photo{...}` or `\vid{...}` call in `final.tex` and replace the whole call:

```latex
\photo{2.5cm}{One head on a frame corner, cable in the groove.}
→
\includegraphics[width=\linewidth]{corner-head.jpg}
```

Put the file in `figures/photos/` — that directory is already on
`\graphicspath`, so the bare filename is enough.

There are nine of them: the frame, a pulley head on a corner, four heads from
below, a wound drum, the printed gripper, the LaunchPad and drivers, the whole
rig, and three videos (two intermediate, one final demo).

**Sizing.** Keep the `width=\linewidth` form rather than setting a height. The
boxes were tuned so each slide exactly fills; a tall portrait photo given a
height will push the slide over. If a slide overflows, `just slides` prints it.

## Where the figures come from

Nothing in `figures/` is hand-made, and nothing is duplicated:

| On the slide | Source |
|---|---|
| CAD renders | `figures/cad/`, written by `hardware/CAD/render.py` |
| Simulation plots | `sim/results/`, read in place via `\graphicspath` |
| Swivel stack section | `docs/images/` |

So re-running a notebook or editing a CAD script changes the deck on the next
build. Do not edit `figures/cad/` by hand; it is regenerated.

## Numbers that still need filling in

The "Objectives: met and not met" slide has blank rules for the measured
values. Fill them from the demo run. Everything else on the deck is computed
from the repo, not typed in by hand.
