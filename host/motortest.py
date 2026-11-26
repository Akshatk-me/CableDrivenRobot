#!/usr/bin/env python3
"""Bring-up: step one motor at a time, no kinematics, no homing.

    uv run python host/motortest.py 1            one rev of axis 1
    uv run python host/motortest.py 1 -3200      the other way
    uv run python host/motortest.py all          each axis in turn
    uv run python host/motortest.py 1 800 200    800 steps at 200 steps/s

3200 steps = one full turn of the drum at 1/16 microstepping.
"""
import sys
import time

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from link import Link, Status                       # noqa: E402

STEPS_PER_REV = 3200


def run(lk, axis, steps, sps):
    lk.drain()
    lk.send(f"TEST {axis} {steps} {sps}")
    time.sleep(0.3)
    for kind, line in lk.drain():
        if kind == "rx" and not line.startswith("ST "):
            print(f"   board: {line}")
    dur = abs(steps) / sps
    t0, moved = time.time(), None
    start = None
    while time.time() - t0 < dur + 1.0:
        time.sleep(0.2)
        for kind, line in lk.drain():
            if kind != "rx":
                continue
            st = Status.parse(line)
            if st:
                if start is None:
                    start = st.steps[axis - 1]
                moved = st.steps[axis - 1] - start
    print(f"   counter moved {moved} steps (asked for {steps})")
    return moved


def main() -> int:
    arg = sys.argv[1] if len(sys.argv) > 1 else "all"
    steps = int(sys.argv[2]) if len(sys.argv) > 2 else STEPS_PER_REV
    sps = float(sys.argv[3]) if len(sys.argv) > 3 else 800.0

    lk = Link()
    try:
        print("connected:", lk.connect())
    except Exception as e:
        print(f"cannot connect: {e}\n(is the UI holding the port? press Disconnect)")
        return 1
    time.sleep(0.6)

    axes = range(1, 5) if arg == "all" else [int(arg)]
    for ax in axes:
        print(f"\naxis {ax}: {steps} steps at {sps:g}/s  "
              f"({abs(steps)/STEPS_PER_REV:.2f} rev, {abs(steps)/sps:.1f} s)")
        run(lk, ax, steps, sps)
        if arg == "all" and ax != 4:
            input("   press Enter for the next axis ")
    lk.disconnect()
    print("\nThe board is now UNHOMED (TEST drops out of position control).")
    print("Re-home in the UI before any MOVE.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
