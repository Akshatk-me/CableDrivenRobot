# TM4C123GXL firmware

Bare metal — no TivaWare. TI's SDK needs a login, so it can't be fetched reproducibly on NixOS.
Everything here is register-level against the TM4C123GH6PM datasheet, in about 400 lines.

```
just                 # list commands  (direnv loads the shell when you cd in)
just doctor          # toolchain + board check, says what is missing
just flash blink     # stage 1: prove toolchain + board
just flash steppers  # stage 2: four cables moving
just monitor         # serial console
```

If `just: command not found`, direnv has not loaded: run `direnv allow` once in the repo root.
**`lm4flash` does not reset the target.** Without a reset the MCU keeps running the *old* image
and you end up testing code you did not just build — `just flash` therefore follows every
programming run with a SYSRESETREQ over the debug probe, and says so. (SRST is not wired through
the ICDI, so `openocd ... reset run` fails; writing `0x05FA0004` to AIRCR at `0xE000ED0C` works.)

`just` works from anywhere in the repo and finds the board by its USB VID:PID every time, so
moving it to a different port, or replugging mid-session, changes nothing. `just flash` waits
for the board to appear and retries. With two LaunchPads plugged in it asks which, and
`TIVA_SERIAL=0E2294A2 just flash` picks one. `make` still works if you prefer it.

## udev — probably not needed

On this machine `/dev/bus/usb/*` already comes out world-writable, so `lm4flash` works with no
extra configuration (`just doctor` confirms it). If that ever changes and doctor reports a
permission problem, add this to `/etc/nixos/configuration.nix` and `nixos-rebuild switch`:

```nix
services.udev.extraRules = ''
  # TI Stellaris/Tiva ICDI (EK-TM4C123GXL)
  SUBSYSTEM=="usb", ATTRS{idVendor}=="1cbe", ATTRS{idProduct}=="00fd", MODE="0666", GROUP="dialout", TAG+="uaccess"
  # ICDI virtual COM port
  SUBSYSTEM=="tty", ATTRS{idVendor}=="1cbe", ATTRS{idProduct}=="00fd", MODE="0666", GROUP="dialout", SYMLINK+="ttyICDI"
'';
```

Plug into the **DEBUG** micro-USB (the one by the power switch), not DEVICE. Check with
`lsusb | grep 1cbe`. If `lm4flash` still can't see it, `make openocd` uses OpenOCD's
`board/ek-tm4c123gxl.cfg` instead.

## Wiring

Full connection list, generated from this source: [`docs/wiring.md`](../docs/wiring.md)
(`just pinout` regenerates it).

Four DRV8825s. Pins chosen to sit on as few terminal blocks as possible on your breakout.

| Axis | DIR | STEP | Where |
|---|---|---|---|
| 1  (−x,−y) | PB5 | PB0 | top-right block |
| 2  (+x,−y) | PB1 | PE4 | top-right block |
| 3  (+x,+y) | PE5 | PB4 | top-right block |
| 4  (−x,+y) | PA6 | PA7 | top-right block |
| all | ENBL strapped to **PD1** (0 V) — PE1 unused | | top-left block |
| all | **3.3 V out: PD0**, driven high by the firmware | | top-left block |
| all | **0 V ref: PD1**, driven low — logic reference only | | top-left block |
| all | **GND** | | top-left block |
| LED | PF1 red, PF2 blue, PF3 green — on the LaunchPad itself | | |

Each axis is a two-wire run from adjacent terminals. Watch the pair boundaries: the block
reads `… PA7 PA6 | PA5 | PB4 PE5 | PE4 PB1 | PB0 PB5 …`, so terminals either side of a
boundary belong to *different* axes. Label the looms.

Axis numbering follows `sim/params.yaml`: cable 1 at the (−x,−y) corner, counter-clockwise
from above. The pinout leaves every breakout connector free — J5/J6 (PD0, PF0–PF4),
J7 (PC5/PC6), J8 (PD6/PD7) — so the DC-motor and encoder headers stay usable.

Per driver, besides STEP/DIR/~EN:

- **MODE2 high, MODE1 and MODE0 low** → 1/16 microstepping. They have internal pulldowns, so
  only MODE2 needs a wire to 3.3 V. If you change this, change `MICROSTEPS` in `steppers.h`.
- **~RESET and ~SLEEP tied to 3.3 V.** Miss this and the driver does nothing at all — it's the
  single most common DRV8825 mistake.
- **100 µF electrolytic across VMOT and GND, right at the driver.** Also not optional: the
  inductive kick from the motor coils will kill the driver without it.
- Set the current limit with the trimpot before connecting a motor: Vref = I_max / 2. For a
  typical 1.2 A NEMA 17, Vref ≈ 0.6 V, measured between the pot and GND.
- The TIVA is 3.3 V and the DRV8825's logic inputs are happy with that. Common the grounds.

### Pins to leave alone

- **PA0/PA1** — UART0 to the debugger's virtual COM port.
- **PC0–PC3** — JTAG. Use them and you lose the ability to flash the board.
- **PD0 is the 3.3 V rail**, driven high by `steppers_init()` at 8 mA drive. Two consequences:
  R9 bridges PD0 to **PB6** on the LaunchPad, so PB6 is the same net and also sits at 3.3 V —
  wire nothing to it. And PD0 is pin `IN_B` of connector **J5**, which now carries a permanent
  logic high, so leave J5 unused. If the real 3.3 V rail is also strapped to this terminal that
  is harmless: both ends are at the same potential, so no current flows.
