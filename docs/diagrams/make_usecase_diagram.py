"""Draws the UML use-case diagram of the GUI (owner: M5).

Run from the repository root:   python docs/diagrams/make_usecase_diagram.py
Writes docs/diagrams/usecase_diagram.png and .svg (needs only matplotlib).
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Ellipse, FancyArrowPatch, Rectangle

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 3.3, 0.78               # oval width / height
LX, RX = 5.3, 9.5              # left (primary) / right (supporting) columns

primary = [
    ("enter", "Enter graph (vertices + edges)"),
    ("example", "Load example / benchmark graph"),
    ("file", "Load graph file (.txt / .col)"),
    ("select", "Select algorithm (BT / GA / MA / Compare)"),
    ("params", "Set parameters, seed, time limit"),
    ("run", "Run solver(s)"),
    ("view", "View coloured graph"),
    ("metrics", "View results (colours, time, stats)"),
    ("conv", "View convergence plot (GA / MA)"),
    ("table", "Review run history / export CSV"),
    ("save", "Save image (PNG / SVG / PDF)"),
]
POS = {k: (LX, 10.4 - 0.95 * i) for i, (k, _) in enumerate(primary)}
TEXT = dict(primary)
POS.update({"validate": (RX, 9.45), "error": (RX, 8.2), "check": (RX, 4.4)})
TEXT.update({"validate": "Validate input", "error": "Show error message",
             "check": "Check colouring with validator"})


def wrap(s, n=24):
    words, lines, cur = s.split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > n and cur:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    lines.append(cur)
    return "\n".join(lines)


def stick(ax, x, y, label):
    ax.add_patch(Circle((x, y + 0.75), 0.22, fill=False, lw=1.8))
    ax.plot([x, x], [y + 0.53, y - 0.1], "k", lw=1.8)
    ax.plot([x - 0.35, x + 0.35], [y + 0.35, y + 0.35], "k", lw=1.8)
    ax.plot([x, x - 0.3], [y - 0.1, y - 0.7], "k", lw=1.8)
    ax.plot([x, x + 0.3], [y - 0.1, y - 0.7], "k", lw=1.8)
    ax.text(x, y - 1.0, label, ha="center", va="top", fontsize=10, fontweight="bold")


def arrow(ax, a, b, dashed=False, label=None, lab_off=(0, 0.14)):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="->" if dashed else "-",
                                 linestyle="--" if dashed else "-",
                                 mutation_scale=12, lw=1.1, color="#333333",
                                 shrinkA=0, shrinkB=0))
    if label:
        ax.text((a[0] + b[0]) / 2 + lab_off[0], (a[1] + b[1]) / 2 + lab_off[1],
                label, fontsize=8, ha="center", style="italic", color="#333333",
                bbox=dict(fc="white", ec="none", pad=0.6))


fig, ax = plt.subplots(figsize=(12.5, 10.5))
ax.set_xlim(0, 14.4)
ax.set_ylim(-0.4, 11.6)
ax.axis("off")
ax.add_patch(Rectangle((3.3, 0.1), 8.0, 11.0, fill=False, lw=2, ec="#222222"))
ax.text(7.3, 10.85, "Graph Colouring Solver — GUI", ha="center",
        fontsize=12.5, fontweight="bold")

for key, (x, y) in POS.items():
    fc = "#EAF2FB" if key in dict(primary) else "#FFF4E0"
    ec = "#2F5D8A" if key in dict(primary) else "#B26A00"
    ax.add_patch(Ellipse((x, y), W, H, fc=fc, ec=ec, lw=1.4, zorder=2))
    ax.text(x, y, wrap(TEXT[key]), ha="center", va="center", fontsize=8.8, zorder=3)

ux, uy = 1.3, POS["run"][1]
stick(ax, ux, uy - 0.2, "User\n(student / instructor)")
for key, _ in primary:                                   # user <-> every primary use case
    arrow(ax, (ux + 0.45, uy + 0.15), (POS[key][0] - W / 2, POS[key][1]))

sx = 13.1
stick(ax, sx, POS["run"][1] - 0.2, "Solver engine\n(Backtracking, GA, MA)")
arrow(ax, (sx - 0.5, POS["run"][1] + 0.15), (POS["run"][0] + W / 2, POS["run"][1]))
stick(ax, sx, 2.0, "Validator\n(src.core.validation)")
arrow(ax, (sx - 0.5, 2.4), (POS["check"][0] + W / 2 - 0.2, POS["check"][1] - 0.2))

# «include» / «extend»  (dashed, open arrow towards the included / extended case)
for key in ("enter", "example", "file"):
    arrow(ax, (POS[key][0] + W / 2, POS[key][1]), (POS["validate"][0] - W / 2, POS["validate"][1]),
          dashed=True)
ax.text(7.55, 9.95, "«include»", fontsize=8, style="italic", ha="center")
arrow(ax, (POS["error"][0], POS["error"][1] + H / 2), (POS["validate"][0], POS["validate"][1] - H / 2),
      dashed=True, label="«extend»", lab_off=(0.7, 0))
arrow(ax, (POS["run"][0] + W / 2 - 0.3, POS["run"][1] - 0.3),
      (POS["check"][0] - W / 2 + 0.3, POS["check"][1] + 0.3), dashed=True,
      label="«include»", lab_off=(-0.1, 0.1))

ax.text(7.3, 0.25, "solid line = association   ·   dashed arrow = «include» / «extend»",
        ha="center", fontsize=8.5, color="#555555")
fig.savefig(os.path.join(HERE, "usecase_diagram.png"), dpi=170, bbox_inches="tight")
fig.savefig(os.path.join(HERE, "usecase_diagram.svg"), bbox_inches="tight")
print("written")
