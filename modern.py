"""2014-2019 importers (2022+ uses parse.py). -> data/modern.json"""
import collections as C, concurrent.futures as F, json, pathlib, re, subprocess
import parse
ROOT = pathlib.Path(__file__).resolve().parent; DR = ROOT / 'data/web/drive'
DIVS = ['Elementary', 'Middle', 'Junior', 'Senior']
WFF = "WFF 'N PROOF"; CUBE = {WFF, 'Equations', 'On-Sets', 'LinguiSHTIK'}
GM = [(WFF, 'wff'), ('Equations', 'equat'), ('On-Sets', 'on-?sets'), ('Current Events', 'current|world'), ('Presidents', 'pres'), ('LinguiSHTIK', 'ling'), ('Propaganda', 'prop'), ('Theme', 'theme')]
game = lambda s: next((g for g, r in GM if re.search(r, s, re.I)), None)
def text(p): return subprocess.run(['pdftotext', '-layout', str(p), '-'], capture_output=True, text=True).stdout.splitlines()
def event(y, d, g, rows):
    if g in CUBE:
        top = max((x['total'] for x in rows), default=0)
        for x in rows: x['champ'] = x['champ'] or (x['total'] > 24 and x['total'] == top); x['total'] = min(x['total'], 24)
    rows.sort(key=lambda x: (-x['total'], not x['champ']))
    for n, x in enumerate(rows): x['rank'] = rows[n-1]['rank'] if n and rows[n-1]['total'] == x['total'] and not rows[n-1]['champ'] else n + 1
    return dict(year=y, div=d, game=g, players=rows, teams=[], full=True, nteams=0, listed=len(rows))
P = lambda **k: dict(dict(id=None, r=None, champ=False, team=None, trunc=False, lid=None), **k)
def y2014():
    ev = {}; cur = None; miss = []
    for l in (ROOT / 'data/web/old_text/2014.txt').read_text(errors='replace').replace('\f', '\n').splitlines():
        if re.search(r"High School Wff", l): cur = 'HS'; continue
        if cur == 'HS':
            m = re.match(r'^\s*(Sr|Jr)\s+(\d+)\s+(\d{3})\s+(\S+(?: \S+)*?)\s+(\S+)\s+(\d+)\s+\((\w\w)\)\s*(.*)$', l)
            if m: ev.setdefault((dict(Sr='Senior', Jr='Junior')[m[1]], WFF), []).append(P(last=m[4], first=m[5], total=int(m[6]), geo=m[7], team=m[8], lid=int(m[3])))
            continue
        if re.search(r'standings\s*:', l, re.I):
            m = re.search(r'Individual Standings *: *(.*?) *Division *: *(\w+)', l, re.I); cur = (m[2].capitalize(), game(m[1])) if m else None; continue
        if not cur: continue
        m = re.match(r'^\s*(\d+)\s+(\d{3})\s{2,}(\S.*?)\s{2,}(\S.*?)\s+(-?\d+) ([A-Z]\w)\b\s*(.*)$', l)
        m = m or re.match(r'^\s*(\d+)\s+(\d{3})\s+(\S.*?)\s{2,}(\S.*?)\s+(-?\d+)\s+\((\w\w)\)\s*(.*)$', l)
        if m: ev.setdefault(cur, []).append(P(last=m[3], first=m[4], total=int(m[5]), geo=m[6], team=m[7].strip() or None, lid=int(m[2])))
        elif re.match(r'^\s*\d+\s+\d{3}\s', l): miss.append(l)
    return [event(2014, d, g, r) for (d, g), r in ev.items()], miss
def points_list(y, d, f, ids):      # 2015, and 2016 where player records are missing
    rows, miss = [], []
    for l in text(f):
        m = re.match(r'^\s*(\d+)\s+(\d{1,4})\s+(\S.*?)\s{2,}(\S.*?)\s+(-?\d+)\s+\((\w\w)\)\s*(.*)$', l)
        if m: rows.append(P(last=m[3], first=m[4], total=int(m[5]), geo=m[6], team=m[7].strip() or None, id=int(m[2]) if ids else None, lid=int(m[2])))
        elif re.match(r'^\s*\d+\s+\d{1,4}\s+[A-Za-z]', l): miss.append(l)
    return rows, miss