- **PD1 is driven low** as a 0 V logic reference beside PD0 — a DMM black-probe point, or
  somewhere to strap a driver's M0/M1 low. **It is not a power ground.** A GPIO sinks a few mA;
  the DRV8825's GND pin carries the motor return current and must go to the real GND terminal.
  R10 bridges PD1 to **PB7**, so that is the same net — leave it unwired.
- **PF0 and PD7** are NMI pins and need a GPIOLOCK/GPIOCR unlock dance before they're GPIO.
  Nothing here uses them.

## What the three programs do

**blink** — green LED, 2 Hz, on the 16 MHz internal oscillator with no PLL, so there is nothing
that can hang before the first blink. 488 bytes. If this doesn't run, the problem is the board,
the cable or the udev rule, not your code.

**control** — the real thing, and what `just control` flashes. Inverse kinematics, the
trapezoid between two points, the soft limits and the stretch model all run on the TIVA; the host
only sends intent. One ASCII line in, one line out, 115200 on the ICDI virtual COM port:

| command | effect |
|---|---|
| `PING` | `OK PONG` |
| `STATUS` | `ST <state> <x y z> <l1..l4> <s1..s4>`, also pushed at 10 Hz |
| `LIMITS` | the soft box and the feed/accel ceilings |
| `HOME x y z` | declare the current pose; seeds the cable lengths from IK |
| `MOVE x y z [feed]` | coordinated Cartesian move |
| `JOG dx dy dz [feed]` | relative |
| `ACCEL a` | default 150 mm/s², ceiling 600 |
| `TEST n steps [sps]` | bring-up: pulse one axis raw, no kinematics, no homing. Drops the controller out of position control, so re-home afterwards |
| `EN 0\|1` | refused: ENBL is strapped to PD1 (see `EN_HARDWIRED`) |
| `STOP` / `CLEAR` | e-stop and release |

States: `NOHOME` → `IDLE` → `MOVING`, plus `ESTOP`. LED: blue not homed, green ready, flashing
green moving, red e-stopped. SW1 on the LaunchPad is a host-independent e-stop.

The IK is the tangent model of ADR-0009, not a straight line to the axis, and it agrees with
`sim/cdpr/kinematics.py` to 1.7e-13 mm over the work area — the two are the same model, so a
simulation result means something about the machine.

**E-stop keeps the coils energised on purpose.** `~ENABLE` high frees the motors and a suspended
platform then falls. `STOP` halts stepping and holds. Cutting VMOT (the latching switch, BOM 14)
does drop it, which is correct for a real emergency and wrong for an everyday stop.

**steppers** — bench demo without the planner, 80 MHz via the PLL. SysTick fires at 20 kHz; each tick adds a Q16 rate to a
per-axis accumulator and emits a step pulse on overflow (a DDA, so all four axes start and finish
together). Pulses are ~3 µs high against the DRV8825's 1.9 µs minimum. Max step rate is the tick
rate, 20 kHz — at 51.7 steps/mm that's 387 mm/s of cable, far more than you need.

The demo pays all four cables in 20 mm, holds for 10 s, pays them out again, and repeats.
Red = idle, green = moving, blue = holding. **Put the drums on the bench without cables the
first time** and watch the direction each one turns; flip entries in `DIR_SIGN[]` in
`steppers.c` for any that run backwards.

## The cable model is a placeholder

`src/cable.c`, and it is a guess with the right order of magnitude, not data:

- **Elastic**: ε = T/EA with EA = 3000 N (the `assumed` value already in `sim/params.yaml`).
  At 2 N that's 0.067 % — 0.6 mm on a 900 mm cable.
- **Creep**: ε(t) = 0.002 · log₁₀(1 + t/60 s). Braided UHMWPE — which is what Indian-market
  "Dyneema" PE braid is, whatever the spool says — creeps logarithmically under steady load, and
  0.1–0.3 % per decade of time is the usual range at ~10 % of breaking load. Over an hour that's
  0.36 %, i.e. **3.2 mm on a 900 mm cable**: most of the ±5 mm R-05 budget, and five times the
  elastic term.

Both get replaced by EXP-01 (Q-F1). Note the hold phase exists precisely to show creep: the
geometry isn't changing, but the compensation keeps commanding small corrections.

**Not modelled, and more important than either:** constructional stretch. A new braid gives up
1–3 % the first few times it's loaded, permanently. No model tracks that. Pre-stretch every cable
at 2–3× working tension for a few minutes *before* homing, or your first hour is all bedding-in.


## Control panel

```
just ui          # or: uv run python host/cdpr_ui.py
just control     # flash the controller, then open the UI
```

`host/cdpr_ui.py` (Tkinter, no extra system packages) finds the board by USB VID:PID like
everything else here. It shows a top view of the work area with the pulleys, the cables and the
platform, click-to-set-target, jog pad with a step-size selector, arrow-key jogging, live cable
lengths and step counts, and the raw protocol in a pane at the bottom so nothing is hidden.

The point of it is to make mistakes hard: targets are bounds-checked and drawn on the map before
they are sent, jog and Go stay disabled until the board reports it is homed, `Set home` asks for
confirmation because it redefines the coordinate frame, and unticking `drivers enabled` warns
that the platform will drop. Space or Escape is STOP, from anywhere in the window.
