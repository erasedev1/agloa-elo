"""Parse AGLOA result PDFs (data/raw) -> data/parsed.json, with integrity checks."""
import collections, datetime, json, pathlib, re, subprocess
ROOT = pathlib.Path(__file__).resolve().parent
RAW = ROOT / 'data/web/drive'
GAMES = ['Equations', 'On-Sets', 'LinguiSHTIK', 'Propaganda', 'Presidents', 'Current Events', 'Theme']
INT = re.compile(r'^-?\d+$')

def lines(pdf):
    out = subprocess.run(['pdftotext', '-tsv', str(pdf), '-'], capture_output=True, text=True).stdout
    words = []
    for r in out.splitlines()[1:]:
        c = r.split('\t', 11)
        if len(c) == 12 and c[0] == '5':
            words.append((int(c[1]), float(c[7]) + float(c[9]) / 2, float(c[6]), float(c[6]) + float(c[8]), c[11]))
    words.sort()
    cur = []
    for w in words:
        if cur and (w[0] != cur[0][0] or w[1] - cur[0][1] > 4):
            yield sorted(x[2:] for x in cur); cur = []
        cur.append(w)
    if cur: yield sorted(x[2:] for x in cur)

def header(ws):
    t = [w[2] for w in ws]
    if t[:2] != ['Rank', 'ID'] or 'Total' not in t: return None
    i = t.index('Total')
    h = {'kind': 'ind' if 'LAST' in t else 'team', 'rounds': [(w[0] + w[1]) / 2 for w in ws[i-4:i]],
         'total': (ws[i][0] + ws[i][1]) / 2, 'geo': ws[t.index('GEO')][:2]}
    if h['kind'] == 'ind':
        h['first'] = ws[t.index('FIRST')][0]; h['team'] = ws[t.index('Team')][0]
    return h

def parse(pdf):
    h = None; section = None; stamp = None; ind, teams, bad = [], [], []
    for ws in lines(pdf):
        txt = ' '.join(w[2] for w in ws)
        m = re.search(r'as of (\S+ \S+)', txt)
        if m and not stamp: stamp = datetime.datetime.strptime(m[1], '%m/%d/%Y %I:%M:%S%p')
        m = re.match(r'Section: ?(\w*)', txt)
        if m: section = m[1]; continue
        nh = header(ws)
        if nh: h = nh; continue
        if not h or len(ws) < 4 or not INT.match(ws[0][2]) or not (INT.match(ws[1][2]) or ws[1][2].startswith('###')): 
            if h and not re.search(r'AGLOA|Standings|^Page', txt): bad.append(txt)
            continue
        # numeric columns: assign each integer right of GEO and left of Team to its nearest header column
        cols = h['rounds'] + [h['total']]
        step = cols[1] - cols[0]
        vals = [None] * 5; used = set()
        for i, w in enumerate(ws[2:], 2):
            mid = (w[0] + w[1]) / 2
            if INT.match(w[2]) and mid > cols[0] - step * .7 and mid < cols[4] + step * .7 \
               and not (h['kind'] == 'ind' and w[0] > h['team'] - 3):
                k = min(range(5), key=lambda j: abs(cols[j] - mid))
                if vals[k] is None: vals[k] = int(w[2]); used.add(i)
        left = [w for i, w in enumerate(ws) if i > 1 and i not in used]
        rank, pid = int(ws[0][2]), int(ws[1][2]) if INT.match(ws[1][2]) else None  # '#####' = ID column overflow in the PDF
        gm = next((w for w in left if re.fullmatch(r'[A-Z][A-Z0-9]', w[2]) and abs(w[0] - h['geo'][0]) < 14), None)
        geo = gm[2] if gm else None
        rec = dict(rank=rank, id=pid, geo=geo, r=vals[:4], total=vals[4])
        if h['kind'] == 'team':
            rec['name'] = ' '.join(w[2] for w in left if w is not gm and w[0] < cols[0] - 5); rec['section'] = section
            teams.append(rec)
        else:
            nm = [w for w in left if w is not gm and w[0] < h['geo'][0] - 3]
            rec['last'] = ' '.join(w[2] for w in nm if w[0] < h['first'] - 6)
            rec['first'] = ' '.join(w[2] for w in nm if w[0] >= h['first'] - 6)
            rec['team'] = ' '.join(w[2] for w in left if w is not gm and w[0] > cols[4])
            ind.append(rec)
        if sum(v or 0 for v in vals[:4]) != (vals[4] or 0): bad.append('SUM ' + txt)
    return dict(stamp=stamp, ind=ind, teams=teams, bad=bad)