def records(y, d, f):
    ev = C.defaultdict(list); pid = name = geo = None; bad = 0
    for l in text(f):
        m = re.search(r'\bID : *(\d+)', l)
        if m: pid = int(m[1]); continue
        m = re.search(r'\bName : *(.*\S)', l)
        if m: name = m[1]; continue
        m = re.search(r'Geocode : *(\w+)', l)
        if m: geo = m[1]; continue
        m = re.match(r"^\s*(\S.*?\((?:Others?|Math|Soc.*?|Lang.*?|.*?)\))\s+(.*)$", l)
        g = m and game(m[1])
        if not g or not name or 'One Sample' in name: continue
        v = re.findall(r'-?\d+(?:\.\d+)?|\*', m[2]); k = [i for i, x in enumerate(v) if x == '*' or ('.' in x)]
        ints = [int(x) for x in v[:k[0]] if x.isdigit() or x[1:].isdigit()] if k else []
        if k and v[k[0]] != '*' and ints: ints = ints[:-1]          # drop divisor
        if len(ints) < 2 or ints[-1] == 0 and not any(ints): continue
        r, tot = ints[:-1], ints[-1]; n = 4 if g in CUBE or g == 'Propaganda' else 2
        if sum(r) != tot: bad += 1
        r = (r + [None] * 4)[:4]
        if n == 2 and not any(r[2:]): r = r[:2] + [None, None]
        w = name.split(); first, last = (w[0], ' '.join(w[1:])) if len(w) > 1 else (name, '')
        ev[g].append(P(last=last, first=first, geo=geo, id=pid, total=tot, r=r))
    return ev, bad
def y2019(d, f):
    """position-based: wide city/team names overlap neighbouring columns"""
    rows, miss, h = [], [], None
    for ws in parse.lines(f):
        t = [w[2] for w in ws]
        if 'LAST' in t and 'GEO' in t: h = {k: next(w[0] for w in ws if w[2] == k) for k in ('LAST', 'FIRST', 'GEO')}; h['tot'] = next((w[1] for w in ws if w[2] == 'Rounds'), None) or h.get('tot'); continue
        if not h or not (parse.INT.match(t[0]) and len(t) > 4 and parse.INT.match(t[1])): continue
        geo = next((w for w in ws if re.fullmatch(r'[A-Z][A-Z0-9]', w[2]) and abs(w[0] - h['GEO']) < 16), None)
        ints = [w for w in ws if parse.INT.match(w[2])]
        if not geo or len(ints) < 6: miss.append(' '.join(t)); continue
        nm = [w for w in ws[2:] if w[0] < geo[0] - 1]; tail = ints[-4:]
        rows.append(P(last=' '.join(w[2] for w in nm if w[0] < h['FIRST'] - 4), first=' '.join(w[2] for w in nm if w[0] >= h['FIRST'] - 4), geo=geo[2], id=int(t[1]), total=int(tail[0][2]), po=[int(x[2]) for x in tail[1:]]))
    if rows and any(any(x['po']) for x in rows): rows[0]['champ'] = True
    return rows, miss
def job(a):
    y, d = a; out, miss, bad = [], [], 0
    if y == 2014: return y, d, *y2014(), 0
    base = DR / str(y) / d; rec = next(iter(base.rglob('PlayerRecords.pdf')), None)
    if rec:
        ev, bad = records(y, d, rec); return y, d, [event(y, d, g, r) for g, r in ev.items() if len(r) >= 8], [], bad
    for g, _ in GM:
        fs = [f for f in base.rglob('*.pdf') if game(f.parent.name) == g and re.search('indiv', f.name, re.I)]
        if not fs: continue
        r, m = y2019(d, fs[0]) if y == 2019 else points_list(y, d, fs[0], y >= 2016); miss += m
        if len(r) >= 8: out.append(event(y, d, g, r))
    return y, d, out, miss, bad
if __name__ == '__main__':
    todo = [(2014, None)] + [(y, d) for y in (2015, 2016, 2017, 2018, 2019) for d in DIVS]; allev = []
    with F.ProcessPoolExecutor(10) as ex:
        for y, d, ev, miss, bad in ex.map(job, todo):
            allev += ev; print(y, d, 'sumerr', bad, 'miss', len(miss), {e['game'][:4] + (e['div'][0] if y == 2014 else ''): len(e['players']) for e in ev}, miss[:2])
    (ROOT / 'data/modern.json').write_text(json.dumps(allev))
    # cross-check with sweepstakes sheets where the 2023-style layout applies
    for d in DIVS:
        f = next((DR / '2019' / d / 'Sweepstakes').glob('Indiv*.pdf'), None)
        if f:
            s = parse.sweep(f); n = ok = 0
            for e in allev:
                if e['year'] == 2019 and e['div'] == d:
                    for p in e['players']:
                        if p['id'] in s: v = s[p['id']][e['game']]; n += 1; ok += v in (p['total'], p['total'] + 1) or v == 0 >= p['total']
            print('2019', d, 'matches sweepstakes', ok, 'of', n)
