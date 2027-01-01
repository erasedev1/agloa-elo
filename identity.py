"""Who is who, 1992-2026. Loads every event and links appearances into players.
IDs persist from 2016 on (with a few re-used / re-issued); before that, people are linked by name + league + a feasible school career."""
import collections as C, difflib, itertools, json, pathlib, re, statistics as S
ROOT = pathlib.Path(__file__).resolve().parent
ORD = dict(Elementary=0, Middle=1, Junior=2, Senior=3)
GRADES = [(3, 6), (5, 8), (7, 10), (8, 12)]                 # grades seen in each division, allowing for playing up
ALIASES = {10477: 568, 10059: 9642, 10416: 10005, 10178: 9773, 10175: 9775}     # hand-reviewed
FAMILY = [{'JF', 'J2'}, {'NV', 'NR'}, {'DT', 'UM', 'UH', 'UE', 'UP', 'RR'}, {'WP', 'AV', 'EF', 'SV', 'SP', 'ML', 'MN', 'MO', 'MA', 'BV', 'BE', 'BF', 'HW', 'HO', 'RV', 'RX', 'RO', 'BL', 'NB', 'FR', 'LV', 'CV', 'LP', 'BX', 'IU', 'GC', 'KC', 'HI', 'GR', 'SR'}, {'RT', 'EP', 'HK', 'HA'}]
FAM = {g: min(f) for f in FAMILY for g in f}
NICK = [s.split() for s in ('mike michael', 'matt matthew', 'dan danny daniel', 'joe joey joseph', 'chris christopher christina christine', 'nick nicholas nicky', 'tom tommy thomas', 'jim jimmy james', 'bob bobby rob robert robby', 'will bill billy william', 'dave david', 'steve steven stephen', 'kate katie katherine kathryn katy', 'liz beth elizabeth', 'tony anthony', 'andy andrew drew', 'alex alexander alexandra alexis', 'sam samuel samantha', 'ben benjamin', 'zach zack zachary', 'josh joshua', 'jon jonathan john', 'greg gregory', 'jeff jeffrey geoffrey', 'pat patrick patricia', 'ed eddie edward', 'rick richard rich', 'ron ronald', 'ken kenneth', 'tim timothy', 'jen jenny jennifer', 'becky rebecca', 'maggie margaret', 'nate nathan nathaniel', 'max maxwell', 'charlie charles', 'vicky victoria tori', 'jess jessica', 'abby abigail')]
NK = C.defaultdict(set)
for i, l in enumerate(NICK):
    for w in l: NK[w].add(i)
sq = lambda s: re.sub(r'[^a-z]', '', s.lower())
fam = lambda g: FAM.get(g, g)
def clean(first, last):
    f = lambda s: re.sub(r'\s+', ' ', re.sub(r'\(.*|[?!`,*]|\bnull\b', '', s.replace('�', ''), flags=re.I)).strip()
    first, last = f(first), f(last)
    if not first and ' ' in last: last, first = last.split(' ', 1)
    if not last and ' ' in first: first, last = first.split(' ', 1)
    cap = lambda s: ' '.join(w[:1].upper() + w[1:] if w.islower() else w.title() if w.isupper() and len(w) > 2 else w for w in s.split())
    return cap(first), cap(last)
toks = lambda n: set(t for t in re.split(r'[\s-]+', ' '.join(n).lower()) if t)
sim = lambda a, b: difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()

def read():
    ev = []
    for y in range(1992, 2014): ev += json.loads((ROOT / f'data/old/{y}.json').read_text())
    ev += json.loads((ROOT / 'data/modern.json').read_text())
    for e in json.loads((ROOT / 'data/parsed.json').read_text()):
        for p in e['players']: p['champ'] = p['id'] in e['champ']; p['total'] = p['total'] or 0
        e['full'] = True; ev.append(e)
    for e in ev:
        e['players'] = [p for p in e['players'] if sq(p['last'] + p['first']) not in ('sampleone', 'sampletwo', 'samplethree', 'samplefour', 'samplefive')]
        if e['full']: e['N'] = len(e['players'])
    # truncated years (top 50 only): field size from team tables, 5 players a team
    sz = C.defaultdict(list)
    for e in ev:
        if not e['full'] and e['nteams'] >= 10: sz[e['div'], e['game']].append(5 * e['nteams'])
    for e in ev:
        if not e['full']:
            m = S.median(sz[e['div'], e['game']]); own = 5 * e['nteams']; e['N'] = max(own if .6 * m <= own <= 1.6 * m else m, 1.05 * len(e['players']))
    # league missing (1992-2006): copy from teammates
    for y in {e['year'] for e in ev if not e['full']}:
        t = C.defaultdict(C.Counter); es = [e for e in ev if e['year'] == y]
        for e in es:
            for p in e['players']:
                if p['geo'] and p['team']: t[e['div'], sq(p['team'])[:14]][p['geo']] += 1
        for e in es:
            for p in e['players']:
                if not p['geo'] and p['team'] and t[e['div'], sq(p['team'])[:14]]:
                    g, n = t[e['div'], sq(p['team'])[:14]].most_common(1)[0]
                    if n >= .7 * sum(t[e['div'], sq(p['team'])[:14]].values()): p['geo'] = g
    return ev

