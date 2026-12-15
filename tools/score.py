"""Score a Function ID run on a test binary against ground truth.
usage: python -I tools/score.py <program.map | truth.txt> <report.txt> [--target T]
  program.map : MSVC linker map;  truth.txt : rva<TAB>name (tools/truth.py)
report lines: rva<TAB>name|symbol|symbol...  (RustFidAttach.java)

Names that differ from the truth are classified: an identical-code alias (the same method for
another type or impl, drop glue of another type: the machine code is the same, so no signature
can tell them apart), a FID_conflict label, or a genuinely different function."""
import collections, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(__file__))
import names

DEM = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'work', 'target', 'release', 'demangle.exe'))
args = [a for a in sys.argv[1:] if not a.startswith('--')]
target = sys.argv[sys.argv.index('--target') + 1] if '--target' in sys.argv else ''
if target:
    args = [a for a in args if a != target]
mapf, rep = args[:2]
truth, base = {}, None
if mapf.endswith('.map'):
    for line in open(mapf, encoding='latin1'):
        m = re.search(r'Preferred load address is ([0-9a-fA-F]+)', line)
        if m: base = int(m.group(1), 16); continue
        p = line.split()
        if len(p) >= 4 and p[3] == 'f' and re.match(r'^[0-9a-f]{4}:', p[0]):
            truth.setdefault(int(p[2], 16) - base, set()).add(names.normalize(p[1], target))
else:
    for line in open(mapf, encoding='latin1'):
        rva, _, n = line.rstrip('\n').partition('\t')
        truth.setdefault(int(rva, 16), set()).add(names.normalize(n, target))
rust = {a for a, ns in truth.items() if any(n.startswith(('_R', '_ZN')) for n in ns)}

exact, pairs = 0, []
for line in open(rep, encoding='utf-8', errors='replace'):
    rva, _, syms = line.rstrip('\n').partition('\t')
    rva = int(rva, 16)
    got = [names.normalize(s, target) for s in syms.split('|')]
    fid = [g for g in got if g.startswith(('_R', '_ZN', 'FID_conflict'))] or \
          [g for g in got if '<' in g or '::' in g]
    if not fid:
        continue   # named by another analyzer (exception funclets, entry...), not Function ID
    t = truth.get(rva, set())
    if not t:
        continue
    if set(got) & t:
        exact += 1
    else:
        pairs.append((sorted(t)[0], fid[0], rva))

allsyms = sorted({x for t, g, _ in pairs for x in (t, g)})
dem = {}
if allsyms and os.path.exists(DEM):
    out = subprocess.run([DEM], input='\n'.join(allsyms) + '\n', capture_output=True, text=True,
                         encoding='utf-8').stdout.splitlines()
    dem = dict(zip(allsyms, out))


def core(s):
    s = dem.get(s, s)
    for _ in range(8):
        s = re.sub(r'<[^<>]*>', '', s)
    s = s.replace('drop_glue', 'drop_in_place').rstrip(':')
    return s.split('::')[-1]


cat = collections.Counter()
wrong = []
for t, g, rva in pairs:
    if g.startswith('FID_conflict'):
        cat['FID_conflict label'] += 1
    elif core(t) == core(g):
        cat['identical-code alias'] += 1
    else:
        cat['different function'] += 1
        wrong.append((rva, dem.get(t, t)[:100], dem.get(g, g)[:100]))
good = exact + cat['identical-code alias'] + cat['FID_conflict label']
print(f'functions in truth: {len(truth)}  (Rust: {len(rust)})')
print(f'named by FID: {good + len(wrong)}  exact {exact}, identical-code alias {cat["identical-code alias"]}, '
      f'FID_conflict {cat["FID_conflict label"]}, different function {len(wrong)}')
found = len([1 for line in open(rep.replace('.fid.txt', '.funcs.txt'), encoding='utf-8', errors='replace')]) \
    if os.path.exists(rep.replace('.fid.txt', '.funcs.txt')) else None
print(f'coverage of Rust functions {good / max(1, len(rust)):.1%}   wrong {len(wrong) / max(1, good + len(wrong)):.1%}'
      + (f'   (Ghidra found {found} functions)' if found else ''))
for w in wrong[:int(os.environ.get("NWRONG", "10"))]:
    print('  WRONG %x %s\n        got %s' % w)
