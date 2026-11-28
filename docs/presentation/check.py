"""Report any slide whose content does not fit. LaTeX wraps log lines at ~79
characters, so the log has to be unwrapped before the warnings can be matched:
without that, the big overflows hide and only the short ones are seen."""
import re
import sys

log = open("final.log", errors="ignore").read()
flat = re.sub(r"\s+", " ", log)                      # undo the log's hard wrapping
tex = open("final.tex").read().split("\n")

seen, rows = set(), []
for m in re.finditer(r"Overfull \\(vbox|hbox) \(([0-9.]+)pt too (?:high|wide)\)"
                     r"(?: in paragraph at lines| detected at line) (\d+)", flat):
    kind, amt, ln = m.group(1), float(m.group(2)), int(m.group(3))
    if amt < 3 or (kind, ln) in seen:
        continue
    seen.add((kind, ln))
    title = "?"
    for i in range(min(ln, len(tex)) - 1, -1, -1):
        mm = re.match(r"\\begin\{frame\}(?:\[[^\]]*\])?\{(.+?)\}", tex[i])
        if mm:
            title = mm.group(1)
            break
    rows.append((amt, kind, ln, title))

for amt, kind, ln, title in sorted(rows, reverse=True):
    what = "too tall" if kind == "vbox" else "too wide"
    print(f"  {what} by {amt:5.0f}pt  final.tex:{ln:<5d} {title[:52]}")
print(f"docs/presentation/final.pdf" + (" ok" if not rows else
      f" -- {len(rows)} slide(s) need fixing"))
sys.exit(0)