def sweep(pdf):
    out = []
    for ws in lines(pdf):
        t = [w[2] for w in ws]
        nums = [x.replace(',', '') for x in t]
        k = 1 if len(nums) > 1 and INT.match(nums[1]) else 0  # unplaced rows lack a place number
        tail = nums[-13:]
        if len(t) > 14 and INT.match(nums[0]) and all(re.fullmatch(r'-?[\d.]+', x) for x in tail):
            # W E O A(sw) C(sw) M(sw) L P(sw) Total
            if INT.match(nums[k]): out.append((int(nums[k]), dict(zip(
                ['W','Equations','On-Sets','Theme','a','Current Events','c','Presidents','m','LinguiSHTIK','Propaganda','p','Total'], map(float, tail)))))
    return dict(out)

def main():
    events = []; total_bad = 0
    for year in range(2022, 2027):
        for div in ['Elementary', 'Middle', 'Junior', 'Senior']:
            base = RAW / str(year) / div
            sw = {}
            for f in (base / 'Sweepstakes').glob('*.pdf'):
                if 'team' not in f.name.lower(): sw = sw or sweep(f)
            for g in GAMES:
                best = None
                for f in sorted((base / g).glob('*.pdf')):
                    if 'award' in f.name.lower(): continue
                    p = parse(f); p['file'] = str(f.relative_to(RAW))
                    nr = sum(any(x['r'][i] is not None for x in p['ind']) for i in range(4)); p['nr'] = nr
                    if p['ind'] and (best is None or (nr, p['stamp']) > (best['nr'], best['stamp'])): best = p
                if not best: print('MISSING', year, div, g); continue
                seen = {}
                for x in best['ind']: seen.setdefault(x['id'] or x['first'] + x['last'], x)
                dup = len(best['ind']) - len(seen)
                mism = [(i, x['first'], x['last'], x['total'], sw[i][g]) for i, x in seen.items() if i in sw and sw[i][g] != (x['total'] or 0)]
                miss = [i for i in seen if i not in sw]
                extra = [i for i in sw if sw[i][g] and i not in seen]; noid = [x for x in seen.values() if not x['id']]
                tn = {t['name'] for t in best['teams']}
                noteam = [x['team'] for x in seen.values() if x['team'] not in tn]
                print(f"{year} {div:10} {g:14} n={len(seen):3} rds={best['nr']} teams={len(best['teams']):2} secs={len({t['section'] for t in best['teams']})}"
                      f" dup={dup} bad={len(best['bad'])} sweep:{len(sw)} mism={len(mism)} notInSweep={len(miss)} missingHere={len(extra)} noteam={len(noteam)} nogeo={sum(not x['geo'] for x in seen.values())}")
                for b in best['bad'][:3]: print('     bad:', b[:150])
                for b in mism[:3]: print('     mism:', b)
                for b in noid: print('     no id:', b['first'], b['last'])
                if extra: print('     in sweepstakes but not here:', extra)
                champ = [i for i in sw if sw[i][g] == 25]  # 24 + 1 = won the perfect-score playoff
                events.append(dict(champ=champ, sweep_ids=sorted(sw), year=year, div=div, game=g, date=best['stamp'].isoformat(), file=best['file'], rounds=best['nr'],
                                   players=list(seen.values()), teams=best['teams']))
    (ROOT / 'data/parsed.json').write_text(json.dumps(events))
if __name__ == '__main__': main()
