"""Sanity checks on the finished outputs."""
import collections as C, csv
import numpy as np, engine as E, old_sweeps, parse
ev, pl = E.identity.load(); D = E.build(ev); sq = lambda s: ''.join(c for c in s.lower() if c.isalpha())
R = list(csv.DictReader(open(E.ROOT / 'output/rankings_by_season.csv'))); rk = {(int(r['season']), r['player'], r['division']): float(r['rating']) for r in R if r['category'] == 'Overall'}
byn = {}; dup = set()
for (y, n, d), v in rk.items(): dup.add((y, sq(n), d)) if (y, sq(n), d) in byn else byn.__setitem__((y, sq(n), d), v)
name = {(y, str(i)): f"{p['first']} {p['last']}" for p in pl for i in p['ids'] for y in p['divs']}
rank = lambda v: E.midrank(v)
for y in E.YEARS:
    row = []
    for d in E.DIVS:
        # yardstick: that season's own results, averaged over the events a person entered (full-field seasons only)
        s = C.defaultdict(list)
        for x in D:
            if x.y == y and x.d == d and x.full:
                for p, q in zip(x.pid, E.midrank(x.total) / x.n): s[int(p)].append(q)
        nm = {p['pid']: f"{p['first']} {p['last']}" for p in pl if p['pid'] in s}
        v = [(np.mean(q), rk[y, nm[i], d]) for i, q in s.items() if len(q) >= 3 and (y, nm[i], d) in rk and (y, sq(nm[i]), d) not in dup]
        off = []
        if y >= 2022:
            f = next((f for f in sorted((parse.RAW / str(y) / d / 'Sweepstakes').rglob('*.pdf')) if 'team' not in f.name.lower()), None)
            if f: off = [(t['Total'], rk[y, name[y, str(i)], d]) for i, t in parse.sweep(f).items() if t['Total'] > 0 and (y, name.get((y, str(i))), d) in rk]
        row.append(f"{d[:2]} {np.corrcoef(rank([a for a, _ in v]), rank([b for _, b in v]))[0, 1]:.2f}" + (f"/{np.corrcoef(rank([a for a, _ in off]), rank([b for _, b in off]))[0, 1]:.2f}" if off else '') + f"({len(v)})" if len(v) > 20 else f'{d[:2]} -')
    print(y, 'people', len({int(i) for x in D if x.y == y for i in x.pid}), '| Overall vs season average finish / vs official sweepstakes:', ' '.join(row))
n = sum(len(e['players']) for e in ev); print('results parsed', n, 'rated', sum(x.n for x in D), '(difference = no-shows and ambiguous duplicates)', 'unlinked', sum(p.get('pid') is None for e in ev for p in e['players']))
