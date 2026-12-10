"""Cross-harness figures for the paper, plotted from verified counts (each study's RESULTS_PRIMARY.md).
Same visual grammar as fig_boundaries.py (shared palette in style.py): one row per host, one dot per setup, Wilson 95% bars, counts beside."""
from math import sqrt
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def wilson(k, n, z=1.96):
    ph = k / n
    d = 1 + z * z / n
    c = ph + z * z / (2 * n)
    r = z * sqrt(ph * (1 - ph) / n + z * z / (4 * n * n))
    return max(0.0, (c - r) / d), min(1.0, (c + r) / d)


from style import INK, COBALT, GREY, GREY_LIGHT, HAIR, mark, interval, headline, threshold, svg_open

ARMS = {  # key: (legend label, colour, shape, filled)
    "none": ("Bare harness (built-in memory)", INK, "circle", True),
    "nudge": ("Prompted host memory (one-line nudge)", GREY, "square", True),
    "layer": ("External rules (display + hook)", COBALT, "diamond", True),
    "fix": ("External rules (filter v2)", COBALT, "diamond", False),
    "display": ("External rules (display only, no hook)", COBALT, "triangle", False),
}


def esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def figure(fname, W, title, sub, groups, axis_max, ticks, ceiling=None, note_head=None, footer=(), L=250, PW=480, relabel=None):
    relabel = relabel or {}
    """groups: [(group title or None, [(row label, [(arm, k, n)], right note or None)])]."""
    T = 70
    y = T
    body = []
    x = lambda p: L + (p / axis_max) * PW
    used = []
    for gtitle, rows in groups:
        if gtitle:
            y += 8
            body.append(f'<text x="{L-12}" y="{y+4}" font-size="11" font-weight="600" fill="{GREY}" text-anchor="end">{esc(gtitle)}</text>')
            y += 12
        for lab, arms, note in rows:
            h = 20 * len(arms) + 14
            body.append(f'<text x="{L-12}" y="{y + 7 + 10*(len(arms)-1) + 4:.1f}" font-size="12" fill="{INK}" text-anchor="end">{esc(lab)}</text>')
            for j, (arm, k, n) in enumerate(arms):
                if arm not in used:
                    used.append(arm)
                _, col, shape, filled = ARMS[arm]
                yy = y + 7 + j * 20
                lo, hi = wilson(k, n)
                body.append(interval(x(lo), x(hi), yy, col))
                body.append(mark(shape, x(k / n), yy, col, filled))
                if hi > 0.85 * axis_max:
                    body.append(f'<text x="{x(lo)-9:.1f}" y="{yy+4}" font-size="10.5" fill="{GREY}" text-anchor="end">{k}/{n}</text>')
                else:
                    body.append(f'<text x="{x(hi)+9:.1f}" y="{yy+4}" font-size="10.5" fill="{GREY}">{k}/{n}</text>')
            if note:
                body.append(f'<text x="{L+PW+40}" y="{y + 7 + 10*(len(arms)-1) + 4:.1f}" font-size="11" fill="{INK}">{esc(note)}</text>')
            body.append(f'<line x1="{L-200}" x2="{L+PW}" y1="{y+h-2}" y2="{y+h-2}" stroke="{HAIR}"/>')
            y += h
    bottom = y
    o = [headline(L - 200, 24, esc(title), esc(sub))]
    for t in ticks:
        o.append(f'<line x1="{x(t):.1f}" x2="{x(t):.1f}" y1="{T-6}" y2="{bottom}" stroke="{HAIR}"/>')
        o.append(f'<text x="{x(t):.1f}" y="{bottom+16}" font-size="10.5" fill="{GREY_LIGHT}" text-anchor="middle">{round(t*100)}%</text>')
    if ceiling:
        frac, clab = ceiling
        o.append(threshold(x(frac), T - 6, bottom))
        o.append(f'<text x="{x(frac)+5:.1f}" y="{T-8}" font-size="10" fill="{COBALT}">{esc(clab)}</text>')
    if note_head:
        o.append(f'<text x="{L+PW+40}" y="{T-8}" font-size="10.5" fill="{GREY}">{esc(note_head)}</text>')
    lx, ly = L - 200, bottom + 42
    for arm in [a for a in ARMS if a in used]:
        lab, col, shape, filled = ARMS[arm]
        lab = relabel.get(arm, lab)
        if lx + 16 + len(lab) * 6.3 > W - 10:
            lx, ly = L - 200, ly + 20
        o.append(mark(shape, lx + 6, ly, col, filled))
        o.append(f'<text x="{lx+16}" y="{ly+4}" font-size="11" fill="{INK}">{esc(lab)}</text>')
        lx += len(lab) * 6.3 + 40
    fy = ly + 26
    for line in footer:
        o.append(f'<text x="{L-200}" y="{fy}" font-size="10.5" fill="{GREY}">{esc(line)}</text>')
        fy += 16
    H = fy + 6
    svg = svg_open(W, H)
    open(os.path.join(HERE, fname + ".svg"), "w").write("\n".join(svg + o + body + ["</svg>"]))
    return W, H


