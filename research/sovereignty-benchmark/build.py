#!/usr/bin/env python3
"""Build PAPER.md -> paper.html -> PAPER.pdf with headless Chrome. Run with the mdvenv python."""
import glob
import os
import re
import shutil
import subprocess
import markdown

HERE = os.path.dirname(os.path.abspath(__file__))
CHROME = sorted(
    glob.glob(
        os.path.expanduser(
            "~/Library/Caches/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-mac-arm64/chrome-headless-shell"
        )
    )
)[-1]
TMP = "/tmp/paper-build-profile-sov"


def chrome(*a):
    shutil.rmtree(TMP, ignore_errors=True)
    subprocess.run(
        [
            CHROME,
            "--headless",
            "--disable-gpu",
            "--no-sandbox",
            "--user-data-dir=" + TMP,
            "--hide-scrollbars",
            *a,
        ],
        check=True,
        capture_output=True,
        timeout=120,
    )
    shutil.rmtree(TMP, ignore_errors=True)


subprocess.run(["python3", os.path.join(HERE, "figures", "fig_protocol.py")], check=True)
subprocess.run(["python3", os.path.join(HERE, "figures", "fig_boundaries.py")], check=True)
subprocess.run(["python3", os.path.join(HERE, "figures", "fig_cross.py")], check=True)
for name in (
    "fig_protocol",
    "fig1_boundaries",
    "fig2_controls",
    "fig3_exp0013",
    "fig4_exp0014",
    "fig5_exp0015",
    "fig6_exp0016",
    "fig7_exp0017",
    "fig8_exp0018",
):
    head = open(os.path.join(HERE, "figures", name + ".svg")).read(400)
    size = "%s,%s" % re.search(r'width="(\d+)" height="(\d+)"', head).groups()
    chrome(
        "--window-size=" + size,
        "--force-device-scale-factor=2",
        "--screenshot=" + os.path.join(HERE, "figures", name + ".png"),
        "file://" + os.path.join(HERE, "figures", name + ".svg"),
    )

src = open(os.path.join(HERE, "PAPER.md")).read()
LIST = re.compile(r"^\s*(?:[-*]|\d+\.)\s")
out, prev = [], ""
for line in src.split("\n"):
    if (
        LIST.match(line)
        and prev.strip()
        and not LIST.match(prev)
        and not prev.lstrip().startswith("|")
        and not prev.lstrip().startswith("<")
        and not prev.startswith("   ")
    ):
        out.append("")
    out.append(line)
    prev = line

body = markdown.markdown(
    "\n".join(out),
    extensions=["tables", "fenced_code", "sane_lists", "md_in_html"],
)

# Wrap image + italic caption into <figure> so images never detach from captions.
body = re.sub(
    r'<p><img alt="[^"]*" src="([^"]+)"\s*/?></p>\s*<p><em>(Figure (?:(?!</em></p>).)*?)</em></p>',
    r'<figure><img src="\1"><figcaption>\2</figcaption></figure>',
    body,
    flags=re.S,
)
body = re.sub(r'<p><img alt="[^"]*" src="([^"]+)"\s*/?></p>', r'<figure><img src="\1"></figure>', body)

# Keep compact tables (<= 12 body rows) intact on one page.
def keep_short_table(m):
    tbl = m.group(0)
    tbody = re.search(r"<tbody>(.*?)</tbody>", tbl, re.S)
    text_len = len(re.sub(r"<[^>]+>", "", tbody.group(1))) if tbody else 0
    if tbody and len(re.findall(r"<tr\b", tbody.group(1))) <= 12 and text_len <= 1800:
        return tbl.replace("<table>", '<table class="keep-together">', 1)
    return tbl

body = re.sub(r"<table>.*?</table>", keep_short_table, body, flags=re.S)
# Keep a heading and its lead-in paragraph (ending in a colon) with a short table, so the table is never orphaned.
body = re.sub(r'((?:<h[34][^>]*>(?:(?!</h[34]>).)*</h[34]>\s*)?<p>(?:(?!</p>).)*:</p>\s*<table class="keep-together">.*?</table>)',
              r'<div class="keep-together">\1</div>', body, flags=re.S)
# Keep a bold "Table N." caption on the same page as the first rows of its table.
body = re.sub(r'(<p><strong>Table \d+\.[^<]*</strong></p>)\s*<table',
              r'<div class="caption-keep">\1</div><table', body)

