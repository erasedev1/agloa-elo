"""List AGLOA's public Google Drive result folders (2015+) -> data/web/drive.json. Filenames only; fetch.py downloads."""
import concurrent.futures as F, html, json, pathlib, re, subprocess, sys
ROOT = pathlib.Path(__file__).resolve().parent
def top(page):
    out = {}
    for m in re.finditer(r'href="https://drive\.google\.com/drive/folders/([\w-]+)([^"]*)"', page):
        y = re.findall(r'>\s*(20\d\d)\s*<', page[:m.start()])[-1]; rk = re.search(r'resourcekey=([\w-]+)', m[2]); out[int(y)] = (m[1], rk and rk[1])
    return out
def ls(a):
    fid, rk, path = a
    u = f'https://drive.google.com/embeddedfolderview?id={fid}' + (f'&resourcekey={rk}' if rk else '')
    s = subprocess.run(['curl', '-sSL', '-m', '40', '--retry', '2', u], capture_output=True, text=True).stdout
    d, f = [], []
    for href, t in re.findall(r'<a href="([^"]+)".*?class="flip-entry-title">(.*?)</div>', s, re.S):
        t = html.unescape(t).replace('/', '_').replace('..', '_'); href = html.unescape(href); rk2 = re.search(r'resourcekey=([\w-]+)', href); rk2 = rk2 and rk2[1]
        m = re.search(r'/folders/([\w-]+)', href)
        if m: d.append((m[1], rk2, path + [t])); continue
        m = re.search(r'/d/([\w-]+)', href) or re.search(r'id=([\w-]+)', href)
        if m: f.append(dict(id=m[1], rk=rk2, path=path + [t], href=href))
    return d, f, len(s)
if __name__ == '__main__':
    t = top(pathlib.Path(sys.argv[1]).read_text()); todo = [(i, rk, [str(y)]) for y, (i, rk) in t.items()]; files = []
    with F.ThreadPoolExecutor(10) as ex:
        while todo:
            nxt = []
            for a, (d, f, n) in zip(todo, ex.map(ls, todo)):
                if not d and not f: print('EMPTY', a, n)
                nxt += d; files += f
            todo = nxt
    (ROOT / 'data/web/drive.json').write_text(json.dumps(files, indent=0))
    import collections; print(collections.Counter(f['path'][0] for f in files)); print(collections.Counter(f['path'][-1].rsplit('.')[-1].lower() for f in files))
