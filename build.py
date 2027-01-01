"""Rate everyone with the saved model and write output/index.html + CSVs."""
import collections as C, csv, json, math, re
import numpy as np
import engine as E, leagues
from engine import GAMES, CUBES, READING, DIVS, YEARS
CATS = {'Overall': GAMES, 'Cube Games': CUBES, 'Reading Games': READING, 'Math': ['Equations', 'On-Sets'],
        'Language Arts': ['LinguiSHTIK', 'Propaganda'], 'Social Studies': ['Presidents', 'Current Events', 'Theme'], **{g: [g] for g in GAMES}}
NAMES = {k.split('=')[0]: k.split('=')[1] for k in """NO=New Orleans, LA|AA=Ann Arbor, MI|JF=Jefferson Parish, LA|PB=Palm Beach County, FL|DT=Detroit, MI|WP=WPAGL, PA|BV=Beaver County, PA
SV=Seneca Valley, PA|SB=St. Bernard Parish, LA|IR=Indian River County, FL|RT=RESA II, WV|BR=Broward County, FL|ML=Mt. Lebanon, PA|AV=Allegheny Valley, PA|EF=Elizabeth Forward, PA|MR=Martin County, FL
GR=Grand Rapids, MI|FC=Forsyth County, GA|EP=Eastern Panhandle, WV|MK=Mecklenburg Area, NC|MN=Montour, PA|LV=Lakeview, PA|ME=Mercer, PA|SR=Slippery Rock, PA|CH=Chicago, IL|RV=Riverside, PA|WI=Wilkinson County, GA
SS=South Side, PA|RO=RESA I, WV|RS=RESA VII, WV|RX=RESA VI, WV|FR=Freedom, PA|AM=Ambridge, PA|NB=New Brighton, PA|BK=Brooke County, WV|DM=Divine Mercy, PA|BL=Blackhawk, PA|HA=Harrison County, WV
HR=Hermitage, PA|UP=University Prep, MI|UM=University Prep (UM)|HI=Hickory / Hermitage, PA|HW=League HW|VR=St. Vrain, CO|OX=Oxford, MI|HK=Hancock County, WV|PL=Plymouth Educational Center, MI|NT=Natchitoches, LA|TV=Titusville, PA|EL=Ellwood City, PA|IU=IU4 League, PA|J2=Jefferson Parish Secondary, LA|BC=Berkeley County, WV|SL=St. Lawrence, MI|MG=Monongalia County, WV|LO=Logan County, WV|RR=Broward County, FL|MS=Massachusetts|CT=Detroit, MI|HF=Henry Ford Academy, MI|EC=Ecorse, MI""".replace('\n', '|').split('|')}

def eligible(cat, played):
    k = len(played & set(CATS[cat]))
    if cat == 'Overall': return k >= 3 and bool(played & set(CUBES)) and bool(played & set(READING))
    return k >= min(2, len(CATS[cat]))

def champions():
    out = []
    for l in (E.ROOT / 'data/champions_1966_1991.txt').read_text().splitlines():
        if l.startswith('@'): y, d = l[1:].split()
        elif l and l[0] != '#': g, n = l.split(': ', 1); out.append([int(y), DIVS.index(d), g, n])
    return out

