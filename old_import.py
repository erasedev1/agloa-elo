"""Stage 3 for 1992-2014: join sweepstakes + per-game tables, repair OCR, emit events. -> data/old/<year>.json"""
import collections as C, concurrent.futures as F, difflib, json, pathlib, re, statistics as S
import old_ind as I, old_sweeps as W
from old_sweeps import COLS
ROOT = pathlib.Path(__file__).resolve().parent
SIX = ['Equations', 'On-Sets', 'Current Events', 'Presidents', 'LinguiSHTIK', 'Propaganda']
CUBE = {"WFF 'N PROOF", 'Equations', 'On-Sets', 'LinguiSHTIK'}
sq = lambda s: re.sub(r'[^a-z]', '', s.lower())
sim = lambda a, b: difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()
def tidy(s):
    s = re.sub(r"[^A-Za-z.' \-]", '', s).strip(" .-'"); s = re.sub(r'\s+', ' ', s)
    return ' '.join(w if re.fullmatch(r"[A-Z]?[a-z]+|[A-Z][a-z]*([A-Z'-][A-Za-z]+)+|[A-Z]{1,2}", w) else w[:1].upper() + w[1:].lower() for w in s.split())
def split(parts):
    if len(parts) >= 2: return parts[0], ' '.join(parts[1:])
    w = parts[0].split(); return (w[0], ' '.join(w[1:])) if len(w) > 1 else (parts[0], '')
def tables(y):
    """individual tables with rows; <=2006 every table is a single page"""
    segs = I.segments(y); ind = []
    if y <= 2006:
        bypg = C.OrderedDict()
        for pg, page in enumerate((I.TXT / f'{y}.txt').read_text(errors='replace').split('\f')):
            ls = page.splitlines()
            if sum(W.row(l) is not None for l in ls) >= 4 : continue
            rows = [r for r in map(I.irow, ls) if r]
            if len(rows) < 12 or sum(bool(I.TEAM.match(l)) for l in ls) > len(rows) * .6: continue
            hd = ' '.join(l for l in ls[:9] if not I.irow(l)); hd = re.sub(r'(?i)world +series', '', hd)
            bypg[pg] = dict(pg=pg, rows=rows, game=I.findgame(hd), div=W.finddiv(hd))
        ind = list(bypg.values())
    else:
        for s in segs:
            if s['kind'] != 'ind' or len(s['rows']) < 5: continue
            if ind and s['rows'][0]['pts'] <= ind[-1]['rows'][-1]['pts'] and (s['rows'][0]['place'] or 99) > 1 and s['pg'] - ind[-1]['last'] <= 2: ind[-1]['rows'] += s['rows']; ind[-1]['last'] = s['pg']; continue
            ind.append(dict(pg=s['pg'], last=s['pg'], rows=s['rows'], game=s['game'], div=s['div']))
    return ind, [s for s in segs if s['kind'] == 'team']
def sweeps(y):
    """sweepstakes rows grouped into divisions (a new division starts when the place/total resets)"""
    o, _ = W.extract(y); groups = []
    for pg, div, pl, i, name, geo, sc, tot in o:
        if not groups or (groups[-1]['pg'] != pg and (tot > groups[-1]['rows'][-1]['tot'] + 8)) : groups.append(dict(pg=pg, labels=C.Counter(), rows=[]))
        g = groups[-1]; g['pg'] = pg; g['labels'][div] += 1; g['rows'].append(dict(id=i, name=name, geo=geo, sc=dict(zip(COLS, sc)), tot=tot, pl=pl))
    return groups
