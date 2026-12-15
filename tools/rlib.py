"""Minimal ar/rlib reader: list or extract the object members of .rlib/.a/.lib archives."""
import os, struct, sys

def members(path):
    data = open(path, 'rb').read()
    if not data.startswith(b'!<arch>\n'):
        raise ValueError(f'{path}: not an ar archive')
    pos, longnames = 8, b''
    while pos + 60 <= len(data):
        hdr = data[pos:pos + 60]
        name = hdr[:16].decode('latin1').rstrip()
        size = int(hdr[48:58].decode().strip())
        body = data[pos + 60:pos + 60 + size]
        pos += 60 + size + (size & 1)
        if name in ('/', '/SYM64/', '__.SYMDEF', '__.SYMDEF SORTED', '/<ECSYMBOLS>/'):
            continue
        if name == '//':
            longnames = body
            continue
        if name.startswith('#1/'):          # BSD long name
            n = int(name[3:]); name, body = body[:n].decode().rstrip('\0'), body[n:]
        elif name.startswith('/') and name[1:].isdigit():   # GNU/MS long name
            off = int(name[1:]); end = longnames.find(b'\n', off)
            e2 = longnames.find(b'\0', off)
            if e2 != -1 and (end == -1 or e2 < end): end = e2
            name = longnames[off:end].decode('latin1').rstrip('/')
        else:
            name = name.rstrip('/')
        yield name, body

def objects(path):
    """Object-code members only (skips lib.rmeta and LLVM bitcode)."""
    for name, body in members(path):
        if name.endswith('.rmeta') or name == 'lib.rmeta' or body[:4] == b'BC\xc0\xde':
            continue
        if name.endswith(('.o', '.obj')) or body[:2] in (b'\x64\x86', b'\x4c\x01', b'\x7fE'):
            yield name, body

if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('archive'); ap.add_argument('-x', metavar='DIR')
    a = ap.parse_args()
    for name, body in (objects(a.archive) if a.x else members(a.archive)):
        print(f'{len(body):10d} {name}')
        if a.x:
            os.makedirs(a.x, exist_ok=True)
            open(os.path.join(a.x, os.path.basename(name)), 'wb').write(body)
