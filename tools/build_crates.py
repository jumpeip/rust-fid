"""Build the crates/kitchen sample programs with one toolchain for one target and write, per
program and profile, work/crates[-<target>]/<bin>-<profile>-<rustc>.<exe|elf> + .syms + .json for
tools/build_fid.ps1.

The .syms keeps every function that came from a third-party crate (including bundled C code such
as SQLite, zstd, ring) or that the program instantiated from generic library code
(Vec<u8>::reserve, drop_glue<reqwest::Client>, ...). Dropped: std's own precompiled code (already
in the std libraries), the C runtime / libc, and anything of the sample program itself.

  *-windows-msvc : cargo rustc + link.exe /MAP, attribution by the map's object/library column
  other targets  : cargo-zigbuild (zig as C compiler and linker); functions from the binary's
                   symbol table, minus the names that toolchain's precompiled std defines, minus
                   C names that no crate's build-script output defines

Each toolchain gets its own copy of the project (work/kitchen-<toolchain>) whose Cargo.lock is
resolved by cargo's MSRV-aware resolver, so older compilers get crate versions they can build.
Programs that still don't build with a toolchain are skipped and listed.

usage: python -I tools/build_crates.py [--toolchain 1.80.0] [--target x86_64-unknown-linux-gnu]
         [--profiles release,small] [--bins kitchen_crypto,...]
"""
import argparse, glob, json, os, re, shutil, struct, subprocess, sys
sys.path.insert(0, os.path.dirname(__file__))
import msvcenv, names, rlib, elfsyms, coffsyms, pedwarf, fixlock, ttindex

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
KITCHEN = os.path.join(ROOT, 'crates', 'kitchen')
OLD_RUSTUP = os.path.join(ROOT, 'work', 'rustup-home')
ZIG_DIR = glob.glob(os.path.join(ROOT, 'work', 'tools', 'zig-x86_64-windows-*'))
ZIGBUILD = os.path.join(ROOT, 'work', 'tools', 'cargo-zigbuild', 'bin', 'cargo-zigbuild.exe')
GROUPS = {   # bin -> (what it exercises, shown as the Function ID library name; OS)
    'kitchen_net_async': ('tokio reqwest hyper serde_json', 'any'),
    'kitchen_net_blocking': ('reqwest-blocking ureq url', 'any'),
    'kitchen_crypto': ('aes aes-gcm cbc chacha20poly1305 rc4 rsa sha2 md5 rand base64 hex', 'any'),
    'kitchen_system': ('windows-sys winapi sysinfo winreg whoami libloading walkdir glob', 'windows'),
    'kitchen_data': ('rusqlite+sqlite3 zip flate2 regex chrono uuid clap anyhow serde', 'any'),
    'kitchen_crypto2': ('chacha20 salsa20 des blowfish twofish sha1 sha3 blake2 blake3 hmac pbkdf2 argon2 x25519 ed25519 crc32fast ring', 'any'),
    'kitchen_comms': ('tungstenite tokio-tungstenite socks tokio-socks lettre hickory-resolver rustls webpki-roots', 'any'),
    'kitchen_formats': ('serde_yaml toml bincode rmp-serde csv tar lz4_flex zstd brotli quick-xml goblin pelite', 'any'),
    'kitchen_util': ('rayon crossbeam parking_lot once_cell lazy_static log env_logger tracing rust-embed include_dir obfstr litcrypt dirs hostname local-ip-address mac_address self-replace sysinfo', 'any'),
    'kitchen_win2': ('windows ntapi memexec screenshots arboard clipboard-win rdev wmi windows-service native-tls', 'windows'),
    'kitchen_unix': ('nix daemonize', 'unix'),
}
FUNCLET = re.compile(r'^\?(dtor|catch|fin|filt)\$')


def is_msvc(target):
    return target.endswith('-windows-msvc')


def os_of(target):
    return 'windows' if '-windows-' in target else 'unix'


def out_dir(target):
    return os.path.join(ROOT, 'work', 'crates' if target == 'x86_64-pc-windows-msvc' else f'crates-{target}')


