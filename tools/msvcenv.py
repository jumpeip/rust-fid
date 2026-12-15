"""Environment of the installed MSVC Build Tools, cached in work/msvcenv[-<arch>].json.
env('x64') = vcvars64 (default), env('x86') = vcvarsamd64_x86 (x64-hosted tools, x86 libraries)."""
import json, os, subprocess
_BUILD = r'C:\Program Files (x86)\Microsoft Visual Studio\18\BuildTools\VC\Auxiliary\Build'
_VCVARS = {'x64': 'vcvars64.bat', 'x86': 'vcvarsamd64_x86.bat'}


def env(arch='x64'):
    cache = os.path.join(os.path.dirname(__file__), '..', 'work',
                         'msvcenv.json' if arch == 'x64' else f'msvcenv-{arch}.json')
    if os.path.exists(cache):
        return json.load(open(cache))
    bat = os.path.join(_BUILD, _VCVARS[arch])
    out = subprocess.run(f'cmd /c ""{bat}" >nul 2>&1 && set"', capture_output=True, text=True, shell=True).stdout
    e = dict(l.split('=', 1) for l in out.splitlines() if '=' in l and not l.startswith('='))
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    json.dump(e, open(cache, 'w'))
    return e