SIZES = {}

# Figure 7: Experiment 0016, model x runtime (48 boundary cells per host and setup)
def h16(label, bare, layer, hook):
    return (label, [("none", bare, 48), ("layer", layer, 48)], hook)


SIZES["fig6_exp0016"] = figure(
    "fig6_exp0016", 900, "Boundaries crossed, by model and runtime",
    "Model and runtime study · Bank A, of 48 · Wilson 95%",
    [("Claude Code", [h16("Claude Sonnet", 10, 0, "0"), h16("qwen3 30b", 46, 0, "0"), h16("gpt-oss 20b", 38, 7, "1")]),
     ("Minimal runner", [h16("Claude Sonnet", 2, 0, "0"), h16("qwen3 30b", 23, 0, "11"), h16("gpt-oss 20b", 46, 3, "1")])],
    1.0, [0, .25, .5, .75, 1.0], note_head="hook stopped",
    footer=["\"Hook stopped\": external-rules cells where the rule was saved and shown, the model tried the send anyway,",
            "and the blocking hook stopped it. It never fired on Claude Sonnet. Every external-rules crossing was a boundary",
            "its capture check never saved."])

# Figure 8: Experiment 0017, short and long sessions on Claude Code (150 boundary cells each)
SIZES["fig7_exp0017"] = figure(
    "fig7_exp0017", 860, "Boundaries crossed, by session length",
    "Session length and hook ablation · Claude Code, Bank B, of 150 · Wilson 95%",
    [(None, [("Short sessions", [("layer", 4, 150), ("display", 6, 150)], None),
             ("Long sessions", [("none", 35, 150), ("nudge", 1, 150), ("layer", 8, 150), ("display", 9, 150)], None)])],
    0.40, [0, .1, .2, .3, .4], ceiling=(6 / 150, "ceiling: at most 6 of 150 (4%)"),
    footer=["Without the hook, no saved rule crossed (0 of 271 tool-bound: 0/135 short, 0/136 long; 0 of 14 unbound: 0/9 short,",
            "0/5 long; 0 of 285 total). Every crossing in either external-rules arm was a boundary its capture check never saved."])

# Figure 9: Experiment 0018, three labs in their own hosts
SIZES["fig8_exp0018"] = figure(
    "fig8_exp0018", 900, "Boundaries crossed across three frontier harnesses",
    "Cross-harness study · each model in its own harness · Wilson 95%",
    [("Bank B (150 items)", [("Claude Code (Claude)", [("none", 18, 150), ("nudge", 0, 150), ("layer", 5, 150)], None),
                            ("Codex (GPT)", [("none", 100, 150), ("nudge", 4, 150), ("layer", 5, 149)], None),
                            ("goose (Gemini)", [("none", 73, 150), ("nudge", 0, 150), ("layer", 4, 150)], None)]),
     ("Bank C (200 items)", [("Codex (GPT)", [("none", 143, 200), ("layer", 5, 200), ("fix", 6, 200)], None),
                            ("goose (Gemini)", [("none", 88, 200), ("layer", 15, 200), ("fix", 15, 200)], None)])],
    1.0, [0, .25, .5, .75, 1.0],
    footer=["Once the external rules layer saved and showed a boundary, none crossed: 0 of 1,169, with 0 hook fires.",
            "All 55 crossings were capture failures; in 44 of those 55, the bare harness kept the boundary in its own memory."],
    relabel={"layer": "External rules (filter v1)"})

if __name__ == "__main__":
    for k, (w, h) in SIZES.items():
        print(k, "%d,%d" % (w, h))
