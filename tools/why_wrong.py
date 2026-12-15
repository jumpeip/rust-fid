"""Classify the names Function ID got 'wrong' on a test binary (vs. its linker map).
usage: python -I tools/why_wrong.py <program.map> <report.txt>"""
import os, re, subprocess, sys, collections
sys.path.insert(0, os.path.dirname(__file__)); import names
DEM = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'work', 'target', 'release', 'demangle.exe'))
base=None; truth={}
for l in open(sys.argv[1],encoding='latin1'):
    m=re.search(r'Preferred load address is ([0-9a-fA-F]+)',l)
    if m: base=int(m.group(1),16); continue
    p=l.split()
    if len(p)>=4 and p[3]=='f' and re.match(r'^[0-9a-f]{4}:',p[0]): truth.setdefault(int(p[2],16)-base,p[1])
pairs=[]; ok=0
for l in open(sys.argv[2],encoding='utf-8',errors='replace'):
    rva,_,s=l.rstrip('\n').partition('\t'); rva=int(rva,16)
    if rva not in truth: continue
    got=[x for x in s.split('|') if not re.match(r'(Unwind|Catch|FUN_|entry)',x)]
    if not got: continue
    t=names.normalize(truth[rva])
    if t in {names.normalize(g) for g in got}: ok+=1; continue
    pairs.append((truth[rva], next((g for g in got if g.startswith(('_R','_ZN','FID'))), got[0])))
allsyms=[x for p in pairs for x in p]
out=subprocess.run([DEM],input='\n'.join(allsyms)+'\n',capture_output=True,text=True,encoding='utf-8').stdout.splitlines()
d=dict(zip(allsyms,out))
def strip(s):
    for _ in range(6): s=re.sub(r'<[^<>]*>','',s)
    return s
cat=collections.Counter(); ex=collections.defaultdict(list)
for t,g in pairs:
    dt,dg=d[t],d[g]
    if g.startswith('FID_conflict'): k='FID_conflict label (candidates listed)'
    elif dt==dg: k='same name, other instantiation crate'
    elif strip(dt).split('::')[-1]==strip(dg).split('::')[-1]: k='same method, other type/impl (identical code)'
    elif not t.startswith(('_R','_ZN')): k='C function'
    else: k='different function'
    cat[k]+=1; ex[k].append((dt[:110],dg[:110]))
print('exact:', ok)
for k,v in cat.most_common(): print(v,k)
for k in ('different function','C function'):
    for t,g in ex[k][:8]: print(f'  [{k}]\n    map {t}\n    fid {g}')
