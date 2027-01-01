"""Out-of-sample test: constants, calibration and the two free settings come from 1992-2019; 2022-2026 is only used for scoring."""
import os; os.environ.setdefault('OMP_NUM_THREADS', '1')
import concurrent.futures as F, itertools, json
import numpy as np, engine as E
DATA = None
def data():
    global DATA
    if DATA is None: ev, _ = E.identity.load(); DATA = E.build(ev)
    return DATA
def fit(a):
    drift, cw = a; D = [x for x in data() if x.y <= 2019]; M = E.measure(D); par = E.default_params(M); par.update(drift=drift, cw=cw); E.calibrate(D, M, par, 2019); return D, M, par
def tune(a):
    D, M, par = fit(a); o, _ = E.evaluate(D, M, par, range(2010, 2020)); t = sum(o.values()); return a, t[1] / t[0], t[2] / t[0]
def test(a):
    D, M, par = fit(a); return E.evaluate(data(), M, par, [2022, 2023, 2024, 2025, 2026])
if __name__ == '__main__':
    data()
    with F.ProcessPoolExecutor(10) as ex:
        r = list(ex.map(tune, itertools.product([.01, .03, .08, .16], [.35, .5, .75])))
        for a, ll, acc in r: print(f'tune 2010-19 drift={a[0]} cw={a[1]} logloss={ll:.4f} acc={acc:.3f}')
        best = min(r, key=lambda t: t[1])[0]; o, cal = ex.submit(test, best).result()
    t = sum(o.values()); print(f'\nTEST 2022-26 {best} pairs={int(t[0])} logloss={t[1]/t[0]:.4f} (coin flip .6931) acc={t[2]/t[0]:.3f} | played same game last season: last finish={t[4]/t[3]:.3f} ratings={t[5]/t[3]:.3f}')
    for g in E.GAMES:
        if g in o: v = o[g]; print(f'  {g:15} pairs={int(v[0]):6} acc={v[2]/v[0]:.3f} | last finish={v[4]/v[3]:.3f} ratings={v[5]/v[3]:.3f}')
    c = [(round(a[1] / a[0], 3), round(a[2] / a[0], 3), int(a[0])) for a in cal]; print('calibration (said, happened, pairs)', c)
    (E.ROOT / 'data/backtest.json').write_text(json.dumps(dict(drift=best[0], cw=best[1], acc=t[2] / t[0], baseline=t[4] / t[3], elo_same=t[5] / t[3], calib=c)))