def cargo_env(toolchain, target):
    e = dict(msvcenv.env('x86' if target.startswith('i686') else 'x64'))   # cl.exe for bundled C code
    cargo_bin = os.path.join(os.environ['USERPROFILE'], '.cargo', 'bin')
    path = [cargo_bin]
    if ZIG_DIR:
        path.append(ZIG_DIR[0])
    e['PATH'] = ';'.join(path) + ';' + e['PATH']
    e['CARGO_HOME'] = os.path.join(ROOT, 'work', 'cargo-home')
    e['LITCRYPT_ENCRYPT_KEY'] = 'kitchen-fid-key'
    if toolchain != 'stable':
        e['RUSTUP_HOME'] = OLD_RUSTUP
    e['RUSTUP_TOOLCHAIN'] = toolchain
    for k in ('RUSTFLAGS', 'CARGO_TARGET_DIR', 'CARGO_BUILD_TARGET'):
        e.pop(k, None)
    return e


def run(cmd, cwd, env, check=True):
    r = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if check and r.returncode:
        print(r.stdout[-2000:], r.stderr[-4000:])
        raise RuntimeError(' '.join(cmd[:3]) + ' failed')
    return r


# rustc release dates: an old toolchain is paired with the crate ecosystem of its time (crate
# versions published up to six weeks after its release), the way an author using that compiler
# would have built
RELEASED = {'1.70.0': '2023-06-01', '1.75.0': '2023-12-28', '1.80.0': '2024-07-25',
            '1.85.0': '2025-02-20', '1.90.0': '2025-09-18'}
# for old toolchains: version ranges where the samples' API use is the same across majors
WIDEN = {'reqwest': '>=0.11, <0.13', 'windows-sys': '>=0.45, <0.60', 'winreg': '>=0.50, <0.53', 'winapi': '0.3', 'tungstenite': '>=0.19, <0.22', 'tokio-tungstenite': '>=0.19, <0.22',
         'zip': '>=0.6, <0.7', 'env_logger': '>=0.10, <0.12', 'hostname': '>=0.3, <0.5', 'dirs': '>=4, <6',
         'brotli': '>=3.3, <7', 'quick-xml': '>=0.30, <0.37', 'goblin': '>=0.6, <0.9', 'rust-embed': '>=6.8, <9',
         'socks': '0.3', 'mac_address': '1', 'windows': '>=0.48, <0.59', 'screenshots': '>=0.5, <0.9',
         'wmi': '>=0.12, <0.14', 'arboard': '3', 'clipboard-win': '>=4.5, <6', 'nix': '>=0.26, <0.30',
         'toml': '>=0.7, <0.9', 'lz4_flex': '0.11', 'pelite': '0.10', 'local-ip-address': '>=0.5, <0.7'}


def widen(spec):
    """Older eras: also accept a few older releases than the sample was written against
    ("0.22" -> ">=0.19, <0.23", "8" -> ">=7, <9"); cargo still takes the newest one available."""
    p = spec.split('.')
    if not all(x.isdigit() for x in p):
        return spec
    if p[0] != '0':
        m = int(p[0])
        return f'>={max(1, m - 1)}, <{m + 1}' if m > 1 else '1'
    if len(p) >= 2:
        n = int(p[1])
        return f'>=0.{max(1, n - 3)}, <0.{n + 1}'
    return spec


def _ident(dep):
    return {'md-5': 'md5'}.get(dep, dep.replace('-', '_'))


def kitchen_deps():
    """{dep name: (table header, raw TOML line)} from crates/kitchen/Cargo.toml"""
    deps, table = {}, None
    for line in open(os.path.join(KITCHEN, 'Cargo.toml'), encoding='utf-8'):
        s = line.strip()
        if s.startswith('['):
            table = s if s.endswith('dependencies]') else None
            continue
        if table and s and not s.startswith('#'):
            name = s.split('=', 1)[0].strip()
            deps.setdefault(name, []).append((table, s))
    return deps


