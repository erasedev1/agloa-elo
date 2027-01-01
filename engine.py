"""AGLOA Elo engine, 1992-2026 (numpy). See README.md for the explanation.

Scale: 400 points = 10:1 odds of beating that opponent in ONE round. Each player holds 8 linked ratings (one per game).
"""
import collections as C, itertools, json, math, pathlib, statistics as S
import numpy as np
import identity
ROOT = pathlib.Path(__file__).resolve().parent
WFF = "WFF 'N PROOF"
GAMES = ['Equations', 'On-Sets', 'LinguiSHTIK', WFF, 'Propaganda', 'Presidents', 'Current Events', 'Theme']
CUBES, READING = GAMES[:4], GAMES[4:]; NG = len(GAMES)
DIVS = ['Elementary', 'Middle', 'Junior', 'Senior']
ROUNDS = {**dict.fromkeys(CUBES, 4), 'Propaganda': 4, 'Presidents': 2, 'Current Events': 2, 'Theme': 2}
YEARS = [y for y in range(1992, 2027) if y not in (2020, 2021)]
LOGIT = 400 / math.log(10); SD1 = LOGIT * math.pi / math.sqrt(6); BASE0 = 1500.
ND = S.NormalDist()
_T = np.linspace(-8, 8, 3201); _PHI = np.array([ND.cdf(t) for t in _T])
phi = lambda z: np.interp(z, _T, _PHI)
qnt = lambda p: np.interp(p, _PHI[800:-800], _T[800:-800])

# ---------- data ----------
def rounds(p, g):
    if not p['r'] or all(x is None for x in p['r']): return None
    zero = g in CUBES or g in ('Presidents', 'Propaganda')
    r = [None if x is None or zero and x == 0 else x for x in p['r'][:ROUNDS[g]]]
    return r if any(x is not None for x in r) else None
def midrank(v):
    """share of the group beaten, ties count half"""
    v = np.asarray(v, float); s = np.sort(v); return (np.searchsorted(s, v, 'left') + np.searchsorted(s, v, 'right')) / 2
