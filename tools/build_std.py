"""Turn one Rust version's std rlibs into a linked binary + .syms for Ghidra Function ID.

  rlibs -> object files -> one linked image where every function is kept and cross-crate calls
  are resolved like in a real program -> <out>.syms ("rva<TAB>name", Rust objects only)

  *-windows-msvc, *-windows-gnu : link.exe /DLL /OPT:NOREF (names from the /MAP)
  *-linux-*                     : rust-lld -shared --no-gc-sections (names from .symtab)

usage: python -I tools/build_std.py <rlib dir> -o work/std/rust-1.80.0.dll [--target ...]
"""
import argparse, glob, os, re, subprocess, sys, shutil
sys.path.insert(0, os.path.dirname(__file__))
import rlib, msvcenv, names, elfsyms

# crates that never end up in a normal program (test harness, proc macros, profiler)
SKIP = ('test', 'getopts', 'proc_macro', 'profiler_builtins', 'panic_abort', 'term',
        'unicode_width', 'rustc_literal_escaper', 'sysroot', 'fmt_macros', 'syntax', 'serialize',
        'graphviz', 'arena', 'rbml', 'log', 'rustc_')
KEEP = ('rustc_demangle', 'rustc_std_workspace_core', 'rustc_std_workspace_alloc', 'rustc_std_workspace_std')
SYSLIBS = ['kernel32.lib', 'ntdll.lib', 'advapi32.lib', 'ws2_32.lib', 'userenv.lib', 'bcrypt.lib',
           'synchronization.lib', 'vcruntime.lib', 'ucrt.lib', 'ole32.lib', 'shell32.lib', 'dbghelp.lib']
FUNCLET = re.compile(r'^\?(dtor|catch|fin|filt)\$')


def crate_of(rlib_name):
    return re.sub(r'-[0-9a-f]+$', '', rlib_name[3:-5])


def rust_lld():
    sr = subprocess.run([os.path.join(os.environ['USERPROFILE'], '.cargo', 'bin', 'rustc.exe'), '--print', 'sysroot'],
                        capture_output=True, text=True).stdout.strip()
    return glob.glob(os.path.join(sr, 'lib', 'rustlib', '*', 'bin', 'rust-lld.exe'))[0]


def link_pe(objs, out, base, target):
    x86 = target.startswith('i686')
    e = msvcenv.env('x86' if x86 else 'x64')
    linker = shutil.which('link', path=e['PATH'])   # not Git's coreutils link.exe
    rsp = base + '.rsp'
    open(rsp, 'w').write('\n'.join(f'"{p}"' for p in objs))
    cmd = [linker, '/nologo', '/DLL', '/NOENTRY', f'/MACHINE:{"X86" if x86 else "X64"}', '/OPT:NOREF', '/OPT:NOICF',
           '/INCREMENTAL:NO', '/FORCE:MULTIPLE', '/FORCE:UNRESOLVED', '/IGNORE:4006,4088,4078,4217,4049',
           '/SAFESEH:NO' if x86 else '/IGNORE:4044', f'/MAP:{base}.map', f'/OUT:{out}', f'@{rsp}'] + SYSLIBS
    r = subprocess.run(cmd, capture_output=True, text=True, env=e)
    if not os.path.exists(out):
        print(r.stdout[-3000:], r.stderr[-2000:]); sys.exit('link failed')
    unresolved = len(re.findall(r'LNK20(01|19)', r.stdout))
    # map: " 0001:000001a0       name   00000001800011a0 f   crate.N.o"
    imgbase, seen = None, {}
    for line in open(f'{base}.map', encoding='latin1'):
        m = re.search(r'Preferred load address is ([0-9a-fA-F]+)', line)
        if m: imgbase = int(m.group(1), 16); continue
        p = line.split()
        if len(p) >= 5 and p[3] == 'f' and p[-1].endswith('.o') and ':' not in p[-1]:
            name, va = p[1], int(p[2], 16)
            if FUNCLET.match(name): continue
            old = seen.get(va)
            if old is None or (old.startswith('.') and not name.startswith('.')):
                seen[va] = name
    return [(va - imgbase, n) for va, n in seen.items() if not n.startswith('.weak.')], unresolved


def link_elf(objs, out, base):
    rsp = base + '.rsp'
    open(rsp, 'w').write('\n'.join('"' + p.replace('\\', '/') + '"' for p in objs))
    cmd = [rust_lld(), '-flavor', 'gnu', '-shared', '-o', out, '--no-gc-sections', '--allow-multiple-definition',
           '--unresolved-symbols=ignore-all', '-z', 'notext', '--no-undefined-version', f'-Map={base}.map', f'@{rsp}']
    r = subprocess.run(cmd, capture_output=True, text=True)
    if not os.path.exists(out):
        print(r.stdout[-3000:], r.stderr[-3000:]); sys.exit('link failed')
    seen = {}
    for va, size, name in elfsyms.functions(out):
        if name.startswith(('_R', '_ZN')) or va not in seen:
            seen[va] = name
    return list(seen.items()), 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('rlibdir'); ap.add_argument('-o', required=True)
    ap.add_argument('--target', default='x86_64-pc-windows-msvc')
    ap.add_argument('--keep-objs', action='store_true')
    a = ap.parse_args()
    out = os.path.abspath(a.o); base = os.path.splitext(out)[0]
    objdir = base + '.obj'
    shutil.rmtree(objdir, ignore_errors=True); os.makedirs(objdir)
    objs = []
    for f in sorted(os.listdir(a.rlibdir)):
        if not f.endswith('.rlib'): continue
        c = crate_of(f)
        if c.startswith(SKIP) and c not in KEEP:
            continue
        for i, (n, body) in enumerate(rlib.objects(os.path.join(a.rlibdir, f))):
            p = os.path.join(objdir, f'{c}.{i}.o')   # short unique names: map column = crate
            open(p, 'wb').write(body); objs.append(p)
    if 'linux' in a.target:
        rows, unresolved = link_elf(objs, out, base)
    else:
        rows, unresolved = link_pe(objs, out, base, a.target)
    syms = [(rva, names.normalize(n, a.target)) for rva, n in rows]
    with open(base + '.syms', 'w', encoding='latin1') as w:
        for rva, n in sorted(syms):
            w.write(f'{rva:x}\t{n}\n')
    if not a.keep_objs: shutil.rmtree(objdir)
    print(f'{os.path.basename(out)}: {len(objs)} objects, {len(syms)} functions, {unresolved} unresolved refs')


if __name__ == '__main__':
    main()
