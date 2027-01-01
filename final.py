"""Measure constants, calibrate, and save the finished model to data/model.json"""
import json
import engine as E
def main():
    ev, _ = E.identity.load(); D = E.build(ev); M = E.measure(D); bt = json.loads((E.ROOT / 'data/backtest.json').read_text())
    par = E.default_params(M); par.update(drift=bt['drift'], cw=bt['cw']); E.calibrate(D, M, par, log=True)
    M['rho'] = {f'{a}|{b}': v for (a, b), v in M['rho'].items()}
    (E.ROOT / 'data/model.json').write_text(json.dumps(dict(M=M, par=par), indent=1, default=lambda a: a.tolist()))
    print(par['steps'], par['residual'], {t: {k: [round(x, 2) for x in v] for k, v in f.items()} for t, f in par['fit'].items()})
    print('division averages', par['base'].round().tolist())
    print({g[:5]: round(v) for g, v in M['tau'].items()}, {g[:5]: round(v ** .5) for g, v in M['form'].items()})
if __name__ == '__main__': main()
