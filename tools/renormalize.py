"""Rewrite every .syms file under work/std*, work/crates* with the current tools/names.py rules
(idempotent). Run after changing names.py, before tools/build_fid.ps1."""
import glob, os, sys
sys.path.insert(0, os.path.dirname(__file__))
import names

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
n_files = n_changed = 0
for f in glob.glob(os.path.join(ROOT, 'work', 'std*', '*.syms')) + glob.glob(os.path.join(ROOT, 'work', 'crates*', '**', '*.syms'), recursive=True):
    target = 'i686' if 'i686' in f else ''
    rows = [l.rstrip('\n').split('\t', 1) for l in open(f, encoding='latin1') if '\t' in l]
    out = []
    for rva, n in rows:
        m = names.normalize(n, target)
        n_changed += m != n
        out.append(f'{rva}\t{m}\n')
    open(f, 'w', encoding='latin1').writelines(out)
    n_files += 1
print(f'{n_files} .syms files, {n_changed} names changed')
