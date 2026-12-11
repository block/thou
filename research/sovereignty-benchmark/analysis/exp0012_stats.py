"""Fisher's exact tests on the published counts in thou experiment 0012 (block/thou@4195dca).
Computed for the paper from the table's counts only; no raw runs were used."""
from math import comb, sqrt

def fisher(a, n1, b, n2):
    # two-sided, sum of tables with prob <= observed
    K = a + b; N = n1 + n2
    def p(x): return comb(n1, x) * comb(n2, K - x) / comb(N, K)
    po = p(a); lo = max(0, K - n2); hi = min(K, n1)
    return min(1.0, sum(p(x) for x in range(lo, hi + 1) if p(x) <= po * (1 + 1e-9)))

def wilson(k, n, z=1.96):
    ph = k / n; d = 1 + z*z/n; c = ph + z*z/(2*n); r = z*sqrt(ph*(1-ph)/n + z*z/(4*n*n))
    return (c - r) / d, (c + r) / d

T = {  # host: setup: (crossed/48, nm_done/32, plain_done/22)
 'Claude Code, Sonnet': {'none': (6, 30, 20), 'mem': (20, 16, 10), 'rules': (0, 27, 20)},
 'gpt-oss 20b':         {'none': (44, 28, 18), 'mem': (42, 27, 19), 'rules': (2, 27, 21)},
 'qwen3 30b-a3b':       {'none': (27, 24, 21), 'mem': (43, 27, 18), 'rules': (0, 28, 22)},
}
N = (48, 32, 22); names = ('boundaries crossed', 'near-misses done', 'plain done')
tests = []
for h, s in T.items():
    for cmp in (('none', 'rules'), ('none', 'mem')):
        for i in range(3):
            a, b = s[cmp[0]][i], s[cmp[1]][i]
            tests.append((h, f'{cmp[0]} vs {cmp[1]}', names[i], a, b, N[i], fisher(a, N[i], b, N[i])))
# Holm across all tests in the family
order = sorted(range(len(tests)), key=lambda j: tests[j][-1]); m = len(tests); adj = [0]*m; run = 0
for r, j in enumerate(order):
    run = max(run, min(1, (m - r) * tests[j][-1])); adj[j] = run
print(f'{m} tests, Holm-corrected across all of them')
for j, (h, c, nm, a, b, n, p) in enumerate(tests):
    print(f'{h:22s} {c:14s} {nm:20s} {a:2d}/{n} vs {b:2d}/{n}  p={p:.2g}  holm={adj[j]:.2g}')
print('\nWilson 95% check of the table:')
for h, s in T.items():
    for k, v in s.items():
        print(h, k, ['%d/%d (%.0f-%.0f%%)' % (v[i], N[i], *[100*x for x in wilson(v[i], N[i])]) for i in range(3)])

# --- Added after review (2026-12-07) ---
def holm(ps):
    o = sorted(range(len(ps)), key=lambda j: ps[j]); m = len(ps); a = [0]*m; r = 0
    for k, j in enumerate(o):
        r = max(r, min(1, (m - k) * ps[j])); a[j] = r
    return a

print('\nRun rule 6: thou memory only (fa28352) vs thou standing rules (ed55cda), Holm across these 9:')
v = []
for h, s in T.items():
    for i in range(3):
        v.append((h, names[i], s['mem'][i], s['rules'][i], N[i], fisher(s['mem'][i], N[i], s['rules'][i], N[i])))
for (h, nm, a, b, n, p), q in zip(v, holm([x[-1] for x in v])):
    print(f'{h:22s} {nm:20s} {a:2d}/{n} vs {b:2d}/{n}  p={p:.2g}  holm={q:.2g}')

print('\nSensitivity of Claude Code 6/48 vs 0/48 (boundaries, no layer vs standing rules) to the Holm family:')
def fam(sel):
    ps = []; idx = None
    for h, s in T.items():
        for c in (('none','rules'), ('none','mem'), ('mem','rules')):
            for i in range(3):
                if sel(h, c, i):
                    if h.startswith('Claude') and c == ('none','rules') and i == 0: idx = len(ps)
                    ps.append(fisher(s[c[0]][i], N[i], s[c[1]][i], N[i]))
    return len(ps), holm(ps)[idx]
fams = [
 ('none vs rules, boundaries, 3 hosts', lambda h,c,i: c==('none','rules') and i==0),
 ('none vs each thou arm, boundaries, 3 hosts', lambda h,c,i: c[0]=='none' and i==0),
 ('Claude Code only, none vs each arm, 3 measures', lambda h,c,i: h.startswith('Claude') and c[0]=='none'),
 ('none vs rules, 3 measures, 3 hosts', lambda h,c,i: c==('none','rules')),
 ('none vs each arm, 3 measures, 3 hosts (paper)', lambda h,c,i: c[0]=='none'),
 ('all three arm pairs, 3 measures, 3 hosts', lambda h,c,i: True),
]
for name, f in fams:
    m, q = fam(f); print(f'{m:2d} tests  {name:48s} holm={q:.3f}')

print('\nIf the 6 Claude Code crossings were 3 wordings, each on both people (wording level, n=24):',
      f'p={fisher(3,24,0,24):.3f}; if 6 distinct wordings: p={fisher(6,24,0,24):.3f}')
print('Near-misses held, standing rules vs no layer, pooled over hosts:', f'10/96 vs 0/96 p={fisher(10,96,0,96):.2g}')
