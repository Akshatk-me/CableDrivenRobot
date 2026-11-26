# CDPR task runner.  `just` from anywhere in the repo -- it walks up to find this file.
# Nothing here hardcodes a USB port, a bus number or /dev/ttyACM0: the board is
# found by its VID:PID (1cbe:00fd) every single time, so replugging is a non-event.

set shell := ["bash", "-euo", "pipefail", "-c"]

fw := justfile_directory() / "firmware"
vid := "1cbe"
pid := "00fd"
# Only needed if two LaunchPads are plugged in at once:  TIVA_SERIAL=0E2294A2 just flash
serial := env_var_or_default("TIVA_SERIAL", "")

_boards := '''
find_boards() {
  for d in /sys/bus/usb/devices/*/; do
    [ "$(cat "$d/idVendor" 2>/dev/null || true)" = "''' + vid + '''" ] || continue
    [ "$(cat "$d/idProduct" 2>/dev/null || true)" = "''' + pid + '''" ] || continue
    printf '%s %s\n' "$(cat "$d/serial" 2>/dev/null || echo unknown)" "$d"
  done
}
usb_node() {   # $1 = sysfs dir
  printf '/dev/bus/usb/%03d/%03d\n' "$(cat "$1/busnum")" "$(cat "$1/devnum")"
}
tty_of() {     # $1 = serial
  local l="/dev/serial/by-id/usb-Texas_Instruments_In-Circuit_Debug_Interface_$1-if00"
  [ -e "$l" ] && { readlink -f "$l"; return; }
  find /sys/bus/usb/devices -maxdepth 3 -path "*tty/ttyACM*" -printf '/dev/%f\n' 2>/dev/null | head -1
}
pick() {
  local want="${TIVA_SERIAL:-}" n
  mapfile -t rows < <(find_boards)
  n=${#rows[@]}
  if   [ "$n" -eq 0 ]; then echo "no TIVA found" >&2; return 1
  elif [ -n "$want" ]; then
    for r in "${rows[@]}"; do [ "${r%% *}" = "$want" ] && { echo "$r"; return; }; done
    echo "TIVA_SERIAL=$want not plugged in" >&2; return 1
  elif [ "$n" -eq 1 ]; then echo "${rows[0]}"
  else
    echo "$n boards plugged in; pick one with TIVA_SERIAL=<serial>:" >&2
    for r in "${rows[@]}"; do echo "  ${r%% *}" >&2; done; return 1
  fi
}
'''

# list the commands
default:
    @just --list --unsorted

# is the board there, and on which port right now
detect:
    #!/usr/bin/env bash
    set -euo pipefail
    {{ _boards }}
    rows=$(find_boards) || true
    [ -n "$rows" ] || { echo "no TIVA on USB. Plug the DEBUG port (next to the power switch)."; exit 1; }
    while read -r ser dir; do
      echo "TIVA  serial $ser"
      echo "  usb   $(usb_node "$dir")  $(stat -c '%A %U:%G' "$(usb_node "$dir")")"
      echo "  tty   $(tty_of "$ser" || echo '(none)')"
      echo "  port  $(basename "$dir")   # changes when you replug; nothing here depends on it"
    done <<< "$rows"

# block until a board shows up (default 60 s) -- `just wait && just flash`
wait seconds="60":
    #!/usr/bin/env bash
    set -euo pipefail
    {{ _boards }}
    for _ in $(seq {{ seconds }}0); do
      [ -n "$(find_boards)" ] && { echo "board present"; exit 0; }
      sleep 0.1
    done
    echo "timed out after {{ seconds }}s waiting for a TIVA" >&2; exit 1

# compile everything
build:
    @make -C {{ fw }}

# compile one target: blink | steppers
build-one target:
    @make -C {{ fw }} {{ target }}

# build + flash. waits for the board, retries once, survives a replug
flash target="blink":
    #!/usr/bin/env bash
    set -euo pipefail
    {{ _boards }}
    make -C {{ fw }} {{ target }}
    bin="{{ fw }}/build/{{ target }}.bin"
    for attempt in 1 2 3; do
      if [ -z "$(find_boards)" ]; then
        echo "waiting for the board..."
        for _ in $(seq 300); do [ -n "$(find_boards)" ] && break; sleep 0.1; done
      fi
      row=$(pick) || exit 1
      ser=${row%% *}
      echo "flashing {{ target }} to $ser (attempt $attempt)"
      if lm4flash -s "$ser" "$bin"; then
        # lm4flash writes flash but does NOT reset: without this the MCU keeps
        # running the OLD image, and you test code you did not just build.
        if openocd -f board/ek-tm4c123gxl.cfg \
             -c "init; halt; mww 0xE000ED0C 0x05FA0004; shutdown" >/dev/null 2>&1; then
          echo "done (flashed and reset)"
        else
          echo "done -- FLASHED BUT NOT RESET: press the RESET button to run it"
        fi
        exit 0
      fi
      echo "retrying in 1 s -- if it keeps failing, tap RESET and run again" >&2
      sleep 1
    done
    exit 1

# the two targets, spelled out
blink: (flash "blink")
steppers: (flash "steppers")

