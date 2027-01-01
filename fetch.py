"""Download every PDF/XLS result file listed in data/web/drive.json -> data/web/drive/<year>/... (skips tournament-software files)."""
import concurrent.futures as F, json, pathlib, subprocess
ROOT = pathlib.Path(__file__).resolve().parent / 'data/web'
def get(x):
    p = ROOT / 'drive' / pathlib.Path(*x['path'])
    if p.exists() and p.stat().st_size > 500: return 'have'
    p.parent.mkdir(parents=True, exist_ok=True)
    u = f"https://drive.usercontent.google.com/download?id={x['id']}&export=download&confirm=t" + (f"&resourcekey={x['rk']}" if x['rk'] else '')
    subprocess.run(['curl', '-sSL', '-m', '60', '--retry', '3', '--retry-all-errors', '-o', str(p), u], capture_output=True)
    ok = p.exists() and p.read_bytes()[:4] == b'%PDF'
    if not ok and p.exists(): p.unlink()
    return 'ok' if ok else 'FAIL ' + '/'.join(x['path'])
if __name__ == '__main__':
    fs = [x for x in json.loads((ROOT / 'drive.json').read_text()) if x['path'][-1].lower().endswith('.pdf') and 'agames' not in x['path']]
    with F.ThreadPoolExecutor(12) as ex: r = list(ex.map(get, fs))
    print(len(fs), r.count('ok'), 'downloaded', r.count('have'), 'already here'); print('\n'.join(x for x in r if x.startswith('FAIL')))