class Ent:
    def __init__(s, l): s.l = l; s.info()
    def info(s):
        s.yd = {}; lo, hi = -9999, 9999
        s.names = set(); s.geo = C.Counter(); nm = C.Counter(); s.trunc = all(p.get('trunc') for _, p in s.l)
        for e, p in s.l:
            d = ORD[e['div']]; s.yd[e['year']] = d; a, b = GRADES[d]; lo = max(lo, e['year'] + 12 - b); hi = min(hi, e['year'] + 12 - a)
            s.names.add(sq(p['nm'][1]) + '|' + sq(p['nm'][0])); nm[p['nm']] += 1 if p.get('trunc') else 50 + e['year'] - 1990
            if p['geo'] and p['geo'] != 'ZZ': s.geo[p['geo']] += 1
        s.lo, s.hi = lo, hi; s.nm = nm.most_common(1)[0][0]; s.y0, s.y1 = min(s.yd), max(s.yd)
    def fams(s): return {fam(g) for g in s.geo}

def feasible(a, b):
    if set(a.yd) & set(b.yd): return False
    if max(a.lo, b.lo) > min(a.hi, b.hi): return False           # no single school career fits
    f, l = (a, b) if a.y0 < b.y0 else (b, a)
    if f.y1 > l.y0: return all(x[1] <= y[1] for x, y in itertools.pairwise(sorted({**a.yd, **b.yd}.items())))
    gap = l.y0 - f.y1 - (2 if f.y1 <= 2019 and l.y0 >= 2022 else 0)
    return gap <= 4 and f.yd[f.y1] <= l.yd[l.y0]

def link(ents, log, ids=True):
    def merge(pairs, why):
        """pairs best-first; union while keeping careers feasible"""
        rep = {}
        def find(x):
            while id(x) in rep: x = rep[id(x)]
            return x
        n = 0
        for a, b in pairs:
            a, b = find(a), find(b)
            if a is b or not feasible(a, b): continue
            a.l += b.l; a.info(); rep[id(b)] = a; n += 1
            if why != 'name': log.append(f"{why}: {' '.join(a.nm)} {sorted(a.names)} {dict(a.geo)} {sorted(a.yd)}")
        ents[:] = [x for x in ents if id(x) not in rep]; log.append(f'== {why}: {n} links'); return n
    gapk = lambda a, b: abs(max(a.y0, b.y0) - min(a.y1, b.y1))
    def bucket(key):
        d = C.defaultdict(list)
        for x in ents:
            for k in key(x): d[k].append(x)
        return d
    # 1. same full name, same league area
    def samename(need):
        out = []
        for l in bucket(lambda x: x.names).values():
            for a, b in itertools.combinations(l, 2):
                if not feasible(a, b): continue
                g = bool(a.fams() & b.fams())
                if need == 'geo' and g: out.append((gapk(a, b), id(a), a, b))
                # other league: only if nobody else with this name could be confused, and the gap is short
                if need == 'any' and gapk(a, b) <= 3 + 2 * (a.y1 == 2019 or b.y1 == 2019) and sum(1 for c in l if c is not a and c is not b and (feasible(a, c) or feasible(b, c))) == 0: out.append((gapk(a, b), id(a), a, b))
        out.sort(key=lambda t: t[:2]); return [(a, b) for *_, a, b in out]
    merge(samename('geo'), 'name'); merge(samename('any'), 'name, changed league')
    # 2. cut-off names, nicknames and misread letters: same league area, adjacent years, nearly identical
    def near():
        out = []
        for l in bucket(lambda x: {(f, n[:2]) for f in x.fams() for n in x.names} | {(f, '|' + n.split('|')[1][:3]) for f in x.fams() for n in x.names if len(n.split('|')[1]) > 2}).values():
            for a, b in itertools.combinations(l, 2):
                if gapk(a, b) > 2 + 2 * (2019 in (a.y1, b.y1)) or not feasible(a, b): continue
                best = 0
                for x in a.names:
                    for y in b.names:
                        (l1, f1), (l2, f2) = x.split('|'), y.split('|')
                        if (a.trunc or b.trunc) and l1[:9] == l2[:9] and (f1[:7] == f2[:7]): best = max(best, 2)
                        elif l1 == l2 and len(l1) > 2 and NK[f1] & NK[f2]: best = max(best, 1.5)
                        elif l1 == l2 and len(l1) > 4 and min(len(f1), len(f2)) >= 3 and (f1.startswith(f2) or f2.startswith(f1)): best = max(best, 1.4)
                        elif abs(len(x) - len(y)) <= 2 and len(x) >= 10 and (f1[:1] == f2[:1]):
                            v = sim(x, y)
                            if v >= .92 or v >= .88 and l1 == l2 and len(l1) > 6 and len(f1) > 5: best = max(best, v)
                if best: out.append((-best, gapk(a, b), id(a), a, b))
        out.sort(key=lambda t: t[:3]); return [(a, b) for *_, a, b in out]
    merge(near(), 'near-match')
    merge(samename('geo'), 'name')
    return ents

