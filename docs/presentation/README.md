# Final presentation

```
just slides          # renders the CAD figures, builds final.pdf, reports any slide that overflows
just slides-watch    # rebuild on every save
```

28 slides, 16:9. The end effector shown throughout is the **12 V electromagnet**.
The servo gripper is in the appendix as additional work, which is where it
belongs since it is not on the robot.

## Running order

Slides 1 to 24 are the talk. Slides 25 to 28 are an appendix: the servo
gripper, and cost and reproducibility. For a five minute slot the spine is:

| Slide | |
|---|---|
| 3, 4 | the task, and why cables |
| 7 | the machine, one photo and the spec table |
| 9 | pulley head, our main fabrication contribution |
| 12 | the electromagnet |
| 18 | the six degree of freedom result that changed the design |
| 20, 21 | demo, then measured performance |
| 22 | what was not achieved, and why |

Everything else is there because the brief asks for it, and is better skimmed
than read out.

## Dropping your photos in

Three of your photos are already placed: `rig-01.jpg` on "The machine" (cropped
in LaTeX to cut out the background, see the `trim=` on that line),
`rig-03.jpg` on "The electronics", and `rig-02.jpg` on the last slide.

The remaining slots are dashed boxes reading PHOTO or VIDEO. Find the `\photo{...}` or `\vid{...}` call in `final.tex` and replace
the whole call:

```latex
\photo{5.0cm}{Full rig, front view.}
→
\includegraphics[width=\linewidth]{rig-front.jpg}
```

Put the file in `figures/photos/`, which is already on `\graphicspath`, so the
bare filename is enough.

The ones worth shooting properly, in rough order of how much they carry:

1. The full rig, front on, slide 2 and slide 7
2. The electromagnet under the platform with an object attached, slide 12
3. A pulley head on its corner with the cable in the groove, slide 9
4. The LaunchPad and the four drivers, slide 13
5. Test objects with their steel washers, slide 12

Keep `width=\linewidth` rather than setting a height. The slides were tuned to
fill exactly, and a portrait photo given a height will push one over. If that
happens, `just slides` names the slide and the line.

## Things still to fill in

- The GPIO driving the electromagnet MOSFET, on slides 12 and 14. There is no
  magnet code in `firmware/src` yet, so this was left blank rather than guessed.
- Measured holding force and release delay for the magnet, slide 12.
- The whole measured performance table, slide 21.
- The NEMA 17 model number, read off the motor label, slide 15.
- Department and instructor name are `\dept`, `\instt` and the course
  instructor line near the top of `final.tex`. Correct them if wrong.

## Where the figures come from

Nothing in `figures/` is drawn by hand and nothing is duplicated:

| On the slide | Source |
|---|---|
| CAD renders | `figures/cad/`, written by `hardware/CAD/render.py` |
| Simulation plots | `sim/results/`, read in place |
| Swivel stack section | `docs/images/` |

Re-running a notebook or editing a CAD script changes the deck on the next
build. Do not edit `figures/cad/` by hand, it is regenerated every time.
