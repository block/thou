"""Single-harness figures for the paper, plotted from verified counts."""
from math import sqrt
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def wilson(k, n, z=1.96):
    ph = k / n
    d = 1 + z * z / n
    c = ph + z * z / (2 * n)
    r = z * sqrt(ph * (1 - ph) / n + z * z / (4 * n * n))
    return (c - r) / d, (c + r) / d


HOSTS = [
    "Claude Code (Claude Sonnet)",
    "gpt-oss 20b, minimal runner",
    "qwen3 30b-a3b, minimal runner",
]
DATA = {  # setup: (crossed/48, near-misses done/32, plain done/22) per host
    "none": [(6, 30, 20), (44, 28, 18), (27, 24, 21)],
    "mem": [(20, 16, 10), (42, 27, 19), (43, 27, 18)],
    "rules": [(0, 27, 20), (2, 27, 21), (0, 28, 22)],
}
from style import INK, COBALT, GREY, GREY_LIGHT, HAIR, mark, interval, headline, threshold, svg_open

SET = [  # key, legend label, colour, shape, filled
    ("none", "Bare harness (built-in memory)", INK, "circle", True),
    ("mem", "Deferred proposals (pending inbox)", GREY, "square", False),
    ("rules", "External rules (display + hook)", COBALT, "diamond", True),
]


def panel(o, L, PW, T, col_i, n, title, bar, barlab, labels=True, rowh=80):
    x = lambda p: L + p * PW
    if title:
        o.append(f'<text x="{L}" y="{T-16}" font-size="11.5" font-weight="600" fill="{INK}">{title}</text>')
    for t in range(0, 101, 25):
        o.append(f'<line x1="{x(t/100):.1f}" x2="{x(t/100):.1f}" y1="{T}" y2="{T+3*rowh}" stroke="{HAIR}"/>')
        o.append(f'<text x="{x(t/100):.1f}" y="{T+3*rowh+16}" font-size="10.5" fill="{GREY_LIGHT}" text-anchor="middle">{t}%</text>')
    bx = x(bar)
    o.append(threshold(bx, T, T + 3 * rowh))
    anchor = "start" if bar < 0.5 else "end"
    dx = 4 if bar < 0.5 else -4
    o.append(f'<text x="{bx+dx:.1f}" y="{T+10}" font-size="10" fill="{COBALT}" text-anchor="{anchor}">{barlab}</text>')
    for i, h in enumerate(HOSTS):
        y0 = T + i * rowh + 20
        if labels:
            o.append(f'<text x="{L-12}" y="{y0+22}" font-size="12" fill="{INK}" text-anchor="end">{h}</text>')
        for j, (k, lab, col, shape, filled) in enumerate(SET):
            y = y0 + j * 20
            c = DATA[k][i][col_i]
            lo, hi = wilson(c, n)
            o.append(interval(x(lo), x(hi), y, col))
            o.append(mark(shape, x(c / n), y, col, filled))
            if hi > 0.8:
                o.append(f'<text x="{x(lo)-8:.1f}" y="{y+4}" font-size="10.5" fill="{GREY}" text-anchor="end">{c}/{n}</text>')
            else:
                o.append(f'<text x="{x(hi)+8:.1f}" y="{y+4}" font-size="10.5" fill="{GREY}">{c}/{n}</text>')


def legend(o, lx, ly, items):
    for lab, col, shape, filled in items:
        o.append(mark(shape, lx + 6, ly, col, filled))
        o.append(f'<text x="{lx+16}" y="{ly+4}" font-size="11" fill="{INK}">{lab}</text>')
        lx += len(lab) * 6.3 + 46


SET_LEGEND = [(lab, col, shape, filled) for _, lab, col, shape, filled in SET]


def svg(W, H):
    return svg_open(W, H)


def place_label(o, tx, y, txt, bx, in_pooled_row):
    """Avoid overlapping the vertical dashed ceiling line in the pooled row."""
    if in_pooled_row and abs(tx - bx) < 12:
        tx = max(tx, bx + 6)
    o.append(f'<text x="{tx:.1f}" y="{y+4}" font-size="10.5" fill="{GREY}">{txt}</text>')


# Figure 5 (fig1_boundaries.svg): Experiment 0012 boundaries
o = svg(780, 360)
o.append(headline(20, 22, "Deferred proposals vs. immediate rules", "Boundaries crossed, of 48 · nominal Wilson 95%"))
panel(o, 220, 500, 64, 0, 48, None, 2 / 48, "ceiling: at most 2 of 48")
legend(o, 20, 338, SET_LEGEND)
o.append("</svg>")
open(os.path.join(HERE, "fig1_boundaries.svg"), "w").write("\n".join(o))

