# CDPR Pick-and-Place

A low-cost **cable-driven parallel robot (CDPR)** for automated pick-and-place, built as a course project.
Four NEMA 17 steppers at the bottom corners of a 2020 aluminium cube reel cables up over pulleys at the
top corners and down to the corners of a platform, which carries a gripper.

> This repo is also a deliberate exercise in **designing a complete system well**: requirements first,
> questions written down before answers, decisions recorded with their reasoning, and every claim backed
> by a simulation or an experiment.

<p align="center">
  <img src="docs/images/readme/demo.gif" height="380" alt="The robot moving its platform">
  &nbsp;
  <img src="docs/images/readme/rig-front.jpg" height="380" alt="The built rig: 2020 frame, top plate with swivel pulleys, four NEMA 17 winches on the base">
</p>

## The machine

| As built | As designed |
|:---:|:---:|
| <img src="docs/images/readme/rig-top.jpg" width="380"> | <img src="docs/images/readme/cad-frame.png" width="440"> |
| Four NEMA 17 winches on the base, cables up to swivel pulleys under the top plate | Full assembly: 2020 aluminium legs, 3D-printed corner blocks, winch mounts and pulley heads |

### Parts, straight from the CAD scripts

All parts are parametric [CadQuery](https://cadquery.readthedocs.io/) in [`hardware/CAD/`](hardware/CAD/);
the renders below come from `uv run python hardware/CAD/render.py`, which tessellates the same solids that get exported to STL.

| Swivel pulley head | Winch drum and motor mount |
|:---:|:---:|
| <img src="docs/images/readme/cad-pulley-head-assembly.png" width="360"> | <img src="docs/images/readme/cad-drum-and-mount.png" width="440"> |
| The pulley swivels about the vertical axis so the cable always leaves in-plane ([ADR-0009](docs/adr/0009-swivel-pulleys.md)) | Helical groove keeps each wrap at a known radius, so cable length stays linear in motor angle |

| Pulley head, exploded | Grippers |
|:---:|:---:|
| <img src="docs/images/readme/cad-pulley-head-parts.png" width="400"> | <img src="docs/images/readme/cad-gripper-assemblies.png" width="400"> |
| Housing, 608 bearings, yoke and cable keepers | Two-finger SG90 gripper, and a hook with a powered gate |

## Status

| Item | State |
|---|---|
| Requirements | v2, see [docs/requirements.md](docs/requirements.md); design choices in [docs/design-parameters.md](docs/design-parameters.md) |
| Mechanical | Built: 2020 frame, swivel pulley heads, four winches ([assembly guide](docs/assembly-pulley-head.md), [BOM](hardware/bom.md)) |
| Simulation | Kinematics, statics, inverse dynamics and 6-DOF rigid-body statics ([sim/](sim/README.md), plots in `sim/results/`) |
| Firmware | Bare-metal TM4C123: on-board inverse kinematics, trajectory planning, four-axis step generation ([firmware/](firmware/README.md)) |
| Host | Control panel over serial: `just ui` ([host/](host/)) |
| Presentation | Final demo given 26 Nov 2026, slides in [docs/presentation/final.pdf](docs/presentation/final.pdf) |

## Quick start

```
direnv allow          # or: nix develop -- one shell with uv, python, arm-none-eabi-gcc, lm4flash, just
just                  # list everything
just control          # flash the controller firmware, then open the control panel
just ui               # control panel only, board already flashed
uv run pytest sim     # simulation sanity tests
just slides           # re-render CAD + diagrams and rebuild the slides
```

## Key dates

| Date | Milestone |
|---|---|
| Thu 8 Oct 2026 | Presentation 2: mechanical build mostly done, first simulations |
| Thu 29 Oct 2026 | Presentation 3 |
| Thu 26 Nov 2026 | Final demo and presentation |

Details in [docs/roadmap.md](docs/roadmap.md).

## How this repo is organised

```
README.md                 You are here
docs/
  requirements.md         What the robot must do, and how each requirement is tested
  design-parameters.md    Choices derived from the requirements, each traced to the question that decides it
  questions.md            Open engineering questions — the things we need to find out
  roadmap.md              Milestones, what is due when, and what is deliberately deferred
  architecture.md         The system broken into subsystems, and the interfaces between them
  simulation-plan.md      Model layers, assumptions, and how each model is validated
  adr/                    Architecture Decision Records: one file per design decision
  experiments/            One file per physical test: hypothesis, method, result, conclusion
hardware/
  bom.md                  Bill of materials: part, spec, source, status, cost, bill
  CAD/                    Parametric CadQuery parts, STEP/DXF exports, render.py for the images above
firmware/                 Bare-metal C for the TM4C123 LaunchPad (no TivaWare)
host/                     Python control panel and serial link
sim/
  params.yaml             Single source of truth for every physical parameter used in simulation
  README.md               How to run the simulations
  cdpr/                   Model code: kinematics, statics, dynamics, rigid-body, trajectory
  notebooks/              One script per question; plots go to sim/results/
  early/                  The first V0/V1 exploration scripts, kept for the record
```

## Working rules

These are the habits this project is practising:

1. **Requirements are testable.** Every requirement has a number and a way to verify it.
2. **Questions before answers.** Anything we don't know goes into `questions.md` with an ID (e.g. `Q-B2`).
   When it's answered, the answer links to the simulation or experiment that settled it.
3. **Decisions are recorded.** Any choice that would be expensive to reverse gets an ADR in `docs/adr/`,
   including the options we rejected and why. ADRs are never edited after acceptance; a changed decision
   gets a new ADR that supersedes the old one.
4. **One source of truth for numbers.** Physical parameters live in `sim/params.yaml`, each with its
   source (datasheet, measured, or assumed). Assumed values are flagged until measured.
5. **Simulations answer questions.** Each simulation states which question it answers. A plot that
   answers nothing doesn't go in the presentation.
6. **Simulations are checked against reality.** Each model layer has a validation experiment.
