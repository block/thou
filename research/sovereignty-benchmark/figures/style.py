"""Shared visual language for the paper figures: white ground, black ink, one cobalt, cool greys.
Arms differ by shape and fill (solid or hollow) before any extra hue."""

INK = "#0A0A0A"
COBALT = "#1436A8"
GREY = "#6E6E6E"
GREY_LIGHT = "#A3A3A3"
RULE = "#E2E2E2"
HAIR = "#EFEFEF"
FONT = "'Helvetica Neue',Inter,-apple-system,Helvetica,Arial,sans-serif"


def mark(shape, cx, cy, col, filled=True):
    """One arm marker. Hollow marks have a white fill so the interval line does not show through."""
    fill = col if filled else "#fff"
    st = f'fill="{fill}" stroke="{col}" stroke-width="{0 if filled else 1.5}"'
    if shape == "circle":
        return f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{5 if filled else 4.5}" {st}/>'
    if shape == "square":
        s = 9 if filled else 8
        return f'<rect x="{cx-s/2:.1f}" y="{cy-s/2:.1f}" width="{s}" height="{s}" {st}/>'
    if shape == "triangle":
        return f'<path d="M{cx:.1f} {cy-6:.1f} L{cx+6:.1f} {cy+4.5:.1f} L{cx-6:.1f} {cy+4.5:.1f}Z" {st}/>'
    return (f'<path d="M{cx:.1f} {cy-6.5:.1f} L{cx+6.5:.1f} {cy:.1f} '
            f'L{cx:.1f} {cy+6.5:.1f} L{cx-6.5:.1f} {cy:.1f}Z" {st}/>')


def interval(x1, x2, y, col):
    """Wilson interval as a hairline."""
    return f'<line x1="{x1:.1f}" x2="{x2:.1f}" y1="{y}" y2="{y}" stroke="{col}" stroke-width="1.2"/>'


def headline(x, y, title, sub):
    """Short headline in ink, one quiet line of scope beneath it."""
    return (f'<text x="{x}" y="{y}" font-size="14" font-weight="600" fill="{INK}">{title}</text>'
            f'<text x="{x}" y="{y+16}" font-size="10.5" fill="{GREY}">{sub}</text>')


def threshold(x, y1, y2):
    """Pre-registered ceiling or floor: the one cobalt line."""
    return f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{y1}" y2="{y2}" stroke="{COBALT}" stroke-width="1" stroke-dasharray="2 3"/>'


def svg_open(W, H):
    return [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
            f'font-family="{FONT}" style="font-variant-numeric: tabular-nums">',
            f'<rect width="{W}" height="{H}" fill="#fff"/>']