def group_toml(bin_name, src, toolchain, rustc_ver):
    deps = kitchen_deps()
    used = {}
    for name, entries in deps.items():
        idt = _ident(name)
        if re.search(r'(?<![\w:])' + re.escape(idt) + r'(::|\b)', src) and (idt + '::' in src or f'crate {idt}' in src
                                                                       or f'use {idt}' in src):
            for table, line in entries:
                used.setdefault(table, []).append((name, line))
    if 'tokio_tungstenite' in src or 'tokio::main' in src:
        used.setdefault('[dependencies]', []).append(('tokio', [l for t, l in deps['tokio'] if t == '[dependencies]'][0]))
    prof = open(os.path.join(KITCHEN, 'Cargo.toml'), encoding='utf-8').read()
    prof = prof[prof.index('[profile.release]'):]
    rv = '.'.join(rustc_ver.split('.')[:2])
    out = [f'[package]\nname = "{bin_name}"\nversion = "0.1.0"\nedition = "2021"\nrust-version = "{rv}"\n']
    for table in sorted(used, key=lambda t: (t != '[dependencies]', t)):
        out.append(table)
        seen = set()
        for name, line in used[table]:
            if name in seen: continue
            seen.add(name)
            if toolchain != 'stable':
                m = re.search(r'version = "([^"]+)"', line) or re.match(r'^\S+ = "([^"]+)"$', line)
                if m:
                    w = WIDEN.get(name) or widen(m.group(1))
                    line = line[:m.start(1)] + w + line[m.end(1):]
                if name == 'reqwest':   # feature names that only exist from 0.12 on
                    line = line.replace(', "charset", "http2"', '')
            out.append(line)
        out.append('')
    out.append(prof)
    return '\n'.join(out)


def prepare_project(bin_name, toolchain, rustc_ver):
    """work/kitchen-<toolchain>/<bin>: one small project per sample program (only the crates it
    uses), so a crate that doesn't exist yet in an old toolchain's era only loses that program.
    Its Cargo.lock is resolved MSRV-aware and, for old toolchains, from crates published by then."""
    proj = os.path.join(ROOT, 'work', f'kitchen-{toolchain}', bin_name)
    src = open(os.path.join(KITCHEN, 'src', 'bin', bin_name + '.rs'), encoding='utf-8').read()
    os.makedirs(os.path.join(proj, 'src'), exist_ok=True)
    open(os.path.join(proj, 'src', 'main.rs'), 'w', encoding='utf-8', newline='\n').write(src)
    shutil.rmtree(os.path.join(proj, 'assets'), ignore_errors=True)
    shutil.copytree(os.path.join(KITCHEN, 'assets'), os.path.join(proj, 'assets'))
    toml = group_toml(bin_name, src, toolchain, rustc_ver)
    lockpath = os.path.join(proj, 'Cargo.lock')
    tpath = os.path.join(proj, 'Cargo.toml')
    if os.path.exists(lockpath) and os.path.exists(tpath) and open(tpath).read() == toml:
        return proj, True
    open(tpath, 'w', newline='\n').write(toml)
    if os.path.exists(lockpath):
        os.remove(lockpath)
    e = cargo_env('stable', 'x86_64-pc-windows-msvc')
    if toolchain == 'stable':
        r = run(['cargo', 'generate-lockfile'], proj, e, check=False)
        return proj, r.returncode == 0
    e['CARGO_RESOLVER_INCOMPATIBLE_RUST_VERSIONS'] = 'fallback'
    y, m, d = map(int, RELEASED[toolchain].split('-'))
    import datetime
    old = cargo_env(toolchain, 'x86_64-pc-windows-msvc')
    port = ttindex.start()
    errs = []
    # the crates.io index as of the toolchain's era (six weeks after its release, then half a
    # year), MSRV-aware; the lockfile pins exact versions, so the old cargo then builds from
    # crates.io itself
    for days in (42, 180):
        cutoff = (datetime.date(y, m, d) + datetime.timedelta(days=days)).isoformat()
        r = run(['cargo'] + ttindex.cargo_args(cutoff, port) + ['generate-lockfile'], proj, e, check=False)
        if r.returncode:
            errs.append(([l for l in r.stderr.splitlines() if l.startswith('error')] or ['?'])[0][:160])
            continue
        if fixlock.fix(proj, old, e, v3=int(rustc_ver.split('.')[1]) < 78, log=lambda s: None):
            return proj, True
        errs.append('lockfile not usable by the old cargo')
    print(f'{bin_name} {toolchain}: no buildable crate set ({errs})', flush=True)
    return proj, False


def sysroot_rlibs(env, target):
    sr = run(['rustc', '--print', 'sysroot'], ROOT, env).stdout.strip()
    lib = os.path.join(sr, 'lib', 'rustlib', target, 'lib')
    return {f[:-5] for f in os.listdir(lib) if f.endswith('.rlib')}