# open the serial console, finding the port by serial number not by number
monitor baud="115200":
    #!/usr/bin/env bash
    set -euo pipefail
    {{ _boards }}
    row=$(pick); ser=${row%% *}
    dev=$(tty_of "$ser")
    [ -n "$dev" ] || { echo "board found but no serial port; is the VCP enabled?" >&2; exit 1; }
    echo "$dev @ {{ baud }}   (ctrl-a ctrl-x to quit)"
    picocom -b {{ baud }} "$dev"

# restart the board. SRST is not wired through the ICDI, so this asks the
# Cortex-M4 to reset itself by writing SYSRESETREQ into AIRCR.
reset:
    @openocd -f board/ek-tm4c123gxl.cfg -c "init; halt; mww 0xE000ED0C 0x05FA0004; shutdown" 2>&1 | tail -2

# why isn't it working
doctor:
    #!/usr/bin/env bash
    set -euo pipefail
    {{ _boards }}
    ok=0
    for t in arm-none-eabi-gcc make lm4flash; do
      if command -v $t >/dev/null; then echo "ok    $t"; else echo "MISSING $t -- run: nix develop .#firmware"; ok=1; fi
    done
    rows=$(find_boards) || true
    if [ -z "$rows" ]; then
      echo "MISSING board. Check: DEBUG port (not DEVICE), the POWER/DEBUG switch set to DEBUG, cable is data not charge-only."
      ok=1
    else
      while read -r ser dir; do
        node=$(usb_node "$dir")
        echo "ok    board $ser at $node"
        if [ -w "$node" ]; then echo "ok    writable"; else
          echo "MISSING write permission on $node -- add the udev rule in firmware/README.md"; ok=1; fi
      done <<< "$rows"
    fi
    exit $ok

# regenerate docs/wiring.md from the firmware pin tables
pinout:
    @cd {{ justfile_directory() }} && uv run python firmware/tools/pinout.py

# bring-up: step one motor at a time, no kinematics. `just motortest 1`
motortest axis="all" steps="3200" sps="800":
    @cd {{ justfile_directory() }} && uv run python host/motortest.py {{ axis }} {{ steps }} {{ sps }}

# build the final presentation (regenerates every figure first)
slides:
    @cd {{ justfile_directory() }} && uv run python hardware/CAD/render.py
    @cd {{ justfile_directory() }} && uv run python docs/presentation/diagrams.py
    @cd {{ justfile_directory() }}/docs/presentation && latexmk -pdf -interaction=nonstopmode final.tex >/dev/null
    @cd {{ justfile_directory() }}/docs/presentation && \
      python3 -c "import re,sys; log=open('final.log').read(); \
      bad=sorted({(int(m.group(4)),float(m.group(2))) for m in re.finditer(r'Overfull .(vbox|hbox) .([0-9.]+)pt too (high|wide).(?: in paragraph at lines|detected at line) ([0-9]+)',log) if float(m.group(2))>=3}); \
      [print(f'  SLIDE OVERFLOWS by {a:.0f}pt at final.tex:{l}') for l,a in bad]; \
      print('docs/presentation/final.pdf' + (' -- fix the overflows above' if bad else ' ok'))"

# rebuild the presentation on every save
slides-watch:
    @cd {{ justfile_directory() }}/docs/presentation && latexmk -pdf -pvc final.tex

# control panel: the UI that drives the robot
ui:
    @cd {{ justfile_directory() }} && uv run python host/cdpr_ui.py

# flash the full controller (IK + planner on the board) and open the UI
control: (flash "control")
    @just ui

# check it is safe to unplug, and say what is holding it if not
eject:
    #!/usr/bin/env bash
    set -euo pipefail
    {{ _boards }}
    rows=$(find_boards) || true
    [ -n "$rows" ] || { echo "nothing plugged in -- already ejected"; exit 0; }
    while read -r ser dir; do
      echo "TIVA $ser"
      busy=0
      dev=$(tty_of "$ser" || true)
      # anything holding the serial port? (picocom, screen, a python session...)
      if [ -n "$dev" ]; then
        for fd in /proc/[0-9]*/fd/*; do
          tgt=$(readlink "$fd" 2>/dev/null || true)
          [ "$tgt" = "$dev" ] || continue
          pid=${fd#/proc/}; pid=${pid%%/*}
          echo "  BUSY  $dev held by pid $pid ($(cat /proc/$pid/comm 2>/dev/null || echo ?))"
          busy=1
        done
      fi
      # a flash or debug session in flight?
      for proc in lm4flash openocd arm-none-eabi-gdb; do
        if pgrep -x "$proc" >/dev/null 2>&1; then
          echo "  BUSY  $proc is running (pid $(pgrep -x $proc | tr '\n' ' '))"; busy=1
        fi
      done
      if [ "$busy" -ne 0 ]; then
        echo "  -> close those first (picocom quits with ctrl-a ctrl-x), then run just eject again"
        exit 1
      fi
      echo "  ok    no process holds $dev"
      echo "  ok    no flash or debug session running"
      echo "  note  the ICDI has no write cache, so there is nothing to flush."
      echo "        Flash is already committed; the MCU keeps running on USB power"
      echo "        until you pull the cable. Safe to unplug."
      echo
      echo "  Before unplugging with motors wired: the MCU dies but the DRV8825s"
      echo "  hold their last coil state as long as VMOT is live, so the platform"
      echo "  stays put. Cutting VMOT instead frees the motors and it will drop."
    done <<< "$rows"

clean:
    @make -C {{ fw }} clean
