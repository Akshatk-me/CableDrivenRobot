# Assembling the SG90 gripper

One servo, one base, and a front end you choose. Source: [`hardware/CAD/gripper.py`](../../hardware/CAD/gripper.py).

```
uv run python hardware/CAD/gripper.py      # writes hardware/CAD/gripper_stl/
```

direnv loads the dev shell on `cd`, so there is nothing to activate. The script prints the
opening range, the grip force and every part's mass; those numbers are computed from the same
parameters the geometry is built from, so they cannot drift from the STLs.

**Status: not yet an accepted design.** [ADR-0007](adr/0007-electromagnet-gripper.md) proposes the
electromagnet for D-12 and explicitly rejects "B. Small servo claw" as *heavier; sensitive to
orientation and position error*. That objection is still right, and it is the reason the hook
variant exists — see "Which front end" below. Nothing here supersedes ADR-0007; it gives D-12 a
second option with real numbers attached.

## Which front end

| | `jaw` — two fingers | `hook` — crook + powered gate |
|---|---|---|
| printed parts | 3 | 2 |
| grips | anything 5–51 mm across | only targets carrying a wire loop |
| holds | 265 g on bare PLA, 423 g with a rubber strip | the beak's shear strength; far more than R-03 |
| platform twist (ADR-0001, uncontrolled) | the object must be roughly square to the jaws | the loop has to face the mouth within ~±25° |
| if the servo browns out mid-move | drops the object | **holds** — the gate is unloaded, the beak carries the load |
| PLA | 21 g of filament | 15 g |

The jaw variant is the gripper. The hook is the fallback: it cannot drop a load on power loss, it
has no grip force to get wrong, and it does not care how wide the object is — but every test
object has to carry a loop, which is the same bargain ADR-0007 already accepts for the
electromagnet (option A needs a steel washer glued on).

Both bolt to the same 57 × 18 mm flange, so you can swap them on the platform without redrilling.

## What goes into one gripper

| | Part | Qty | Note |
|---|---|---|---|
| printed | `base_jaw` **or** `base_hook` | 1 | pick one; they share the servo pocket and the mount flange |
| printed | `jaw_drive` + `jaw_idler` | 1 each | jaw variant only |
| printed | `gate` | 1 | hook variant only |
| printed | `fit_gauge` | 1 | print this first, see Step 0 |
| bought | SG90 micro servo, or MG90S | 1 | **with its horn and its bag of 3 screws** — that is every fastener the gripper needs |
| bought | M3 × 10 + nut | 4 | flange up into the platform plate |
| optional | bicycle inner tube offcut | 2 | 0.6 × 11.6 × 11.6 mm, into the pad recesses. Worth +60% grip |

Take the **MG90S** if the shop has it: same 9 g, same footprint, same pocket, metal gears and
2.2 kgf·cm instead of 1.8. Set `sv_torque = 0.216` and re-run to get the force numbers.

## Step 0 — before printing

The servo body and its mounting holes are standard. **The horn is not** — clones vary by more than
0.5 mm on hub diameter and arm thickness, and the horn pocket is the one feature this design
depends on. So print `fit_gauge` first: 20 minutes, three pockets 0.4 mm apart in depth, marker
holes counting 1–3 in the order of `gauge_depths = (3.2, 3.6, 4.0)`.

1. Push your horn into each pocket. You want the one where the horn seats fully and the arm does
   not rock. Put that depth in `horn_pocket_t` and re-run.
2. Slide the servo body into the fourth cutout. It should go in with a nudge and not rattle. If it
   is tight, your printer is running holes undersize; widen the `+0.4 / +0.6` in `base()`.

This measures your printer and your horn, not the design. Skipping it risks a jaw that spins on
the shaft, which you find out only after a 35-minute print.

PLA, 0.2 mm, 4 walls, 40% infill, **no support**. The jaws and the gate go on the bed **front face
down** — see PRINTING in the script's docstring. That is not the orientation they look like they
want, and the other way up needs 590 mm² of support under the gear.

## Step 1 — the servo

The servo drops in from the **back**, body first through the rectangular hole, flange flat against
the plate's back face. The hole locates it; the two self-tappers from its bag only hold it. They go
in from the back, through the flange, and thread into the two bosses standing on the front face —
about 6.5 mm of thread, which is plenty in PLA at 40%.

Do this before anything goes on the shaft. Afterwards you cannot reach the screws.

## Step 2a — the jaws

1. **Idler first.** Push `jaw_idler` onto the printed post at the right-hand pivot until the barb
   clicks over it. It should rotate freely with a little axial float; the 1.5 mm counterbore over a
   1.3 mm barb is what gives it that float. If it binds, the post is oversize — scale `post_d` down
   0.1 and reprint the base, not the jaw.
