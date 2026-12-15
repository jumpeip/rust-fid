"""Download official rust-std packages (data only) and extract their rlibs.
usage: python -I tools/fetch_std.py 1.60 1.99 [--target x86_64-pc-windows-msvc]"""
import argparse, hashlib, io, os, sys, tarfile, urllib.request, lzma

ap = argparse.ArgumentParser()
ap.add_argument('first'); ap.add_argument('last')
ap.add_argument('--target', default='x86_64-pc-windows-msvc')
ap.add_argument('--out', default=os.path.join(os.path.dirname(__file__), '..', 'corpus', 'rust-std'))
a = ap.parse_args()
lo, hi = int(a.first.split('.')[1]), int(a.last.split('.')[1])
for minor in range(lo, hi + 1):
    ver = f'1.{minor}.0'
    dst = os.path.join(a.out, ver, a.target)
    if os.path.isdir(dst) and any(f.endswith('.rlib') for f in os.listdir(dst)):
        print(ver, 'present'); continue
    name = f'rust-std-{ver}-{a.target}.tar.xz'
    url = f'https://static.rust-lang.org/dist/{name}'
    try:
        data = urllib.request.urlopen(url, timeout=120).read()
        want = urllib.request.urlopen(url + '.sha256', timeout=60).read().split()[0].decode()
    except Exception as e:
        print(ver, 'FAILED', e); continue
    got = hashlib.sha256(data).hexdigest()
    if got != want:
        print(ver, 'SHA256 MISMATCH', got, want); continue
    os.makedirs(dst, exist_ok=True)
    n = 0
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:xz') as t:
        for m in t.getmembers():
            if m.isfile() and m.name.endswith('.rlib') and '/lib/rustlib/' in m.name:
                open(os.path.join(dst, os.path.basename(m.name)), 'wb').write(t.extractfile(m).read())
                n += 1
    print(ver, f'{len(data)>>20} MB, {n} rlibs', flush=True)