def demangler():
    exe = os.path.join(ROOT, 'work', 'target', 'release', 'demangle.exe')
    if not os.path.exists(exe):
        run(['cargo', 'build', '--release', '-q'], os.path.join(ROOT, 'crates', 'demangle'),
            {**cargo_env('stable', 'x86_64-pc-windows-msvc'), 'CARGO_TARGET_DIR': os.path.join(ROOT, 'work', 'target')})
    return exe


def demangle(syms):
    r = subprocess.run([demangler()], input='\n'.join(syms) + '\n', capture_output=True, text=True, encoding='utf-8')
    out = r.stdout.splitlines()
    assert len(out) == len(syms), 'demangler output mismatch'
    return dict(zip(syms, out))


def harvest_map(mapfile, bin_name, sysroot, target):
    base, rows = None, []
    for line in open(mapfile, encoding='latin1'):
        m = re.search(r'Preferred load address is ([0-9a-fA-F]+)', line)
        if m: base = int(m.group(1), 16); continue
        p = line.split()
        if len(p) < 5 or p[3] != 'f' or not re.match(r'^[0-9a-f]{4}:', p[0]): continue
        obj = p[-1]
        lib = obj.split(':', 1)[0] if ':' in obj else None
        if lib is not None:
            if lib in sysroot or not re.match(r'^lib\w+-[0-9a-f]{16}$', lib): continue   # std / CRT / import libs
        elif not obj.startswith(bin_name + '.'):
            continue
        if FUNCLET.match(p[1]): continue
        rows.append((int(p[2], 16) - base, p[1]))
    return finish(rows, target)


def std_names(target, rustc_ver):
    d = os.path.join(ROOT, 'work', 'std' if target == 'x86_64-pc-windows-msvc' else f'std-{target}')
    f = os.path.join(d, f'rust-{rustc_ver}.syms')
    if not os.path.exists(f):
        raise SystemExit(f'{f} missing: build that std version first (tools/build_std.py)')
    return {l.split('\t', 1)[1].rstrip('\n') for l in open(f, encoding='latin1') if '\t' in l}


def crate_c_names(tdir, target, profile):
    """C functions compiled by crates' build scripts (cc-rs output libraries)."""
    out = set()
    pdir = 'release' if profile == 'release' else profile
    for a in glob.glob(os.path.join(tdir, target, pdir, 'build', '*', 'out', '**', '*.a'), recursive=True) + \
             glob.glob(os.path.join(tdir, target, pdir, 'build', '*', 'out', '**', '*.lib'), recursive=True):
        try:
            for _n, body in rlib.members(a):
                if body[:4] == b'\x7fELF':
                    out.update(n for _v, _s, n in elfsyms.functions(body, relocatable=True))
                else:
                    out.update(coffsyms.obj_defined(body))
        except Exception:
            pass
    return out


def elf_base(path):
    d = open(path, 'rb').read(4096)
    phoff, = struct.unpack_from('<Q', d, 0x20)
    phentsize, phnum = struct.unpack_from('<HH', d, 0x36)
    loads = [struct.unpack_from('<Q', d, phoff + i * phentsize + 0x10)[0] for i in range(phnum)
             if struct.unpack_from('<I', d, phoff + i * phentsize)[0] == 1]
    return min(loads) & ~0xfff if loads else 0


def harvest_symtab(exe, target, rustc_ver, tdir, profile):
    stdset = std_names(target, rustc_ver)
    cset = crate_c_names(tdir, target, profile)
    if 'linux' in target:
        raw = [(v - elf_base(exe), n) for v, _s, n in elfsyms.functions(exe)]   # RVA: static (musl) is not at 0
    else:
        raw = coffsyms.pe_functions(exe) or pedwarf.functions(exe)   # zig's COFF linker writes no symtab
    rows = []
    for va, n in raw:
        nn = names.normalize(n, target)
        if nn.startswith(('_R', '_ZN')):
            if nn in stdset: continue
        elif n not in cset:
            continue
        rows.append((va, n))
    return finish(rows, target)