class Ev: pass
def build(ev):
    out = []
    for e in ev:
        g = e['game']; sec = {t['name']: t['section'] for t in e['teams'] if t['name']}; rows = []
        for p in e['players']:
            if p.get('pid') is None: continue
            r = rounds(p, g)
            if p['r'] and any(x is not None for x in p['r']) and r is None: continue      # no-show
            if r is None and g in CUBES and p['total'] < 2: continue
            rows.append((p, r))
        x = Ev(); x.y, x.d, x.g, x.k = e['year'], e['div'], g, DIVS.index(e['div']); x.full = e['full']; x.n = len(rows); x.N = max(e['N'], x.n); x.src = rows
        x.pid = np.array([p['pid'] for p, _ in rows]); x.total = np.array([p['total'] for p, _ in rows], float); x.champ = np.array([bool(p['champ']) for p, _ in rows])
        team = [p['team'] or f'#{i}' for i, (p, _) in enumerate(rows)]; x.sec = np.array([sec.get(t) or '' for t in team]); x.R = [r for _, r in rows]
        if g in CUBES:
            nr = np.array([sum(v is not None for v in r) if r else min(4, max(1, p['total'] // 2)) for p, r in rows], float)
            pts = np.array([sum(v for v in r if v is not None) if r else p['total'] for p, r in rows], float)
            x.games = 2 * nr; x.wins = np.clip((pts - 2 * nr) / 2, 0, x.games)
            if x.full:
                tm = np.unique(team, return_inverse=True)[1]; m = tm[:, None] != tm[None, :]
                s = x.sec; m &= (s[:, None] == s[None, :]) | (s[:, None] == '') | (s[None, :] == '')
                np.fill_diagonal(m, False); x.opp = m / np.maximum(1, m.sum(1, keepdims=True))
            perf = (x.total == 24) & (True if x.champ.any() else False); po = np.zeros((x.n, x.n))
            for i in np.flatnonzero(perf): js = np.flatnonzero(perf & (~x.champ if x.champ[i] else x.champ)); po[i, js[js != i]] = 1
            x.po = po / np.maximum(1, po.sum(1, keepdims=True)) if po.any() else None
        else:
            if x.full and all(r is not None for r in x.R):
                x.pct = []
                for k in range(ROUNDS[g]):
                    i = np.array([j for j, r in enumerate(x.R) if r[k] is not None])
                    if len(i) > 5: x.pct.append((i, midrank([x.R[j][k] for j in i]) / len(i)))
                x.per = 1
            else:       # only totals known: one observation worth all the rounds
                below = x.N - x.n if not x.full else 0
                x.pct = [(np.arange(x.n), (midrank(x.total) + below) / x.N)]; x.per = ROUNDS[g]
        out.append(x)
    return out

# ---------- constants measured from the data ----------
def measure(D):
    def rcorr(g):
        num = w = 0
        for x in D:
            if x.g != g or not x.full: continue
            for i, j in itertools.combinations(range(ROUNDS[g]), 2):
                v = [(r[i], r[j]) for r in x.R if r and r[i] is not None and r[j] is not None]
                if len(v) > 20: num += np.corrcoef(np.array(v).T)[0, 1] * len(v); w += len(v)
        return num / w
    rc = {g: rcorr(g) for g in GAMES}; rng = np.random.default_rng(1)
    def sim(t, n=45, reps=4000):        # round-to-round correlation at three-player tables if skill spread is t
        sk = rng.normal(0, t, (reps, n)); pts = []
        for _ in range(2):
            o = rng.permuted(np.tile(np.arange(n), (reps, 1)), axis=1); pf = np.take_along_axis(sk + rng.normal(0, SD1, sk.shape), o, 1).reshape(reps, -1, 3)
            q = np.empty((reps, n)); np.put_along_axis(q, o, pf.argsort(2).argsort(2).reshape(reps, n).astype(float), 1); pts.append(q.ravel())
        return np.corrcoef(*pts)[0, 1]
    tau = {g: SD1 * math.sqrt(rc[g] / (1 - rc[g])) for g in READING}; grid = np.arange(100, 420, 20); sg = [sim(t) for t in grid]
    for g in CUBES: tau[g] = float(np.interp(rc[g], sg, grid))
    rel = {g: ROUNDS[g] * rc[g] / (1 + (ROUNDS[g] - 1) * rc[g]) for g in GAMES}
    z = C.defaultdict(dict); div = {}
    for x in D:
        if x.full:
            v = (x.total - x.total.mean()) / x.total.std()
            for p, q in zip(x.pid, v): z[x.y, p][x.g] = q; div[x.y, p] = x.d
    rho, st = {}, {}
    for a, b in itertools.combinations(GAMES, 2):
        v = [(q[a], q[b]) for q in z.values() if a in q and b in q]; rho[a, b] = rho[b, a] = np.corrcoef(np.array(v).T)[0, 1] / math.sqrt(rel[a] * rel[b])
    for g in GAMES:
        v = [(q[g], z[y + 1, p][g]) for (y, p), q in z.items() if g in q and g in z.get((y + 1, p), {}) and div[y, p] == div[y + 1, p]]
        st[g] = min(1., np.corrcoef(np.array(v).T)[0, 1] / rel[g])
    form = {g: (1 - st[g]) * tau[g] ** 2 for g in GAMES}; lasting = {g: math.sqrt(st[g]) * tau[g] for g in GAMES}
    rho = {k: min(.97, v / math.sqrt(st[k[0]] * st[k[1]])) for k, v in rho.items()}
    # share of a division's players who enter each game, from years that print everyone
    ent = {}; sz_ = C.Counter((y, d) for (y, p), d in div.items())
    for g in GAMES:
        ent[g] = []
        for d in DIVS:
            a = [(x.n, sz_[x.y, d]) for x in D if x.g == g and x.d == d and x.full and x.y <= 2019]; ent[g].append(sum(u for u, _ in a) / max(1, sum(v for _, v in a)))
    return dict(enter=ent, rc=rc, rel=rel, tau=lasting, form=form, rho=rho, stability=st)
def cov(M):
    k = 1.
    while True:
        R = np.array([[1. if a == b else k * M['rho'][a, b] for b in GAMES] for a in GAMES])
        if np.linalg.eigvalsh(R)[0] > .02: break
        k -= .01
    t = np.array([M['tau'][g] for g in GAMES]); return R * np.outer(t, t)

# ---------- rating ----------
def default_params(M):
    return expand(M, dict(drift=.02, cw=.5, fit={t: dict(new=[-.3] * 4, stay=[.1] * 4, rise=[0., -.3, -.3, -.2]) for t in ('cube', 'reading')}))
def expand(M, par, flat=False):
    """fit holds, per division and in units of skill spread relative to the division average:
    new = where newcomers start, stay = yearly change of a returner, rise = change on moving up a division.
    Gap between divisions = (ordinary yearly growth) - (apparent change on moving up)."""
    sz = np.array([M['tau'][g] for g in GAMES])
    par['enter'] = [M['enter'][g] for g in GAMES]
    for n in ('base', 'new', 'stay', 'rise'): par[n] = np.zeros((4, NG))
    for j, g in enumerate(GAMES):
        f = par['fit']['cube' if g in CUBES else 'reading']; gap = [0.] + [(f['stay'][d-1] + f['stay'][d]) / 2 - f['rise'][d] for d in (1, 2, 3)]
        if flat: gap = [0.] * 4
        par['base'][:, j] = BASE0 + (np.cumsum(gap) - gap[1]) * sz[j]; f['gap'] = gap
        for n in ('new', 'stay', 'rise'): par[n][:, j] = np.array(f[n]) * sz[j]
    return par
def run(D, M, par, upto=2026, passes=4, keep=False):
    Cv = cov(M); form = [M['form'][g] for g in GAMES]; npl = 1 + max(int(x.pid.max()) for x in D)
    m = np.zeros((npl, NG)); P = np.zeros((npl, NG, NG)); ly = np.zeros(npl, int); ld = np.zeros(npl, int); hist = {}; stats = []; pri = {}
    for y in [y for y in YEARS if y <= upto]:
        evs = [x for x in D if x.y == y]; div = {}
        for x in evs:
            for p in x.pid: div[int(p)] = x.k
        ids = np.array(sorted(div)); k = np.array([div[i] for i in ids]); loc = np.full(npl, -1); loc[ids] = np.arange(len(ids))
        old = ly[ids] > 0; gap = np.where(old, y - ly[ids], 0)
        rose = old & (k == ld[ids] + 1)
        shift = np.where(rose[:, None], par['base'][k] - par['base'][ld[ids]] + par['rise'][k] + par['stay'][k] * (gap[:, None] - 1), par['stay'][k] * gap[:, None])
        m0 = np.where(old[:, None], m[ids] + shift, par['base'][k] + (par['new'][k] if y > YEARS[0] else 0))
        P0 = np.where(old[:, None, None], P[ids] + (par['drift'] * gap)[:, None, None] * Cv, Cv); I0 = np.linalg.inv(P0)
        kind = np.where(~old, 'new', np.where(k == ld[ids], 'stay', np.where(k == ld[ids] + 1, 'rise', 'other')))
        mu, V = m0, P0
        for it in range(passes):        # everyone in a tournament is rated simultaneously
            W = np.zeros_like(m0); Y = np.zeros_like(m0)
            for x in evs:
                j = GAMES.index(x.g); i = loc[x.pid]; R = mu[i, j]; va = V[i, j, j]; b = par['base'][x.k, j]; t2 = M['tau'][x.g] ** 2 + form[j]
                if x.g in CUBES:
                    w = par['cw'] * x.games
                    if x.full:
                        att = 1 / (LOGIT * np.sqrt(1 + 3 * va / (math.pi * LOGIT) ** 2)); q = 1 / (1 + np.exp(np.clip((R[None, :] - R[:, None]) * att[None, :], -50, 50)))
                        E = (q * x.opp).sum(1); F = (q * (1 - q) * att[None, :] ** 2 * x.opp).sum(1)
                    else:               # only the top finishers are printed: opponents are a typical field of that division
                        a = 1 / (LOGIT * math.sqrt(1 + 3 * t2 / (math.pi * LOGIT) ** 2)); E = 1 / (1 + np.exp((b - R) * a)); F = E * (1 - E) * a * a
                    grad = w * (x.wins / x.games - E) / LOGIT; info = w * F
                    if x.po is not None:
                        has = x.po.sum(1) > 0; q = (x.po / (1 + np.exp(np.clip((R[None, :] - R[:, None]) / LOGIT, -50, 50)))).sum(1)
                        grad = grad + has * par['cw'] * (x.champ - q) / LOGIT; info = info + has * par['cw'] * q * (1 - q) / LOGIT ** 2
                    yv = R + grad / info; var = 1 / info + form[j]; ii = i
                else:
                    s1 = SD1 ** 2 / x.per
                    if x.full:
                        sd = np.sqrt(va + s1); xs = np.linspace(R.min() - 900, R.max() + 900, 61); cdf = phi((xs[:, None] - R[None, :]) / sd[None, :]).mean(1)
                        f = lambda p: np.interp(p, cdf, xs)
                    else: sdv = math.sqrt(t2 + s1); f = lambda p: b + sdv * qnt(p)
                    tot = np.zeros(x.n); c = np.zeros(x.n)
                    for idx, p in x.pct: tot[idx] += f(np.minimum(p, 1 - .25 / x.N)); c[idx] += 1
                    ok = c > 0; ii = i[ok]; yv = tot[ok] / c[ok]; var = s1 / c[ok] + form[j]
                W[ii, j] += 1 / var; Y[ii, j] += yv / var
                if not x.full:          # not on the printed list: either did not enter, or entered and finished below the cutoff
                    out = np.flatnonzero((k == x.k) & ~np.isin(np.arange(len(ids)), i)); s1 = SD1 ** 2 / ROUNDS[x.g]; pe = par['enter'][j][x.k]
                    cut = b + math.sqrt(t2 + s1) * qnt(1 - min(.98, x.n / x.N)); sd = np.sqrt(s1 + form[j] + V[out, j, j]); z = (mu[out, j] - cut) / sd
                    grad = -pe * np.exp(-z * z / 2) / math.sqrt(2 * math.pi) / sd / (1 - pe * phi(z)); info = grad ** 2
                    W[out, j] += info; Y[out, j] += info * mu[out, j] + grad
            V = np.linalg.inv(I0 + W[:, :, None] * np.eye(NG)); mu = np.einsum('nij,nj->ni', V, np.einsum('nij,nj->ni', I0, m0) + Y)
        full = {x.g for x in evs if x.full}
        if full:
            for j, g in enumerate(GAMES):
                o = W[:, j] > 0; e = Y[o, j] / W[o, j] - m0[o, j]; w = 1 / (1 / W[o, j] + P0[o, j, j]); stats.append((y, g, k[o], kind[o], e, w, mu[o, j]))
        if keep: pri[y] = (loc, m0, P0, kind)
        m[ids] = mu; P[ids] = V; ly[ids] = y; ld[ids] = k
        hist[y] = (ids, mu, V)
    return dict(hist=hist, stats=stats, pri=pri)
def calibrate(D, M, par, upto=2026, iters=40, tol=.01, log=False):
    """Make newcomers, returners and risers each unbiased within every division, with each division's average held fixed.
    Uses years that print the whole field; pooled over the cube games and over the reading games."""
    for it in range(iters):
        expand(M, par, flat=True); acc = C.defaultdict(lambda: np.zeros(2)); lev = C.defaultdict(list); big = 0
        for y, g, k, kd, e, w, post in run(D, M, par, upto, passes=3)['stats']:
            t = 'cube' if g in CUBES else 'reading'; s = M['tau'][g]
            if y < 2008: continue
            for d in range(4):
                q = k == d
                if q.sum() > 5: lev[t, d].append((post[q].mean() - BASE0) / s)
                for n in ('new', 'stay', 'rise'): q = (kd == n) & (k == d); acc[t, d, n] += [(e[q] * w[q]).sum() * s, w[q].sum() * s * s]
        for t, f in par['fit'].items():
            for d in range(4):
                tot = sum(acc[t, d, n] for n in ('new', 'stay', 'rise')); mid = tot[0] / tot[1]; L = float(np.mean(lev[t, d]))
                for n in ('new', 'stay', 'rise'):
                    if n == 'rise' and not d: continue
                    v = acc[t, d, n][0] / acc[t, d, n][1] - mid; f[n][d] += float(.8 * v - .4 * L); big = max(big, abs(v), abs(L))
        if log and it % 5 == 4: print(f'  calibration step {it + 1}: largest bias {big:.3f} SD', flush=True)
        if big < tol: break
    expand(M, par); par['steps'] = it + 1; par['residual'] = float(big); return par

# ---------- out-of-sample check ----------
def evaluate(D, M, par, years):
    """Before each season, predict who outscores whom from earlier seasons only. Returning players, same event (same section for cubes)."""
    res = run(D, M, par, max(years), keep=True); out = C.defaultdict(lambda: np.zeros(6)); cal = np.zeros((5, 3)); z = {}
    for x in D:
        if x.full:
            for p, v in zip(x.pid, midrank(x.total) / x.n): z[x.y, int(p), x.g] = v
    for x in D:
        if x.y not in years or not x.full: continue
        loc, m0, P0, kind = res['pri'][x.y]; j = GAMES.index(x.g); i = loc[x.pid]; ret = np.flatnonzero(kind[i] != 'new'); a, b = np.triu_indices(len(ret), 1); a, b = ret[a], ret[b]
        ok = x.total[a] != x.total[b]
        if x.g in CUBES: ok &= x.sec[a] == x.sec[b]
        a, b = a[ok], b[ok]; ia, ib = i[a], i[b]; py = {2022: 2019}.get(x.y, x.y - 1)
        p = phi((m0[ia, j] - m0[ib, j]) / np.sqrt(P0[ia, j, j] + P0[ib, j, j] + 2 * SD1 ** 2 / ROUNDS[x.g] + 2 * M['form'][x.g])); w = x.total[a] > x.total[b]
        last = np.array([z.get((py, int(q), x.g), np.nan) for q in x.pid]); la, lb = last[a], last[b]; c = ~np.isnan(la) & ~np.isnan(lb) & (la != lb); hit = (p > .5) == w
        out[x.g] += [len(p), -np.log(np.clip(np.where(w, p, 1 - p), 1e-9, 1)).sum(), hit.sum(), c.sum(), ((la > lb) == w)[c].sum(), hit[c].sum()]
        q = np.where(p >= .5, p, 1 - p); bin_ = np.minimum(4, ((q - .5) * 10).astype(int)); np.add.at(cal, bin_, np.stack([np.ones_like(q), q, hit], 1))
    return dict(out), cal