def label(y, ind, sw):
    """give every table its (division, game) from scores shared with the sweepstakes, its heading, and document order"""
    look = []
    for g in sw: look.append({(r['id'], c, v) for r in g['rows'] for c, v in r['sc'].items() if v})
    for t in ind:
        best = C.Counter()
        for k, s in enumerate(look):
            for c in COLS: best[k, c] = sum((r['id'], c, r['pts']) in s for r in t['rows'])
        t['vote'] = best.most_common(2)
    # which sweepstakes group is which division: agree with headings overall
    names = ['Senior', 'Junior', 'Middle', 'Elementary'] if y <= 2006 else ['Elementary', 'Middle', 'Junior', 'Senior']
    gd = {}
    for k in range(len(sw)):
        c = C.Counter({d: n * .2 for d, n in sw[k]['labels'].items() if d and len(sw) != 4})
        for t in ind:
            if t['vote'] and t['vote'][0][0][0] == k and t['vote'][0][1] >= 8 and t['div']: c[t['div']] += 10
        gd[k] = names[k] if len(sw) == 4 else (c.most_common(1)[0][0] if c else None)
    seen = set(); out = []; prob = []
    for t in ind:
        (k, c), n = t['vote'][0] if t['vote'] else ((None, None), 0); n2 = t['vote'][1][1] if len(t['vote']) > 1 else 0
        if n >= 6 and n >= 1.5 * n2: lab = (gd[k], c)
        else: lab = (t['div'], t['game'])
        t['how'] = 'score' if n >= 6 and n >= 1.5 * n2 else 'heading'; t['lab'] = lab
    # fill what is still unknown from the fixed page order
    order = [(d, g) for d in names for g in SIX]
    for a, t in enumerate(ind):
        if None in t['lab'] or sum(u['lab'] == t['lab'] for u in ind) > 1 and t['how'] == 'heading':
            lo = max([order.index(u['lab']) for u in ind[:a] if u['lab'] in order and u['how'] != 'heading'] or [-1]); hi = min([order.index(u['lab']) for u in ind[a+1:] if u['lab'] in order and u['how'] != 'heading'] or [24])
            have = {u['lab'] for u in ind if u is not t}; cand = [l for l in order[lo+1:hi] if l not in have and t['div'] in (None, l[0]) and t['game'] in (None, l[1])]
            if cand: t['lab'] = cand[0]; t['how'] = 'order'
    return gd