def appearances(ev):
    byname = C.defaultdict(set)
    apps = []
    for e in ev:
        for p in e['players']:
            p['nm'] = clean(p['first'], p['last'])
            if p['id']: byname[e['year'], frozenset(toks(p['nm']))].add(p['id'])
            apps.append((e, p))
    return apps, byname

def resolve(ev, useids=True):
    log = []; apps, byname = appearances(ev); ents = []
    groups = C.defaultdict(list)
    for e, p in apps:
        if useids and e['year'] >= 2022 and not p['id']:        # '#####' id column overflow
            c = byname[e['year'], frozenset(toks(p['nm']))]
            if len(c) == 1: p['id'] = next(iter(c)); log.append(f"id overflow: {' '.join(p['nm'])} -> {p['id']}")
        if p['id'] and useids: groups['id', ALIASES.get(p['id'], p['id'])].append((e, p))
        elif p['id']: groups['y', e['year'], p['id']].append((e, p))
        elif 'pk' in p: groups['pk', e['year'], e['div'], p['pk']].append((e, p))
        else: groups['lid', e['year'], e['div'], p.get('lid'), sq(' '.join(p['nm']))].append((e, p))
    for k, l in groups.items():
        sub = []
        for e, p in l:                       # one ID, unrelated names -> different people
            f, n = sq(p['nm'][0]), sq(p['nm'][1]); s = sq(' '.join(p['nm'])); g = None
            for q in sub:
                for f2, n2, y2 in q[2]:
                    near1 = f == f2 or bool(NK[f] & NK[f2]) or min(len(f), len(f2)) >= 3 and (f.startswith(f2) or f2.startswith(f))
                    # siblings can inherit an ID: a shared surname alone only counts within one season
                    if near1 or sim(s, f2 + n2) > .85 or {f, n} == {f2, n2} or toks(p['nm']) == q[0] or n == n2 and y2 == e['year']: g = q; break
                if g: break
            if not g: g = (toks(p['nm']), [], set()); sub.append(g)
            g[1].append((e, p)); g[2].add((f, n, e['year']))
        if len(sub) > 1 and k[0] == 'id': log.append(f"split id {k[1]}: " + ' | '.join(' '.join(g[1][0][1]['nm']) for g in sub))
        ents += [Ent(g[1]) for g in sub]
    link(ents, log); return ents, log

def load():
    ev = read(); ents, log = resolve(ev); (ROOT / 'data/identity_log.txt').write_text('\n'.join(log) + '\n'); pl = []
    for k, x in enumerate(ents):
        seen = {}
        for e, p in x.l:
            if (e['year'], e['game']) in seen: p['pid'] = None; continue       # played twice in one game: keep the first
            seen[e['year'], e['game']] = 1; p['pid'] = k
        geo = max(x.l, key=lambda t: t[0]['year'] * bool(t[1]['geo']))[1]['geo']
        pl.append(dict(pid=k, first=x.nm[0], last=x.nm[1], ids=sorted({p['id'] for _, p in x.l if p['id']}), divs={y: list(ORD)[d] for y, d in sorted(x.yd.items())}, geo=geo))
    return ev, pl

def audit():
    """Hide the IDs for 2016-2025 and see how well name matching alone recovers them."""
    ev = [e for e in read() if 2016 <= e['year'] <= 2025]; ents, _ = resolve(ev, useids=False)
    truth = C.defaultdict(set); got = C.defaultdict(set)
    for k, x in enumerate(ents):
        for e, p in x.l:
            if p['id']: got[k].add((p['id'], e['year'])); truth[p['id']].add((p['id'], e['year']))
    nxt = lambda s: set(itertools.pairwise(sorted(s, key=lambda t: t[1])))
    T = set().union(*map(nxt, truth.values())); G = set().union(*map(nxt, got.values())); print(f"audit 2016-2025: {len(T)} true season-to-season links, found {len(T & G) / len(T):.1%}; {len(G - T)} of {len(G)} links differ from the IDs ({len(G - T) / len(G):.1%})")
    nm = {(p['id'], e['year']): ' '.join(p['nm']) + ' ' + str(p['geo']) for x in ents for e, p in x.l}; print(' extra e.g.', [(nm[a], a, nm[b], b) for a, b in list(G - T)[:6]]); print(' missed e.g.', [(nm[a], a[1], nm[b], b[1]) for a, b in list(T - G)[:8]])
if __name__ == '__main__':
    import sys
    if 'audit' in sys.argv: audit()
    else:
        ev, pl = load(); print(len(ev), 'events', sum(len(e['players']) for e in ev), 'results', len(pl), 'players'); L = (ROOT / 'data/identity_log.txt').read_text().splitlines(); print([l for l in L if l.startswith('==')]); print(C.Counter(len(p['divs']) for p in pl))
