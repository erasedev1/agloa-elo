"""Stage 2 for 1992-2014: per-game individual and team tables, split into segments in document order."""
import collections as C, re, sys
from old_sweeps import TXT, COLS, finddiv, num, row as sweep_row
GAME = [("WFF 'N PROOF", r"w[fl1]{1,2}[^a-z]{0,3}n"), ('Equations', r'equ?at'), ('On-Sets', r'on.?.?.?set'), ('Current Events', r'world|event|current'), ('Presidents', r'pres'), ('LinguiSHTIK', r'l[il1]ngu'), ('Propaganda', r'prop')]
def findgame(s):
    for g, r in GAME:
        if re.search(r, s, re.I): return g
IND = re.compile(r"^\W*(?P<head>[\dOIl:;.,()'`\"i!/>_ \-LUCQS]{1,18}?)[\W_]*\s(?P<name>[A-Za-z][A-Za-z.'`\-, ()~_*\"]*?)\s+(?P<pts>-?[\dOolS]{1,3})[.,'`]?\s+(?P<team>\S.*)$")
TEAM = re.compile(r"^\W*[\d.OIl:]{1,5}\W+\s*-?\d{1,4}\W.*?\s\(?([A-Z0-9]{2})\)?\s?[-—]")
def irow(l):
    m = IND.match(l)
    if not m: return None
    p = num(m['pts'])
    if p is None: return None
    ns = [n for n in (num(x) for x in re.findall(r"[\dOIl]+", m['head'])) if n is not None]
    if not ns: return None
    t = m['team'].strip(); g = re.match(r'^\(?([A-Z][A-Z0-9])\)?\s{1,}(\S.*)$', t)
    parts = [x for x in re.split(r'\s{2,}', m['name'].strip()) if x]
    if not re.search(r'[A-Za-z]{2}', m['name']): return None
    return dict(place=ns[0] if len(ns) > 1 else None, id=ns[1] if len(ns) > 1 else ns[0], parts=parts, pts=p, geo=g[1] if g else None, team=g[2] if g else t)
def segments(y):
    segs = []; cur = None
    for pg, page in enumerate((TXT / f'{y}.txt').read_text(errors='replace').split('\f')):
        ls = page.splitlines()
        if sum(sweep_row(l) is not None for l in ls) >= 4: cur = None; continue
        for k, l in enumerate(ls):
            if re.search(r'stan[dl]i', l, re.I):
                ctx = l + ' ' + ' '.join(ls[k+1:k+3]); pl = re.search(r'(\d{2,3})\s*P[lL]\s?A', ctx)
                kind = 'ind' if re.search(r'ind[il1]v', l, re.I) else 'team' if re.search(r'team', l, re.I) else None
                if kind is None: cur = None; continue
                new = dict(kind=kind, pg=pg, game=findgame(l.split(':', 1)[-1]), div=finddiv(l.split('ivision')[-1]) if 'ivision' in l else None, rows=[], miss=[], n=None)
                if cur and cur['kind'] == kind == 'ind' and (new['game'], new['div']) in ((cur['game'], cur['div']), (None, None)) and pg != cur['pg'] and not re.search(r'P\.\s*1', l): cur['pg'] = pg   # continued
                else: cur = new; segs.append(cur)
                continue
            pl = re.search(r'([\d]{2,3})\s*P[lL]\s?[Aa]\s?[yY]', l)
            if cur and pl and not cur['n']: cur['n'] = int(pl[1])
            if not cur: continue
            if cur['kind'] == 'ind':
                r = irow(l)
                if r: r['pg'] = pg; cur['rows'].append(r)
                elif re.search(r'[A-Za-z]{3}', l) and not re.search(r'place|last|page|champion|academic', l, re.I): cur['miss'].append(l)
            elif TEAM.match(l) or re.match(r'^\W*\d{1,3}(\.0)?\s+-?\d{1,4}\S*\s+\d{2,3}\s+\S', l): cur['rows'].append(l)
    return segs
if __name__ == '__main__':
    for y in map(int, sys.argv[1].split(',')):
        print('##', y)
        for s in segments(y): print(f"  p{s['pg']:3} {s['kind']:4} {str(s['div']):10} {str(s['game']):14} rows={len(s['rows']):3} miss={len(s['miss']):2} n={s['n']}", (s['miss'][0].strip()[:70] if s['miss'] else ''))