def run(y):
    ind, team = tables(y); sw = sweeps(y); gd = label(y, ind, sw); rep = C.Counter(); notes = []
    uniq = {}
    for t in ind:
        if None in t['lab']: notes.append(f"unlabelled p{t['pg']} rows={len(t['rows'])}"); continue
        if t['lab'] in uniq: notes.append(f"duplicate {t['lab']} p{uniq[t['lab']]['pg']},{t['pg']}"); 
        if t['lab'] not in uniq or len(t['rows']) > len(uniq[t['lab']]['rows']): uniq[t['lab']] = t
    events = []
    nteam = C.Counter(); lastdiv = None
    for s in team:
        nteam[s['div'], s['game']] += len(s['rows'])
    for d in W.DIV:
        d = d[0]; ts = {g: t for (dd, g), t in uniq.items() if dd == d}
        if not ts: continue
        people = []; byid = C.defaultdict(list); bynm = C.defaultdict(list)     # cluster rows of one division into people
        for g, t in ts.items():
            for r in t['rows']:
                last, first = split(r['parts']); k = sq(last + first)
                cand = [p for p in {id(q): q for q in byid[r['id']] + bynm[k] + bynm[k[:4]]}.values() if g not in p['g']]
                sc = [(sim(k, p['k']) + (.25 if r['id'] in p['ids'] else 0), n) for n, p in enumerate(cand)]
                b = max(sc, default=(0, 0)); p = cand[b[1]] if b[0] >= .86 else None
                if not p: p = dict(k=k, ids=C.Counter(), nm=C.Counter(), g={}, geo=C.Counter()); people.append(p); bynm[k].append(p); bynm[k[:4]].append(p)
                if r['id'] not in p['ids']: byid[r['id']].append(p)
                p['ids'][r['id']] += 1; p['nm'][tidy(last), tidy(first)] += len(r['parts']) > 1 and 2 or 1; p['g'][g] = r
                if r['geo']: p['geo'][r['geo']] += 1
        srows = [r for k, g in enumerate(sw) if gd[k] == d for r in g['rows']]
        for r in srows:
            ps = [x for x in re.split(r'\s{2,}', r['name']) if x] or ['']; last, first = split(ps); k = sq(last[:10] + first[:8])
            best = (0, None)
            for p in people:
                if 's' in p: continue
                (l, f), _ = p['nm'].most_common(1)[0]
                v = sim(k, sq(l[:10] + f[:8])) + (.3 if r['id'] in p['ids'] else 0) + .05 * sum(g in p['g'] and p['g'][g]['pts'] == r['sc'][g] for g in r['sc'])
                if v > best[0]: best = (v, p)
            if best[0] >= .95: p = best[1]; rep['sweep rows joined'] += 1
            else: p = dict(k=k, ids=C.Counter({r['id']: 1}), nm=C.Counter({(tidy(last), tidy(first)): 1}), g={}, geo=C.Counter(), trunc=len(last) >= 9); people.append(p); rep['sweep only'] += 1
            p['s'] = r
            if r['geo']: p['geo'][r['geo']] += 3
        for g in COLS:
            t = ts.get(g); rows = []
            full = y >= 2007
            vals = [r['pts'] for r in t['rows']] if t else []
            cutoff = S.median(vals[-3:]) if vals else 0
            idx = {id(r): n for n, r in enumerate(t['rows'])} if t else {}
            for p in people:
                a = p['g'].get(g); s = p.get('s', {}).get('sc', {}).get(g) if p.get('s') else None; v = None
                if a:
                    n = idx[id(a)]; nb = lambda x: x is not None and sum(x <= q for q in vals[max(0, n-3):n]) >= min(n, 3) - 1 and sum(x >= q for q in vals[n+1:n+4]) >= len(vals[n+1:n+4]) - 1
                    if s: rep['both'] += 1; rep['agree'] += s == a['pts'] or (g in CUBE and abs(s - a['pts']) == 1 and 25 in (s, a['pts']))
                    if s == a['pts'] or nb(a['pts']): v = a['pts']
                    elif s and nb(s): v = s; rep['score repaired'] += 1
                    elif s: v = s; rep['score from sweeps'] += 1
                    else: rep['dropped'] += 1
                elif s:
                    if g in CUBE: v = s; rep['filled from sweeps'] += 1
                    elif full or s >= cutoff and t: v = s; rep['filled from sweeps'] += 1
                if v is None or g in CUBE and not 2 <= v <= 25: continue
                l, f = max(p['nm'].items(), key=lambda q: (q[1], -len(re.findall(r"[^A-Za-z' \-]", ' '.join(q[0])))))[0]
                tm = C.Counter(r['team'] for r in p['g'].values()); geo = p['geo'].most_common(1)[0][0] if p['geo'] else None
                if g in CUBE and v == 25: champ = True
                else: champ = False
                rows.append(dict(last=l, first=f, geo=geo, id=None, r=None, total=min(v, 24) if g in CUBE else v, champ=champ, team=a['team'] if a else None, trunc=bool(p.get('trunc')), lid=p['ids'].most_common(1)[0][0], pk=people.index(p)))
            if len(rows) < 8: continue
            rows.sort(key=lambda x: -(x['total'] + x['champ']))
            for n, x in enumerate(rows): x['rank'] = rows[n-1]['rank'] if n and rows[n-1]['total'] + rows[n-1]['champ'] == x['total'] + x['champ'] else n + 1
            events.append(dict(year=y, div=d, game=g, players=rows, teams=[], full=full, nteams=nteam[d, g], listed=len(vals)))
    return y, events, dict(rep), notes
if __name__ == '__main__':
    (ROOT / 'data/old').mkdir(exist_ok=True)
    with F.ProcessPoolExecutor(12) as ex:
        for y, ev, rep, notes in ex.map(run, range(1992, 2014)):
            (ROOT / f'data/old/{y}.json').write_text(json.dumps(ev))
            b = rep.get('both', 1); print(y, f"events={len(ev)} results={sum(len(e['players']) for e in ev)} agree={rep.get('agree',0)/b:.3f} of {b}", {k: v for k, v in rep.items() if k not in ('both', 'agree')}, notes[:6])
