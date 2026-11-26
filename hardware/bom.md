# Bill of materials

Status: `need` · `ordered` · `received` · `from lab`.
Every purchased item needs a GST bill with the professor's name and department address, plus proof of payment.
Keep scanned bills in `hardware/bills/`.

| # | Part | Spec | Qty | Source | Status | Cost (₹) | Bill |
|---|---|---|---|---|---|---|---|
| 1 | 2020 aluminium extrusion | 600 mm lengths, shop-cut | 12 | Lohar Chawl / Nagdevi St | need | | |
| 2 | Corner L-bracket for 2020 | Metal, with rib | 24 | Lohar Chawl | need | | |
| 3 | Drop-in T-nut | M5, 2020 series | 60 | Lohar Chawl | need | | |
| 4 | Bolt | M5 × 10, button or socket head | 60 | Lohar Chawl | need | | |
| 5 | NEMA 17 L-mount bracket | | 4 | Lohar Chawl / Lamington Rd | need | | |
| 6 | ~~Swivel pulleys for top corners~~ | Not bought: built from items 19–25 + printed parts (ADR-0009, `hardware/CAD/pulleys.py`) | — | — | dropped | 0 | — |
| 7 | NEMA 17 stepper motor | Model and torque TBD — read the label | 4 | Lab | from lab | 0 | — |
| 8 | Stepper driver | A4988 or DRV8825 | 4 | Lab / Lamington Rd | need | | |
| 9 | Controller board | TIVA TM4C123 (or approved alternative) | 1 | Lab | need | | |
| 10 | Power supply | 12 V, ≥ 5 A SMPS | 1 | Lab / Lamington Rd | need | | |
| 11 | Braided PE fishing line | 0.3–0.5 mm, ~20 m | 1 | Fishing tackle shop | need | | |
| 12 | Electromagnet | 12 V DC, **3 kgf** rated holding force, ~0.3 A, 25 mm face. Used as the end effector; objects carry a glued steel washer | 1 | Lamington Rd | need | | |
| 13 | MOSFET module or relay + flyback diode | Logic-level | 1 | Lamington Rd | need | | |
| 14 | Emergency stop switch | Latching, rated for 12 V 5 A | 1 | Lamington Rd | need | | |
| 15 | Spools | 3D printed, 5 mm D-bore, grub screw | 4 | Printed | need | 0 | — |
| 16 | Pulley head: swivel housing + yoke + wheel | 3D printed, `hardware/CAD/cdpr_frame_v2/`. Housings already printed | 4 of each | Printed | housings printed | 0 | — |
| 17 | Platform | ~100 × 100 mm MDF / acrylic / printed | 1 | Printed / lab | need | 0 | — |
| 18 | Steel washers for test objects | M8–M10 flat | 10 | Lohar Chawl | need | | |
| 19 | Ball bearing | **608RS**, 8 × 22 × 7 mm. Pop the rubber seals out and degrease before use — sealed drag stalls the swivel at low tension (Q-F5) | 8 + 2 spare | Have | have | | |
| 20 | Screw | M8 × 20 **socket cap** — swivel. Not 25 (bottoms out in the nut slot), not with a washer (loses thread engagement); a 6 mm hex key reaches it through the plate's ø20 hole | 4 | Lohar Chawl | need | | |
| 21 | Bolt | M8 × 30, hex or socket head — wheel axle | 4 | Lohar Chawl | need | | |
| 22 | Nut | M8 plain (AF 13) for the swivel slot, 4; M8 nyloc for the wheel axle, 4 | 8 | Lohar Chawl | need | | |
| 23 | ~~Flat washer, M8~~ | Not used on the swivel: it would cost 1.6 mm of thread in the nut, and anything reaching ø18 locks the bearing. Only for the wheel axle, optional | — | — | dropped | 0 | — |
| 24 | Bolt + nyloc nut | M3 × 25 — cable keeper pins, 2 per pulley | 8 + 8 | Lohar Chawl | need | | |
| 25 | Screw + nut | M4 × 18 + M4 nut — housing ears into the 8 mm top plate, 3 per head | 12 + 12 | Lohar Chawl | need | | |
| 26 | Micro servo | **SG90**, or **MG90S** if stocked (same 9 g and same footprint, metal gears, 2.2 vs 1.8 kgf·cm — take it). Must come **with its horn and its 3 screws**: those are the only fasteners the gripper needs | 1 + 1 spare | Mangaldeep | need | | |
| 27 | Gripper: base + jaws, or base + gate | 3D printed, `hardware/CAD/gripper.py`. Print `fit_gauge` first — the horn pocket is clone-dependent (`docs/assembly-gripper.md`) | 1 set | Printed | need | 0 | — |
| 28 | Screw + nut | M3 × 10 + M3 nut — gripper flange up into the platform plate, 4 off | 4 + 4 | Lohar Chawl | need | | |
| 29 | Bicycle inner tube offcut | Two 0.6 × 11.6 mm pads into the jaw recesses; worth +60% grip force. Any puncture-repair scrap | 1 | Cycle shop / scrap | need | 0 | — |

**Total purchased:** ₹ ____ / 5,000 (C-01)

Items 26–29 are the **servo gripper**, which is an alternative to the electromagnet (item 12), not an
addition to it. D-12 is still ADR-0007's electromagnet; `docs/assembly-gripper.md` gives the servo
option measured numbers so the two can be compared before D-12 is settled. Buy one or the other.