2. **Centre the servo** before the drive jaw goes on. Home is mid-travel: the jaws are parallel
   there and the pads 28 mm apart, and the mechanism swings ±26° either side. Drive the servo to
   its centre pulse (1500 µs) and leave it there.
3. Drop the horn into `jaw_drive`'s pocket, arm pointing out of the open end of the slot.
4. Put `jaw_drive` on the shaft with the gears **meshed and the fingers parallel**. Check the
   fingers look parallel before the screw goes in; if they sit one tooth out, lift the jaw off,
   rotate it one tooth and drop it back. One tooth is 17° of jaw, which you will see.
5. Drive the servo's horn screw down through the jaw into the shaft.

Travel is ±26° from home. The pads tilt as they close, so they touch at their **bottom corners**
first, at 19.9° — that is the mechanical hard stop and it is what limits the closed end to a 4.8 mm
mid-gap. **Clamp the firmware to ±26°** and let the stop be a backup, not the limit you drive into:
stalling an SG90 against it draws ~700 mA and cooks the little board inside.

## Step 2b — the hook

1. Centre the servo (1500 µs) as above.
2. Drop the horn into the `gate` pocket, put the gate on the shaft so its tip plugs the crook's
   mouth, and drive the horn screw.
3. The gate opens **clockwise** seen from the front, out through the mouth. The other way drives
   the tip into the crook and stalls. Check this by hand before you power it.

The beak carries the load; the gate only stops the loop escaping, and it plugs the 7 mm mouth with
about 0.5 mm clearance each side — a 2 mm wire cannot pass it. Targets need a loop with at least a
14 mm bore to drop onto the crook.

## Step 3 — onto the platform

Four M3 through the flange into the platform plate. The flange is 57 × 18 mm with holes on a
32 × 10 mm rectangle, which fits inside the 70 × 35 mm plate of
[ADR-0010](adr/0010-non-square-attachment-and-firmware-tilt-correction.md) — that ADR's open
question *"the platform plate becomes small, which constrains where the gripper can mount; check
against the gripper design"* is answered for this gripper: it fits, with 13 mm spare along the
plate's 70 mm side and 17 mm across its 35 mm side.

Centre the hole rectangle on the plate. The gripper's mass centre sits about 8 mm in front of the
bolt pattern's centre, because the servo hangs behind the plate; against a platform and payload of
~250 g that is under 1 mm of net offset, which is below the tilt error D-09 already carries.

## What this costs the robot

| | Value | Against |
|---|---|---|
| mass, with servo | 30 g (jaw), 24 g (hook) | moving mass in `sim/params.yaml` |
| drop, mount face to fingertip | 59.9 mm | **D-04 assumes 55 mm** |
| grip force | 2.60 N per pad | holds 265 g bare PLA vs R-03's 100 g target, 250 g stretch |
| opening | 4.8–51.5 mm | R-04 is a 50 mm cube — it fits, with 1.5 mm to spare |

Two of those need saying plainly rather than being buried:

- **The drop is 60 mm, not the 55 mm D-04 assumes.** It is set by the gear: the jaw hub and the
  sector's end teeth sweep a 14.4 mm circle, the mount flange has to clear that, and the finger has
  to reach past it to the object. 5 mm of extra drop lengthens the pendulum, and Q-C1 found the
  free-mode frequencies *fall sharply with a longer gripper drop* — so this wants re-running
  against the 6-DOF model before D-04 is fixed, not just noting.
- **A 50 mm cube is at the limit.** The open throat is 51.5 mm, and the pads are tilted 26° there,
  so contact on a full-width object is on the pad corners. Objects of 10–40 mm get the pads nearly
  flat and the full 2.6 N. Size the test-object set accordingly.

## Verifying a change

`gripper.py` is geometry plus a small amount of arithmetic, and the arithmetic is what the ADRs
will cite, so it is worth re-checking both after any edit. There are no unit tests; the checks that
caught the real bugs during design were:

- **sweep the travel and boolean-intersect the moving parts.** Rotate `jaw_drive` by θ and
  `jaw_idler` by −θ about their own pivots, intersect each against the other, the base and the
  servo, for θ over ±26°. Everything must be 0 except jaw-on-jaw beyond 19.9°, which is the pads
  meeting. This is what caught the gear phase (a mirror maps a tooth at 0° to a tooth at 180°, so
  the first version met tooth-on-tooth) and `hub_r` sitting outside the root circle, where the hub
  disc fills the tooth spaces the mating tips sweep through.
- **check `solids()` is 1 per part.** Two means something is floating — that is how the hook's beak
  was caught hanging unattached to the plate.
- **audit overhangs** by listing faces whose normal points at the bed. Both bases want their plate
  face down; the jaws and the gate want the *opposite* face down, and the audit is what says so.
