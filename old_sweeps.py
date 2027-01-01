"""Stage 1 for 1992-2014: pull the sweepstakes tables (all scores per player) out of the yearly PDFs."""
import collections as C, pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parent
TXT = ROOT / 'data/web/old_text'
COLS = ["WFF 'N PROOF", 'Equations', 'On-Sets', 'Current Events', 'Presidents', 'LinguiSHTIK', 'Propaganda']   # W E O A M L P
DIV = [('Senior', r'S[ec]n[il1]or|SENIOR'), ('Junior', r'J[uo]n[il1]or|JUNIOR'), ('Middle', r'M[il1]ddl|MIDDLE'), ('Elementary', r'E[l1]ement|ELEMENT')]
def finddiv(s):
    for d, r in DIV:
        if re.search(r, s, re.I): return d
def num(t):
    """OCR-tolerant integer"""
    t = t.strip("'`.,:;|_*()[]{}~\"").replace('O', '0').replace('o', '0').replace('Q', '0').replace('l', '1').replace('I', '1').replace('S', '5').replace('B', '8').replace('~', '-').replace('—', '-')
    return int(t) if re.fullmatch(r'-?\d{1,3}', t) else None
TOTAL = re.compile(r'(\d{1,3}[.,]\s?\d{2,3}|\d{1,3}|[.\dOolIS]{2,7})\S?\s*$')
def row(l):
    """-> (place, id, name, geo, [7 scores], total) or None"""
    l = re.sub(r'(?<=\d)\.(?=\d{2}\s+\d)', ' ', l)          # '0.24 0' = '0 24 0'
    m = re.match(r'^(.*?[A-Za-z].*?)((?:\s+[-~]?[\dOoQlISB]{1,4}[.,\'`]?){7})\s+(\d{1,3}(?:[.,]\s?\d{1,3})?)\D{0,3}$', l)
    if not m: return None
    sc = [num(x) for x in m[2].split()]
    if None in sc or any(s > 26 for s in (sc[0], sc[1], sc[2], sc[5])): return None
    h = m[1]; mm = re.match(r"^\W*(\d{1,3}|[:;.\dOIl]{1,3})?\W*\s+(\d{2,4}|[\dOIl]{2,3})\W*\s+(.*)$", h) or re.match(r"^\W*()(\d{2,3})\W*\s+(.*)$", h)
    if mm: pl, i, rest = mm[1], num(mm[2]), mm[3]
    else: pl, i, rest = None, None, re.sub(r'^[\W\d]+', '', h)
    pl = num(pl) if pl else None
    g = re.search(r'\s\(?([A-Z][A-Z0-9])\)?\s*(?:[-—].*)?$', rest)
    geo = g[1] if g else None; name = rest[:g.start()] if g else rest
    return pl, i, name.strip(), geo, sc, float(re.sub(r'[, ]+', '.', m[3]).replace('..', '.'))
def extract(y):
    out = []; div = None; miss = []
    for pg, page in enumerate((TXT / f'{y}.txt').read_text(errors='replace').split('\f')):
        ls = page.splitlines(); got = [(l, row(l)) for l in ls]; n = sum(r is not None for _, r in got)
        if n < 4: continue
        for l, r in got:
            if r:
                out.append((pg, div, *r))
            else:
                if re.search(r'stan[dl]', l, re.I) and not re.search('indiv|team', l, re.I): div = finddiv(l) or div
                if re.search(r'[A-Za-z]{3}.*\d.*\d.*\d.*\d', l) and not re.search('stand|page|place|plc', l, re.I): miss.append(l)
    return out, miss
if __name__ == '__main__':
    for y in range(1992, 2015):
        o, miss = extract(y); pgs = C.OrderedDict()
        for r in o: pgs.setdefault(r[0], [0, r[2], r[1]])[0] += 1
        print(y, len(o), 'rows; unparsed', len(miss), 'noid', sum(r[3] is None for r in o), 'nogeo', sum(r[5] is None for r in o), '| divs', dict(C.Counter(r[1] for r in o)), 'pages', list(pgs)[0], '-', list(pgs)[-1])
        for l in miss[:int(sys.argv[1]) if len(sys.argv) > 1 else 0]: print('      ', l.strip()[:110])
