#!/usr/bin/env python3
"""CDPR control panel.

The host sends intent and nothing else -- inverse kinematics, the trapezoid
between two points, the soft limits and the stretch model all run on the TIVA
(firmware/src/{geom,planner,cable}.c). This window exists to make the intent
hard to get wrong: targets are bounds-checked and shown on a map before they
are sent, controls that would be meaningless are disabled, and the raw
protocol stays visible at the bottom so nothing is hidden.

    just ui          (or:  uv run python host/cdpr_ui.py)
"""
from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from link import Link, Status, find_ports

# Mirrors firmware/include/geom.h. The board re-checks everything and is the
# authority; these are here so the UI can grey out a bad target before sending.
LIM_XY, LIM_Z_MIN, LIM_Z_MAX = 175.0, 30.0, 260.0
PULLEY_XY, FEED_MAX, ACCEL_MAX = 225.0, 120.0, 600.0

# Set to "dark" for the old scheme.
THEME = "light"

PALETTES = {
    "light": dict(
        bg="#f4f5f7", fg="#1b1c20", dim="#63666e", field="#ffffff",
        disabled="#e3e5e9", canvas="#ffffff", edge="#ccced6",
        grid="#d8dae1", label="#9497a0", pulley="#878a94", cable="#4f8f6c",
        log_bg="#ffffff", log_fg="#4a4d55", banner_bg="#ffe2b8",
        banner_fg="#5c3d00",
        ok="#2e7d32", warn="#b36b00", bad="#c62828", accent="#1565c0",
    ),
    "dark": dict(
        bg="#1e1f23", fg="#e8e8ea", dim="#8b8d94", field="#2a2c31",
        disabled="#2a2c31", canvas="#17181b", edge="#33353c",
        grid="#3a3d45", label="#4a4d55", pulley="#555963", cable="#2f6b4f",
        log_bg="#131417", log_fg="#8b8d94", banner_bg="#ffb300",
        banner_fg="#1a1a1a",
        ok="#4caf50", warn="#ffb300", bad="#e53935", accent="#42a5f5",
    ),
}
C = PALETTES[THEME]
BG, FG, DIM = C["bg"], C["fg"], C["dim"]
OK, WARN, BAD, ACCENT = C["ok"], C["warn"], C["bad"], C["accent"]
STATE_COLOUR = {"IDLE": OK, "MOVING": ACCENT, "NOHOME": WARN,
                "ESTOP": BAD, "OFFLINE": DIM}


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("CDPR control")
        self.configure(bg=BG)
        self.link = Link()
        self.status = Status()
        self.target = [0.0, 0.0, 150.0]
        self.axis_mask = 0xF          # until the board tells us otherwise

        self._build()
        self.after(50, self._poll)
        self.bind("<space>", lambda e: self.stop())
        self.bind("<Escape>", lambda e: self.stop())
        for key, d in (("Left", (-1, 0, 0)), ("Right", (1, 0, 0)),
                       ("Up", (0, 1, 0)), ("Down", (0, -1, 0)),
                       ("Prior", (0, 0, 1)), ("Next", (0, 0, -1))):
            self.bind(f"<{key}>", lambda e, d=d: self.jog(*d))
        self.protocol("WM_DELETE_WINDOW", self.quit_app)

    # ---------------------------------------------------------------- layout
    def _build(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(".", background=BG, foreground=FG, fieldbackground=C["field"])
        style.configure("TButton", padding=5)
        style.map("TButton",
                  background=[("disabled", C["disabled"])],
                  foreground=[("disabled", C["dim"])])
        style.configure("TCombobox", fieldbackground=C["field"], background=C["field"])
        style.configure("TEntry", fieldbackground=C["field"])

        top = tk.Frame(self, bg=BG); top.pack(fill="x", padx=10, pady=(10, 4))
        self.port_box = ttk.Combobox(top, width=38, values=[], state="readonly")
        self.port_box.pack(side="left")
        self.btn_conn = ttk.Button(top, text="Connect", command=self.toggle_conn)
        self.btn_conn.pack(side="left", padx=6)
        ttk.Button(top, text="Rescan", command=self.rescan).pack(side="left")
        self.lbl_state = tk.Label(top, text="OFFLINE", bg=BG, fg=DIM,
                                  font=("TkDefaultFont", 14, "bold"))
        self.lbl_state.pack(side="right")

        body = tk.Frame(self, bg=BG); body.pack(fill="both", expand=True, padx=10)
        self.canvas = tk.Canvas(body, width=380, height=380, bg=C["canvas"],
                                highlightthickness=1, highlightbackground=C["edge"])
        self.canvas.pack(side="left")
        self.canvas.bind("<Button-1>", self.click_map)

        right = tk.Frame(body, bg=BG); right.pack(side="left", fill="both",
                                                  expand=True, padx=(10, 0))
        self._build_readout(right)
        self._build_jog(right)
        self._build_move(right)
        self._build_home(right)
        self._build_bringup(right)

        self.banner = tk.Label(self, text="", bg=C["banner_bg"], fg=C["banner_fg"],
                               font=("TkDefaultFont", 10, "bold"))
        bottom = tk.Frame(self, bg=BG); bottom.pack(fill="x", padx=10, pady=8)
        self.btn_stop = tk.Button(bottom, text="STOP   (space)", bg=BAD, fg="white",
                                  font=("TkDefaultFont", 15, "bold"), height=2,
                                  command=self.stop, activebackground="#e5544a")
        self.btn_stop.pack(side="left", fill="x", expand=True)
        self.btn_clear = ttk.Button(bottom, text="Clear e-stop", command=self.clear)
        self.btn_clear.pack(side="left", padx=6)
        # ENBL is strapped to PD1 on the hardware, so there is nothing to toggle.
        # Showing a live checkbox would imply the motors can be freed from here.
        tk.Label(bottom, text="drivers: hardwired ON (PD1)", bg=BG, fg=DIM,
                 font=("TkDefaultFont", 9)).pack(side="left", padx=8)

        self.log = tk.Text(self, height=8, bg=C["log_bg"], fg=C["log_fg"], insertbackground=FG,
                           font=("TkFixedFont", 9), highlightthickness=0, wrap="none")
        self.log.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.rescan()
        self._refresh_enabled()

    def _build_readout(self, p) -> None:
        f = tk.LabelFrame(p, text="measured", bg=BG, fg=DIM); f.pack(fill="x")
        self.lbl_pose = tk.Label(f, text="—", bg=BG, fg=FG,
                                 font=("TkFixedFont", 12), justify="left")
        self.lbl_pose.pack(anchor="w", padx=8, pady=2)
        self.lbl_len = tk.Label(f, text="—", bg=BG, fg=DIM,
                                font=("TkFixedFont", 9), justify="left")
        self.lbl_len.pack(anchor="w", padx=8, pady=(0, 6))

    def _build_jog(self, p) -> None:
        f = tk.LabelFrame(p, text="jog  (arrows, PgUp/PgDn)", bg=BG, fg=DIM)
        f.pack(fill="x", pady=8)
        self.step = tk.DoubleVar(value=5.0)
        row = tk.Frame(f, bg=BG); row.pack(pady=4)
        for s in (0.5, 1, 5, 10, 50):
            ttk.Radiobutton(row, text=f"{s:g}", value=s,
                            variable=self.step).pack(side="left")
        tk.Label(row, text="mm", bg=BG, fg=DIM).pack(side="left", padx=(4, 0))

        pad = tk.Frame(f, bg=BG); pad.pack(pady=4)
        self.jog_btns = []
        def jb(txt, r, c, d):
            b = ttk.Button(pad, text=txt, width=4, command=lambda: self.jog(*d))
            b.grid(row=r, column=c, padx=2, pady=2)
            self.jog_btns.append(b)
        jb("Y+", 0, 1, (0, 1, 0)); jb("X−", 1, 0, (-1, 0, 0))
        jb("X+", 1, 2, (1, 0, 0)); jb("Y−", 2, 1, (0, -1, 0))
        jb("Z+", 0, 3, (0, 0, 1)); jb("Z−", 2, 3, (0, 0, -1))

    def _build_move(self, p) -> None:
        f = tk.LabelFrame(p, text="go to point", bg=BG, fg=DIM); f.pack(fill="x")
        g = tk.Frame(f, bg=BG); g.pack(padx=8, pady=6, anchor="w")
        self.ent = {}
        for i, (name, val) in enumerate((("x", 0.0), ("y", 0.0), ("z", 150.0))):
            tk.Label(g, text=name, bg=BG, fg=DIM).grid(row=0, column=i * 2)
            e = ttk.Entry(g, width=7); e.insert(0, f"{val:g}")
            e.grid(row=0, column=i * 2 + 1, padx=(2, 8))
            e.bind("<KeyRelease>", lambda ev: self.draw())
            self.ent[name] = e
        tk.Label(g, text="feed", bg=BG, fg=DIM).grid(row=1, column=0, pady=(6, 0))
        self.ent["feed"] = ttk.Entry(g, width=7); self.ent["feed"].insert(0, "40")
        self.ent["feed"].grid(row=1, column=1, pady=(6, 0))
        tk.Label(g, text="mm/s", bg=BG, fg=DIM).grid(row=1, column=2, sticky="w")
        self.btn_go = ttk.Button(g, text="Go", command=self.go)
        self.btn_go.grid(row=1, column=4, columnspan=2, pady=(6, 0), sticky="ew")
        self.lbl_tgt = tk.Label(f, text="", bg=BG, fg=DIM, font=("TkDefaultFont", 9))
        self.lbl_tgt.pack(anchor="w", padx=8, pady=(0, 6))

    def _build_bringup(self, p) -> None:
        """Raw single-motor stepping. No kinematics, no homing -- this is the
        honest control when not every axis is wired and working."""
        f = tk.LabelFrame(p, text="bring-up: one motor, raw steps", bg=BG, fg=DIM)
        f.pack(fill="x")
        g = tk.Frame(f, bg=BG); g.pack(padx=8, pady=6, anchor="w")
        tk.Label(g, text="axis", bg=BG, fg=DIM).grid(row=0, column=0)
        self.bu_axis = ttk.Combobox(g, width=3, state="readonly", values=[1, 2, 3, 4])
        self.bu_axis.current(0); self.bu_axis.grid(row=0, column=1, padx=(2, 8))
        tk.Label(g, text="steps", bg=BG, fg=DIM).grid(row=0, column=2)
        self.bu_steps = ttk.Entry(g, width=6); self.bu_steps.insert(0, "400")
        self.bu_steps.grid(row=0, column=3, padx=(2, 8))
        tk.Label(g, text="per s", bg=BG, fg=DIM).grid(row=0, column=4)
        self.bu_sps = ttk.Entry(g, width=5); self.bu_sps.insert(0, "200")
        self.bu_sps.grid(row=0, column=5, padx=(2, 8))
        self.bu_minus = ttk.Button(g, text="− steps", width=8,
                                   command=lambda: self.raw_step(-1))
        self.bu_plus = ttk.Button(g, text="+ steps", width=8,
                                  command=lambda: self.raw_step(+1))
        self.bu_minus.grid(row=1, column=0, columnspan=3, pady=(6, 0), sticky="ew")
        self.bu_plus.grid(row=1, column=3, columnspan=3, pady=(6, 0), sticky="ew")
        tk.Label(f, text="+ pays cable out  ·  3200 steps = one drum turn at 1/16",
                 bg=BG, fg=DIM, font=("TkDefaultFont", 8)).pack(anchor="w", padx=8, pady=(0, 6))

    def raw_step(self, sign: int) -> None:
        try:
            n = int(self.bu_steps.get()) * sign
            sps = float(self.bu_sps.get())
        except ValueError:
            messagebox.showwarning("Bring-up", "Numbers only.")
            return
        self._send(f"TEST {self.bu_axis.get()} {n} {sps:g}")

    def _build_home(self, p) -> None:
        f = tk.LabelFrame(p, text="home  (declare where it is now)", bg=BG, fg=DIM)
        f.pack(fill="x", pady=8)
        g = tk.Frame(f, bg=BG); g.pack(padx=8, pady=6, anchor="w")
        self.hent = {}
        for i, (name, val) in enumerate((("x", 0.0), ("y", 0.0), ("z", 150.0))):
            tk.Label(g, text=name, bg=BG, fg=DIM).grid(row=0, column=i * 2)
            e = ttk.Entry(g, width=6); e.insert(0, f"{val:g}")
            e.grid(row=0, column=i * 2 + 1, padx=(2, 6))
            self.hent[name] = e
        self.btn_home = ttk.Button(g, text="Set home", command=self.home)
        self.btn_home.grid(row=0, column=6, padx=(6, 0))

    # ------------------------------------------------------------- behaviour
    def rescan(self) -> None:
        ports = find_ports()
        self.port_box["values"] = [f"{d}   ({s})" for d, s in ports]
        if ports:
            self.port_box.current(0)
        else:
            self.port_box.set("no TIVA found — plug in the DEBUG port")

    def toggle_conn(self) -> None:
        if self.link.open:
            self.link.disconnect()
            self.status = Status()
            self.btn_conn.config(text="Connect")
        else:
            try:
                sel = self.port_box.get().split()[0]
                dev = self.link.connect(sel if sel.startswith("/dev") else None)
            except Exception as e:
                messagebox.showerror("Connect failed", str(e))
                return
            self.btn_conn.config(text="Disconnect")
            self._log("--", f"connected {dev}")
            self.link.send("LIMITS")
        self._refresh_enabled()

    def _send(self, cmd: str) -> None:
        try:
            self.link.send(cmd)
        except Exception as e:
            messagebox.showerror("Send failed", str(e))

    def stop(self) -> None:
        if self.link.open:
            self._send("STOP")

    def clear(self) -> None:
        if self.link.open:
            self._send("CLEAR")

    def jog(self, dx: int, dy: int, dz: int) -> None:
        if not (self.link.open and self.status.state in ("IDLE", "MOVING")):
            return
        s = self.step.get()
        t = [self.status.pose[i] + s * d for i, d in enumerate((dx, dy, dz))]
        if not self.in_bounds(t):
            self._log("--", f"jog refused: {t} is outside the work area")
            return
        self._send(f"JOG {dx*s:g} {dy*s:g} {dz*s:g} {self.feed():g}")

    def go(self) -> None:
        t = self.entered()
        if t is None:
            return
        if not self.in_bounds(t):
            messagebox.showwarning("Out of bounds", "That point is outside the work area.")
            return
        self._send(f"MOVE {t[0]:g} {t[1]:g} {t[2]:g} {self.feed():g}")

    def home(self) -> None:
        try:
            p = [float(self.hent[k].get()) for k in "xyz"]
        except ValueError:
            messagebox.showwarning("Home", "Numbers only.")
            return
        if not messagebox.askokcancel(
                "Set home?",
                f"This declares the platform is at ({p[0]:g}, {p[1]:g}, {p[2]:g}) mm "
                "right now, and every later move is measured from it.\n\n"
                "Park it on the mark first — the accuracy of everything after "
                "depends on this being true."):
            return
        self._send(f"HOME {p[0]:g} {p[1]:g} {p[2]:g}")

    def click_map(self, ev) -> None:
        x, y = self.from_px(ev.x, ev.y)
        self.ent["x"].delete(0, "end"); self.ent["x"].insert(0, f"{x:.1f}")
        self.ent["y"].delete(0, "end"); self.ent["y"].insert(0, f"{y:.1f}")
        self.draw()

    # ------------------------------------------------------------- utilities
    def feed(self) -> float:
        try:
            return max(0.5, min(FEED_MAX, float(self.ent["feed"].get())))
        except ValueError:
            return 40.0

    def entered(self) -> list[float] | None:
        try:
            return [float(self.ent[k].get()) for k in "xyz"]
        except ValueError:
            return None

    @staticmethod
    def in_bounds(p) -> bool:
        return abs(p[0]) <= LIM_XY and abs(p[1]) <= LIM_XY and LIM_Z_MIN <= p[2] <= LIM_Z_MAX

    def to_px(self, x: float, y: float) -> tuple[float, float]:
        s = 380 / (2 * PULLEY_XY * 1.15)
        return 190 + x * s, 190 - y * s

    def from_px(self, px: float, py: float) -> tuple[float, float]:
        s = 380 / (2 * PULLEY_XY * 1.15)
        return (px - 190) / s, (190 - py) / s

    def _refresh_enabled(self) -> None:
        live = self.link.open
        homed = self.status.state in ("IDLE", "MOVING")
        full = self.axis_mask == 0xF
        cart = live and homed and full
        for b in self.jog_btns:
            b.state(["!disabled"] if cart else ["disabled"])
        self.btn_go.state(["!disabled"] if cart else ["disabled"])
        self.btn_home.state(["!disabled"] if (live and full) else ["disabled"])
        for b in (self.bu_minus, self.bu_plus):
            b.state(["!disabled"] if live else ["disabled"])
        self.btn_clear.state(["!disabled"] if live else ["disabled"])

    def _sync_axis_choices(self) -> None:
        """Only offer axes the board will actually drive. Picking a disabled
        one just earns an ERR, which is noise, not information."""
        live = [i + 1 for i in range(4) if self.axis_mask >> i & 1]
        self.bu_axis["values"] = live or [1]
        if int(self.bu_axis.get() or 0) not in live and live:
            self.bu_axis.set(live[0])

    def _show_banner(self) -> None:
        """A partly-wired machine must not look like a working one."""
        if self.axis_mask == 0xF:
            self.banner.pack_forget()
            return
        live = [str(i + 1) for i in range(4) if self.axis_mask >> i & 1] or ["none"]
        self.banner.config(
            text=f"BRING-UP — only axis {", ".join(live)} active. "
                 f"Home/jog/Go move all four cables in the model, so the position "
                 f"readout is fiction. Use the bring-up panel.")
        self.banner.pack(fill="x", before=self.log, padx=10, pady=(0, 6))

    def _log(self, kind: str, text: str) -> None:
        tag = {"tx": "> ", "rx": "< ", "err": "! ", "--": "  "}.get(kind, "  ")
        self.log.insert("end", tag + text + "\n")
        self.log.see("end")
        if int(self.log.index("end-1c").split(".")[0]) > 400:
            self.log.delete("1.0", "100.0")

    # ------------------------------------------------------------- main loop
    def _poll(self) -> None:
        for kind, line in self.link.drain():
            if kind == "rx":
                st = Status.parse(line)
                if st:
                    self.status = st
                    continue                    # telemetry: don't spam the log
                if line.startswith("OK LIM"):
                    f = line.split()
                    if len(f) >= 8:
                        self.axis_mask = int(f[7])
                        self._show_banner()
                        self._sync_axis_choices()
            self._log(kind, line)
        if self.link.open and self.status.stamp and \
                (self.status.state == "OFFLINE"):
            pass
        self.draw()
        self._refresh_enabled()
        self.after(50, self._poll)

    def draw(self) -> None:
        c, s = self.canvas, self.status
        c.delete("all")
        # work area and pulleys
        x0, y0 = self.to_px(-LIM_XY, LIM_XY)
        x1, y1 = self.to_px(LIM_XY, -LIM_XY)
        c.create_rectangle(x0, y0, x1, y1, outline=C["grid"], dash=(3, 3))
        c.create_text((x0 + x1) / 2, y0 - 10, text="work area", fill=C["label"], font=("TkDefaultFont", 8))
        for sx in (-1, 1):
            for sy in (-1, 1):
                px, py = self.to_px(sx * PULLEY_XY, sy * PULLEY_XY)
                c.create_oval(px - 5, py - 5, px + 5, py + 5, fill=C["pulley"], outline="")
        # cables and platform
        live = s.state in ("IDLE", "MOVING", "ESTOP")
        if live:
            cx, cy = self.to_px(s.pose[0], s.pose[1])
            for sx in (-1, 1):
                for sy in (-1, 1):
                    px, py = self.to_px(sx * PULLEY_XY, sy * PULLEY_XY)
                    c.create_line(px, py, cx, cy, fill=C["cable"], width=1)
            col = STATE_COLOUR.get(s.state, FG)
            c.create_rectangle(cx - 9, cy - 5, cx + 9, cy + 5, fill=col, outline="")
        # target ghost
        t = self.entered()
        if t and self.in_bounds(t):
            tx, ty = self.to_px(t[0], t[1])
            c.create_oval(tx - 7, ty - 7, tx + 7, ty + 7, outline=ACCENT, dash=(2, 2))
            c.create_line(tx - 10, ty, tx + 10, ty, fill=ACCENT)
            c.create_line(tx, ty - 10, tx, ty + 10, fill=ACCENT)
            self.lbl_tgt.config(text=f"target ({t[0]:g}, {t[1]:g}, {t[2]:g}) — in bounds", fg=DIM)
        elif t:
            self.lbl_tgt.config(text=f"target ({t[0]:g}, {t[1]:g}, {t[2]:g}) — OUT OF BOUNDS", fg=BAD)

        self.lbl_state.config(text=s.state, fg=STATE_COLOUR.get(s.state, FG))
        if live:
            self.lbl_pose.config(text=f"x {s.pose[0]:8.2f}   y {s.pose[1]:8.2f}   z {s.pose[2]:8.2f}  mm")
            self.lbl_len.config(text="cables  " + "  ".join(f"{v:7.1f}" for v in s.lengths) +
                                "\nsteps   " + "  ".join(f"{v:7d}" for v in s.steps))
        else:
            self.lbl_pose.config(text="—")
            self.lbl_len.config(text="not homed" if s.state == "NOHOME" else "")

    def quit_app(self) -> None:
        if self.link.open:
            try:
                self.link.send("STOP")
            except Exception:
                pass
            self.link.disconnect()
        self.destroy()


if __name__ == "__main__":
    App().mainloop()