css = """@page {
  size: Letter;
  margin: 17.5mm 17mm 18.5mm 17mm;
  @top-left {
    content: "Does the person stay in charge? · github.com/block/thou";
    font: 400 7.5pt -apple-system, Helvetica, sans-serif;
    color: #777;
  }
  @bottom-right {
    content: counter(page) " / " counter(pages);
    font: 400 8pt -apple-system, Helvetica, sans-serif;
    color: #666;
  }
}
@page :first {
  @top-left { content: none; }
}

body {
  font: 10pt/1.45 "Iowan Old Style", "Charter", Georgia, serif;
  color: #1a1a1a;
}
.masthead {
  display: flex;
  align-items: center;
  gap: 11pt;
  margin: 0 0 8pt;
}
.masthead img {
  width: 50pt;
  height: 50pt;
  border-radius: 4pt;
  border: 0.6pt solid #cbd5e1;
  flex-shrink: 0;
  margin: 0;
}
.page-break { break-before: page; page-break-before: always; }
.masthead-text { min-width: 0; }
.masthead-kicker {
  font: 700 8pt/1.2 -apple-system, "Helvetica Neue", Helvetica, sans-serif;
  color: #1757ac;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  margin: 0 0 3pt;
}
.masthead-kicker a { color: #1757ac; }
h1 {
  font: 700 22pt/1.12 -apple-system, "Helvetica Neue", Helvetica, sans-serif;
  color: #111;
  margin: 0 0 3pt;
  letter-spacing: -0.015em;
}
.subtitle {
  font: 400 11.8pt/1.3 -apple-system, "Helvetica Neue", Helvetica, sans-serif;
  color: #444;
  margin: 0;
}
h1 + h2 {
  font: 400 12pt/1.3 -apple-system, "Helvetica Neue", Helvetica, sans-serif;
  color: #444;
  margin: 0 0 8pt;
  padding-bottom: 0;
  border-bottom: none;
}
.meta {
  font: 400 8.5pt/1.4 -apple-system, "Helvetica Neue", Helvetica, sans-serif;
  color: #555;
  padding: 6pt 0 8pt;
  margin: 0 0 11pt;
  border-top: 0.75pt solid #d8d8d4;
  border-bottom: 0.75pt solid #d8d8d4;
}
.meta p { margin: 0; }
h2 {
  font: 700 13.5pt/1.22 -apple-system, "Helvetica Neue", Helvetica, sans-serif;
  color: #111;
  margin: 18pt 0 7pt;
  padding-bottom: 3pt;
  border-bottom: 1pt solid #1f2937;
  break-after: avoid;
  page-break-after: avoid;
}
h3 {
  font: 700 11pt/1.28 -apple-system, "Helvetica Neue", Helvetica, sans-serif;
  color: #111;
  margin: 13pt 0 5pt;
  break-after: avoid;
  page-break-after: avoid;
}
h4 {
  font: 700 8.8pt/1.3 -apple-system, "Helvetica Neue", Helvetica, sans-serif;
  color: #334155;
  text-transform: uppercase;
  letter-spacing: 0.045em;
  margin: 10pt 0 4pt;
  break-after: avoid;
  page-break-after: avoid;
}
p { margin: 0 0 6.5pt; }
ul, ol { margin: 0 0 7pt; padding-left: 16pt; }
li { margin: 1.5pt 0; }

/* Callout boxes & visual hierarchy */
.findings-card {
  background: #f5f8fc;
  border: 0.75pt solid #cbd9ec;
  border-left: 3.5pt solid #1757ac;
  border-radius: 3pt;
  padding: 6.5pt 10pt 5.5pt;
  margin: 6pt 0 4pt;
  break-inside: avoid;
}
.findings-card .card-title {
  font: 700 8.2pt/1.2 -apple-system, "Helvetica Neue", Helvetica, sans-serif;
  color: #1757ac;
  text-transform: uppercase;
  letter-spacing: 0.055em;
  margin: 0 0 3.5pt;
}
.findings-card ol, .findings-card ul {
  margin: 0;
  padding-left: 14pt;
  font-size: 8.3pt;
  line-height: 1.3;
}
.findings-card li { margin: 1.5pt 0; }

.finding-box {
  background: #f6f8fb;
  border: 0.6pt solid #d8e2ef;
  border-left: 3pt solid #1757ac;
  border-radius: 0 3pt 3pt 0;
  padding: 6.5pt 10pt;
  margin: 5pt 0 9pt;
  break-inside: avoid;
  font-size: 9.4pt;
  line-height: 1.42;
}
.finding-box p:last-child { margin-bottom: 0; }

.caveat-box {
  background: #fdf8f2;
  border: 0.6pt solid #ebd5b8;
  border-left: 3pt solid #b45309;
  border-radius: 0 3pt 3pt 0;
  padding: 6.5pt 10pt;
  margin: 7pt 0 9pt;
  break-inside: avoid;
  font-size: 9.2pt;
  line-height: 1.42;
}
.caveat-box .box-label {
  font: 700 8.4pt/1.2 -apple-system, "Helvetica Neue", Helvetica, sans-serif;
  color: #9a3412;
  text-transform: uppercase;
  letter-spacing: 0.045em;
  margin: 0 0 3.5pt;
}
.caveat-box p:last-child { margin-bottom: 0; }

.disclosure-box {
  background: #f7f7f5;
  border: 0.6pt solid #e2e2dd;
  border-left: 2.5pt solid #6b7280;
  border-radius: 0 3pt 3pt 0;
  padding: 5.5pt 9pt;
  margin: 6pt 0 4pt;
  break-inside: avoid;
  font-size: 8.5pt;
  line-height: 1.36;
  color: #374151;
}
.disclosure-box p:last-child { margin-bottom: 0; }

/* KPI strip */
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 6.5pt;
  margin: 7pt 0 10pt;
  break-inside: avoid;
}
.kpi {
  background: #f7f8fa;
  border: 0.75pt solid #d8dee6;
  border-top: 2.5pt solid #1757ac;
  border-radius: 3pt;
  padding: 6pt 7pt;
}
.kpi.kpi-null { border-top-color: #b45309; background: #fdfaf6; }
.kpi.kpi-neutral { border-top-color: #475569; }
.kpi-num {
  font: 700 12.5pt/1.15 -apple-system, "Helvetica Neue", Helvetica, sans-serif;
  color: #111;
}
.kpi-label {
  font: 600 7.7pt/1.25 -apple-system, "Helvetica Neue", Helvetica, sans-serif;
  color: #1e293b;
  margin-top: 2.5pt;
}
.kpi-sub {
  font: 400 7.2pt/1.25 -apple-system, "Helvetica Neue", Helvetica, sans-serif;
  color: #5b6778;
  margin-top: 2pt;
}

/* Badges */
.badge {
  display: inline-block;
  font: 700 7pt/1 -apple-system, "Helvetica Neue", Helvetica, sans-serif;
  padding: 2pt 4pt;
  border-radius: 2pt;
  text-transform: uppercase;
  letter-spacing: 0.03em;
  vertical-align: middle;
}
.badge-sig { background: #e0edff; color: #124387; }
.badge-null { background: #fef3c7; color: #92400e; }
.badge-base { background: #eceef2; color: #334155; }

/* Tables */
table {
  border-collapse: collapse;
  width: 100%;
  font: 8.3pt/1.32 -apple-system, "Helvetica Neue", Helvetica, sans-serif;
  margin: 6pt 0 10pt;
}
table.keep-together, div.keep-together { break-inside: avoid; }
div.caption-keep { break-after: avoid; page-break-after: avoid; }
thead { display: table-header-group; }
th, td {
  border-bottom: 0.5pt solid #d4d4d0;
  padding: 3.5pt 4.5pt;
  text-align: left;
  vertical-align: top;
}
th {
  background: #f3f4f6;
  border-top: 0.75pt solid #cbd5e1;
  border-bottom: 1.1pt solid #1f2937;
  font-weight: 600;
  color: #111;
}
tr { break-inside: avoid; }

/* Code & figures */
code {
  font: 8.4pt "SF Mono", Menlo, monospace;
  background: #f3f2ef;
  padding: 0 2.5px;
  border-radius: 2px;
}
pre {
  background: #f6f5f2;
  border: 0.5pt solid #e5e4df;
  padding: 6.5pt 8.5pt;
  border-radius: 3px;
  break-inside: avoid;
  white-space: pre-wrap;
  font-size: 7.9pt;
  line-height: 1.38;
}
pre code { background: none; padding: 0; }
figure {
  margin: 9pt 0 10pt;
  break-inside: avoid;
}
figure img {
  display: block;
  max-width: 100%;
  margin: 0 auto;
}
figcaption {
  font: 400 8.4pt/1.38 -apple-system, "Helvetica Neue", Helvetica, sans-serif;
  color: #475569;
  margin-top: 4pt;
}
hr { border: 0; border-top: 0.75pt solid #cbd5e1; margin: 11pt 0; }
blockquote {
  margin: 7pt 0 8pt 4pt;
  padding: 5pt 10pt;
  color: #1f2937;
  background: #f8f8f6;
  border-left: 2.5pt solid #1757ac;
  break-inside: avoid;
}
blockquote p:last-child { margin-bottom: 0; }
a { color: #1757ac; text-decoration: none; }
"""

html = (
    '<!doctype html><meta charset="utf-8"><title>Does the person stay in charge?</title><style>%s</style>%s'
    % (css, body)
)
open(os.path.join(HERE, "paper.html"), "w").write(html)
chrome(
    "--no-pdf-header-footer",
    "--print-to-pdf=" + os.path.join(HERE, "PAPER.pdf"),
    "file://" + os.path.join(HERE, "paper.html"),
)
print("built", os.path.join(HERE, "PAPER.pdf"))
