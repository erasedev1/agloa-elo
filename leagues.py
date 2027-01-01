"""League code -> league name, learned from the Awards PDFs (which print full names next to winners)."""
import collections as C, json, re
import identity
def learn():
    ev, pl = identity.load(); geo = {}
    for e in ev:
        for p in e['players']: geo.setdefault((e['year'], f"{p['first']} {p['last']}".lower()), p['geo'])
    votes = C.defaultdict(C.Counter)
    for f in (identity.ROOT / 'data/text').rglob('*.txt'):
        if 'award' not in f.name.lower(): continue
        y = int(f.parts[-4][:4])
        for l in f.read_text(errors='replace').splitlines():
            m = re.match(r'\s*\d+\s+\w+\s+-?\d+\s+(.+)', l)
            if not m: continue
            c = re.split(r'\s{2,}', m[1].strip())
            if len(c) >= 2 and (y, c[0].lower()) in geo: votes[geo[y, c[0].lower()]][c[1]] += 1
    return {k: v.most_common(1)[0][0] for k, v in votes.items() if k}
if __name__ == '__main__':
    import sys
    n = learn(); ev, pl = identity.load()
    c = C.Counter(p['geo'] for p in pl); print({k: (n.get(k), v) for k, v in c.most_common()})