def main():
    ev, pl = E.identity.load(); D = E.build(ev); mj = json.loads((E.ROOT / 'data/model.json').read_text()); M, par = mj['M'], mj['par']
    M['rho'] = {tuple(k.split('|')): v for k, v in M['rho'].items()}
    for k in ('base', 'new', 'stay', 'rise'): par[k] = np.array(par[k])
    hist = E.run(D, M, par, passes=8)['hist']; at = {y: {int(i): n for n, i in enumerate(h[0])} for y, h in hist.items()}
    offered = {y: {x.g for x in D if x.y == y} for y in YEARS}; inv = np.array([1 / M['tau'][g] for g in GAMES])
    lg = {**{k: v.replace(' NPG', '') for k, v in leagues.learn().items()}, **NAMES}
    had = C.defaultdict(lambda: C.defaultdict(set)); events = C.defaultdict(list)
    for x in D:
        gi = GAMES.index(x.g); anyc = x.champ.any()
        for n, (p, r) in enumerate(x.src):
            had[p['pid']][x.y].add(x.g)
            events[p['pid']].append([x.y, x.k, gi, r or 0, p['total'], p['rank'], x.n if x.full else -int(x.N), int(p['champ'] or p['rank'] == 1 and not anyc), x.sec[n], p['team'] or ''])
    P = []
    for p in pl:
        k = p['pid']; ys = {}; played = set()
        for y in sorted(had[k]):
            played |= had[k][y]; _, mu, V = hist[y]; n = at[y][k]; row = []
            for c, gs in CATS.items():
                if not eligible(c, played) or not offered[y] & set(gs): row.append(None); continue
                # combined ratings: equal say per game, over games held that season; optional WFF 'N PROOF counts only for people who play it
                w = np.array([v if g in gs and (len(gs) == 1 or g in offered[y] and (g != E.WFF or g in played)) else 0 for g, v in zip(GAMES, inv)]); w /= w.sum()
                row.append([round(float(w @ mu[n])), round(math.sqrt(w @ V[n] @ w))])
            ys[y] = [DIVS.index(p['divs'][y]), row]
        if ys: P.append(dict(n=f"{p['first']} {p['last']}", g=lg.get(p['geo'], p['geo'] and f"League {p['geo']}") or 'Unlisted', y=ys, e=sorted(events[k], key=lambda e: e[:3])))
    out = E.ROOT / 'output'; out.mkdir(exist_ok=True); cats = list(CATS)
    with open(out / 'rankings_by_season.csv', 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['season', 'category', 'rank', 'division_rank', 'player', 'division', 'league', 'rating', 'plus_minus'])
        for y in YEARS:
            for ci, c in enumerate(cats):
                r = sorted(((p['y'][y][1][ci], p) for p in P if y in p['y'] and p['y'][y][1][ci]), key=lambda t: -t[0][0]); n = C.Counter()
                for i, (v, p) in enumerate(r, 1):
                    d = p['y'][y][0]; n[d] += 1; w.writerow([y, c, i, n[d], p['n'], DIVS[d], p['g'], *v])
    with open(out / 'players_latest.csv', 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['player', 'league', 'last_season', 'division', *cats])
        for p in sorted(P, key=lambda p: -(p['y'][max(p['y'])][1][0] or [0])[0]):
            y = max(p['y']); w.writerow([p['n'], p['g'], y, DIVS[p['y'][y][0]], *[(v[0] if v else '') for v in p['y'][y][1]]])
    with open(out / 'event_results.csv', 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['player', 'season', 'division', 'game', 'r1', 'r2', 'r3', 'r4', 'total', 'rank', 'field', 'field_is_estimate', 'section', 'team'])
        for p in P:
            for e in p['e']: w.writerow([p['n'], e[0], DIVS[e[1]], GAMES[e[2]], *(list(e[3] or []) + [''] * 4)[:4], e[4], e[5], abs(e[6]), int(e[6] < 0), e[8], e[9]])
    n_ev = sum(len(p['e']) for p in P)
    for p in P: p['e'] = [e[:8] for e in p['e']]
    bt = json.loads((E.ROOT / 'data/backtest.json').read_text())
    blob = json.dumps(dict(cats=cats, games=GAMES, divs=DIVS, rounds=[E.ROUNDS[g] for g in GAMES], form=[M['form'][g] for g in GAMES], sd1=E.SD1, years=YEARS, champs=champions(), P=P, bt=bt), separators=(',', ':')).replace('<', '\\u003c')
    (out / 'index.html').write_text((E.ROOT / 'viewer.html').read_text().replace('/*DATA*/null', blob))
    print(len(P), 'players;', n_ev, 'player-events')
    for c in cats:
        ci = cats.index(c); r = sorted((p for p in P if 2026 in p['y'] and p['y'][2026][1][ci]), key=lambda p: -p['y'][2026][1][ci][0])
        print(f'{c:15}', '; '.join(f"{p['n']} {p['y'][2026][1][ci][0]}±{p['y'][2026][1][ci][1]}({DIVS[p['y'][2026][0]][0]})" for p in r[:6]))
    for c in cats:
        ci = cats.index(c); r = sorted(((max((v[1][ci][0], y) for y, v in p['y'].items() if v[1][ci]), p) for p in P if any(v[1][ci] for v in p['y'].values())), key=lambda t: -t[0][0]); print('ALL-TIME', f'{c:15}', '; '.join(f"{p['n']} {v}({y})" for (v, y), p in r[:6]))
if __name__ == '__main__': main()
