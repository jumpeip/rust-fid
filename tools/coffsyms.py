"""Function symbols of a PE image's COFF symbol table (MinGW builds keep it): [(rva, name)],
and the external code symbols of COFF objects (for crates' bundled C code)."""
import struct


def _strtab_name(d, o, strtab):
    if d[o:o + 4] == b'\0\0\0\0':
        off, = struct.unpack_from('<I', d, o + 4)
        e = d.index(b'\0', strtab + off)
        return d[strtab + off:e].decode('latin1')
    return d[o:o + 8].rstrip(b'\0').decode('latin1')


def pe_functions(path):
    d = open(path, 'rb').read()
    pe, = struct.unpack_from('<I', d, 0x3c)
    nsec, = struct.unpack_from('<H', d, pe + 6)
    symptr, nsym = struct.unpack_from('<II', d, pe + 12)
    optsz, = struct.unpack_from('<H', d, pe + 20)
    if symptr == 0 or nsym == 0:
        return []
    secva = []
    for i in range(nsec):
        o = pe + 24 + optsz + i * 40
        secva.append(struct.unpack_from('<I', d, o + 12)[0])
    strtab = symptr + nsym * 18
    out, i = [], 0
    while i < nsym:
        o = symptr + i * 18
        value, secnum, typ, cls, aux = struct.unpack_from('<IhHBB', d, o + 8)
        if 0 < secnum <= nsec and (typ & 0x30) == 0x20 and cls in (2, 3):
            out.append((secva[secnum - 1] + value, _strtab_name(d, o, strtab)))
        i += 1 + aux
    return out


def obj_defined(body):
    """External symbols defined in a COFF object (bundled C code of a crate)."""
    if len(body) < 20 or body[:2] not in (b'\x64\x86', b'\x4c\x01'):
        return set()
    nsec, = struct.unpack_from('<H', body, 2)
    symptr, nsym = struct.unpack_from('<II', body, 8)
    strtab = symptr + nsym * 18
    out, i = set(), 0
    while i < nsym:
        o = symptr + i * 18
        value, secnum, typ, cls, aux = struct.unpack_from('<IhHBB', body, o + 8)
        if 0 < secnum <= nsec and cls == 2:
            out.add(_strtab_name(body, o, strtab))
        i += 1 + aux
    return out