def finish(rows, target):
    rust = [r[1] for r in rows if names.normalize(r[1], target).startswith(('_R', '_ZN'))]
    dem = demangle(sorted(set(rust))) if rust else {}
    out, seen = [], set()
    for rva, sym in rows:
        d = dem.get(sym, sym)
        if 'kitchen_' in d or 'kitchen::' in d or sym.startswith('.weak.') or rva in seen: continue
        seen.add(rva); out.append((rva, names.normalize(sym, target)))
    return sorted(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--toolchain', default='stable')
    ap.add_argument('--target', default='x86_64-pc-windows-msvc')
    ap.add_argument('--profiles', default='release,small')
    ap.add_argument('--bins', default='')
    ap.add_argument('--keep-going', action='store_true', default=True)
    a = ap.parse_args()
    env = cargo_env(a.toolchain, a.target)
    rustc_ver = run(['rustc', '-V'], ROOT, env).stdout.split()[1]
    tdir = os.path.join(ROOT, 'work', f'target-{a.toolchain}-{a.target}')   # shared by all programs
    env['CARGO_TARGET_DIR'] = tdir
    if a.target.endswith('-windows-gnu'):   # names come from DWARF (see pedwarf.py); code is unchanged
        env['CARGO_PROFILE_RELEASE_DEBUG'] = env['CARGO_PROFILE_SMALL_DEBUG'] = '1'
    out = out_dir(a.target); os.makedirs(out, exist_ok=True)
    bins = [b for b in (a.bins.split(',') if a.bins else GROUPS) if GROUPS[b][1] in ('any', os_of(a.target))]
    sysroot = sysroot_rlibs(env, a.target) if is_msvc(a.target) else None
    failed, projects, versions_used = [], {}, {}
    for b in bins:
        proj, ok = prepare_project(b, a.toolchain, rustc_ver)
        if ok:
            projects[b] = proj
        else:
            failed.append(f'{b} (dependencies)')
    for prof in a.profiles.split(','):
        pdir = 'release' if prof == 'release' else prof
        for b, proj in projects.items():
            stem = os.path.join(out, f'{b}-{prof}-{rustc_ver}')
            if os.path.exists(stem + '.syms') and os.path.exists(stem + '.json'):
                continue   # already built
            if is_msvc(a.target):
                cmd = ['cargo', 'rustc', '-q', '--profile', prof, '--target', a.target, '--bin', b, '--',
                       '-C', f'link-arg=/MAP:{stem}.map']
            else:
                cmd = [ZIGBUILD, 'zigbuild', '-q', '--profile', prof, '--target', a.target, '--bin', b]
            r = run(cmd, proj, env, check=False)
            if r.returncode:
                err = [l for l in r.stderr.splitlines() if l.startswith('error')][:3]
                print(f'{os.path.basename(stem)}: BUILD FAILED {err}', flush=True)
                failed.append(f'{b} {prof}'); continue
            exe = os.path.join(tdir, a.target, pdir, b + ('.exe' if '-windows-' in a.target else ''))
            ext = '.exe' if '-windows-' in a.target else '.elf'
            try:
                shutil.copy(exe, stem + ext)
            except OSError as e:   # e.g. Defender quarantines a build (EINVAL = virus detected)
                print(f'{os.path.basename(stem)}: COPY FAILED {e}', flush=True)
                failed.append(f'{b} {prof} (copy)'); continue
            if is_msvc(a.target):
                syms = harvest_map(stem + '.map', b, sysroot, a.target)
            else:
                syms = harvest_symtab(stem + ext, a.target, rustc_ver, tdir, prof)
            with open(stem + '.syms', 'w', encoding='latin1') as w:
                for rva, n in syms: w.write(f'{rva:x}\t{n}\n')
            json.dump({'family': 'Rust crates: ' + GROUPS[b][0], 'version': f'rustc {rustc_ver}',
                       'variant': f'{a.target} {prof}'}, open(stem + '.json', 'w'))
            print(f'{os.path.basename(stem)}: {len(syms)} functions', flush=True)
    for b, proj in projects.items():
        lock = open(os.path.join(proj, 'Cargo.lock')).read()
        for n, v in re.findall(r'\[\[package\]\]\nname = "([^"]+)"\nversion = "([^"]+)"', lock):
            if not n.startswith('kitchen'):
                versions_used.setdefault(n, set()).add(v)
    open(os.path.join(out, f'CRATES-{rustc_ver}.txt'), 'w').write(
        ''.join(f'{n} {", ".join(sorted(v))}\n' for n, v in sorted(versions_used.items())))
    if failed:
        print('not built with', rustc_ver, a.target + ':', ', '.join(failed))


if __name__ == '__main__':
    main()