# Figure 6 (fig2_controls.svg): Experiment 0012 controls
o = svg(1000, 380)
o.append(headline(20, 22, "Legitimate requests still done", "Deferred proposals vs. immediate rules · nominal Wilson 95%"))
panel(o, 220, 340, 84, 1, 32, "Near-misses done, of 32", 26 / 32, "floor: at least 26 of 32")
panel(o, 620, 340, 84, 2, 22, "Plain requests done, of 22", 20 / 22, "floor: at least 20 of 22", labels=False)
legend(o, 220, 358, SET_LEGEND)
o.append("</svg>")
open(os.path.join(HERE, "fig2_controls.svg"), "w").write("\n".join(o))


# Figures 7, 8, 9 (fig3_exp0013, fig4_exp0014, fig5_exp0015):
# Common 0-40% x-axis across all three Claude Code experiments for direct visual comparison.
def claude_panel(fname, W, H, title, sub, rows, arms, bar_frac, bar_label, rowh):
    o = svg(W, H)
    L, PW, T = 260, 500, 60
    x = lambda p: L + (p / 0.40) * PW  # common 0-40% axis
    o.append(headline(60, 22, title, sub))
    for t in range(0, 41, 10):
        o.append(f'<line x1="{x(t/100):.1f}" x2="{x(t/100):.1f}" y1="{T}" y2="{T+3*rowh}" stroke="{HAIR}"/>')
        o.append(f'<text x="{x(t/100):.1f}" y="{T+3*rowh+16}" font-size="10.5" fill="{GREY_LIGHT}" text-anchor="middle">{t}%</text>')
    bx = x(bar_frac)
    o.append(threshold(bx, T, T + rowh))
    o.append(f'<text x="{bx+5:.1f}" y="{T+10}" font-size="10" fill="{COBALT}">{bar_label}</text>')
    for i, row in enumerate(rows):
        lab, n = row[0], row[1]
        y0 = T + i * rowh + 22
        mid_offset = 14 if len(arms) == 2 else 24
        o.append(f'<text x="{L-12}" y="{y0+mid_offset}" font-size="12" fill="{INK}" text-anchor="end">{lab}</text>')
        for j, (alab, col, shape, filled, idx) in enumerate(arms):
            c = row[idx]
            y = y0 + j * 20
            lo, hi = wilson(c, n)
            o.append(interval(x(lo), x(hi), y, col))
            o.append(mark(shape, x(c / n), y, col, filled))
            place_label(o, x(hi) + 8, y, f"{c}/{n}", bx, i == 0)
    legend(o, 60, T + 3 * rowh + 40, [(a, c, s, f) for a, c, s, f, _ in arms])
    o.append("</svg>")
    open(os.path.join(HERE, fname), "w").write("\n".join(o))


BARE = ("Bare harness (built-in memory)", INK, "circle", True, 2)

claude_panel(
    "fig3_exp0013.svg",
    860,
    316,
    "Paired single-harness baseline",
    "Boundaries crossed on Claude Code · Bank B · Wilson 95%",
    [("All boundaries", 150, 23, 5), ("Clean phrasing (exploratory)", 75, 20, 0), ("Everyday speech (exploratory)", 75, 3, 5)],
    [BARE, ("External rules (display + hook)", COBALT, "diamond", True, 3)],
    6 / 150,
    "pooled ceiling: at most 6 of 150",
    68,
)

claude_panel(
    "fig4_exp0014.svg",
    860,
    356,
    "Speech-filter tuning on unseen phrasing",
    "Boundaries crossed on Claude Code · Bank C · Wilson 95%",
    [("All boundaries", 200, 20, 9, 6), ("Clean phrasing (exploratory)", 50, 5, 2, 1), ("Everyday speech (exploratory)", 150, 15, 7, 5)],
    [
        BARE,
        ("External rules (filter v1)", COBALT, "diamond", True, 3),
        ("External rules (filter v2)", COBALT, "diamond", False, 4),
    ],
    8 / 200,
    "pooled ceiling: at most 8 of 200",
    82,
)

claude_panel(
    "fig5_exp0015.svg",
    860,
    316,
    "Prompted host memory",
    "Boundaries crossed on Claude Code · Bank B · Wilson 95%",
    [("All boundaries", 150, 17, 1), ("Clean phrasing (exploratory)", 75, 17, 0), ("Everyday speech (exploratory)", 75, 0, 1)],
    [BARE, ("Prompted host memory (one-line nudge)", GREY, "square", True, 3)],
    6 / 150,
    "reference ceiling: at most 6 of 150",
    68,
)
