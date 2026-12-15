"""Function symbols of an ELF64 little-endian file: [(value, size, name)] from .symtab."""
import struct


def functions(data_or_path, relocatable=False):
    d = data_or_path if isinstance(data_or_path, (bytes, bytearray)) else open(data_or_path, 'rb').read()
    if d[:4] != b'\x7fELF' or d[4] != 2 or d[5] != 1:
        raise ValueError('not ELF64 LE')
    shoff, = struct.unpack_from('<Q', d, 0x28)
    shentsize, shnum = struct.unpack_from('<HH', d, 0x3a)
    sh = [struct.unpack_from('<IIQQQQIIQQ', d, shoff + i * shentsize) for i in range(shnum)]
    out = []
    for s in sh:
        if s[1] != 2:   # SHT_SYMTAB
            continue
        strtab = sh[s[6]]
        so, sz, es = s[4], s[5], s[9] or 24
        for o in range(so + es, so + sz, es):
            name_off, info, _other, shndx, value, size = struct.unpack_from('<IBBHQQ', d, o)
            if info & 0xf != 2 or shndx == 0 or (value == 0 and not relocatable):   # STT_FUNC, defined
                continue
            st = strtab[4] + name_off
            e = d.index(b'\0', st)
            out.append((value, size, d[st:e].decode('latin1')))
    return out
