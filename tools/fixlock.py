"""Make a Cargo.lock usable by an old cargo: downgrade every locked crate whose manifest that
cargo can't read (usually edition 2024 crates that don't declare rust-version, which cargo's
MSRV-aware resolver therefore can't avoid).

Loop: old `cargo fetch` -> unreadable manifest <name>-<ver> -> newest older version of <name>
that the dependency graph accepts (`cargo update --precise` with the newest cargo); if none,
downgrade the crates that require it instead.

usage (library): fix(project_dir, old_env, new_env)
"""
import json, os, re, subprocess, urllib.request

_INDEX = 'https://index.crates.io/'
_cache = {}


def _index_path(name):
    n = name.lower()
    if len(n) <= 2:
        return f'{len(n)}/{n}'
    if len(n) == 3:
        return f'3/{n[0]}/{n}'
    return f'{n[:2]}/{n[2:4]}/{n}'


def versions(name):
    if name not in _cache:
        data = urllib.request.urlopen(_INDEX + _index_path(name), timeout=60).read().decode()
        vs = [json.loads(l) for l in data.splitlines() if l.strip()]
        _cache[name] = [v['vers'] for v in vs if not v.get('yanked')]
    return _cache[name]


def _key(v):
    core, _, pre = v.partition('-')
    nums = [int(x) if x.isdigit() else 0 for x in core.split('.')[:3]]
    return nums + [0 if pre else 1]


def _compatible(a, b):
    """same caret-compatibility class (cargo's default ^ requirement)"""
    pa, pb = _key(a)[:3], _key(b)[:3]
    if pa[0] != pb[0]: return False
    if pa[0] == 0:
        if pa[1] != pb[1]: return False
        if pa[1] == 0: return pa[2] == pb[2]
    return True


def _run(cmd, cwd, env):
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace')


def _bad_manifest(stderr):
    m = re.search(r'failed to parse manifest at\s+`([^`]+)`', stderr)
    if not m:
        return None
    d = os.path.basename(os.path.dirname(m.group(1)))
    mm = re.match(r'^(.+?)-(\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.+-]*)?)$', d)
    return (mm.group(1), mm.group(2)) if mm else None


def _downgrade(proj, new_env, name, ver):
    for c in sorted((v for v in versions(name) if _key(v) < _key(ver) and _compatible(v, ver) and '-' not in v),
                    key=_key, reverse=True):
        r = _run(['cargo', 'update', '-q', '-p', f'{name}@{ver}', '--precise', c], proj, new_env)
        if r.returncode == 0:
            return c
    return None


def _dependents(proj, new_env, name, ver):
    r = _run(['cargo', 'tree', '-q', '-i', f'{name}@{ver}', '-e', 'normal,build', '--target', 'all',
              '--depth', '1', '--prefix', 'none'], proj, new_env)
    out = []
    for l in r.stdout.splitlines()[1:]:
        m = re.match(r'^(\S+) v(\S+)', l.strip())
        if m and m.group(1) != 'kitchen':
            out.append((m.group(1), m.group(2)))
    return out


def _lock_v3(proj):
    p = os.path.join(proj, 'Cargo.lock')
    s = open(p).read()
    open(p, 'w').write(re.sub(r'(?m)^version = 4$', 'version = 3', s))


def fix(proj, old_env, new_env, v3=True, limit=150, log=print):
    stuck = set()
    for _ in range(limit):
        if v3: _lock_v3(proj)
        r = _run(['cargo', 'fetch'], proj, old_env)
        if r.returncode == 0:
            return True
        bad = _bad_manifest(r.stderr)
        if not bad:
            log('fixlock: unhandled error: ' + r.stderr.strip().splitlines()[-1][:300])
            return False
        name, ver = bad
        new = _downgrade(proj, new_env, name, ver)
        if new:
            log(f'fixlock: {name} {ver} -> {new}')
            continue
        progressed = False
        for dn, dv in _dependents(proj, new_env, name, ver):
            nd = _downgrade(proj, new_env, dn, dv)
            if nd:
                log(f'fixlock: {name} {ver} has no usable older version; {dn} {dv} -> {nd}')
                progressed = True
                break
        if not progressed:
            if (name, ver) in stuck:
                log(f'fixlock: giving up on {name} {ver}')
                return False
            stuck.add((name, ver))
    return False
