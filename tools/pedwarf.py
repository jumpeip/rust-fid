"""Function names and addresses from the DWARF debug info of a MinGW PE.

zig's COFF linker writes no symbol table, so MinGW crate builds carry their names in
DWARF instead (profile debug = 1).  Returns [(rva, linkage_name)] for every
DW_TAG_subprogram that has code (DW_AT_low_pc) and a mangled linkage name.
"""
import os, struct, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'work', 'tools', 'pylib'))
from elftools.dwarf.dwarfinfo import DWARFInfo, DebugSectionDescriptor, DwarfConfig   # noqa: E402
from io import BytesIO   # noqa: E402

_WANT = ('debug_info', 'debug_aranges', 'debug_abbrev', 'debug_frame', 'eh_frame', 'debug_str',
         'debug_loc', 'debug_ranges', 'debug_line', 'debug_pubtypes', 'debug_pubnames',
         'debug_addr', 'debug_str_offsets', 'debug_line_str', 'debug_loclists', 'debug_rnglists',
         'debug_sup', 'gnu_debugaltlink', 'debug_types')


def _sections(d):
    pe = struct.unpack_from('<I', d, 0x3c)[0]
    nsec, = struct.unpack_from('<H', d, pe + 6)
    symptr, nsym = struct.unpack_from('<II', d, pe + 12)
    optsz, = struct.unpack_from('<H', d, pe + 20)
    magic, = struct.unpack_from('<H', d, pe + 24)
    base = struct.unpack_from('<Q', d, pe + 24 + 24)[0] if magic == 0x20b else struct.unpack_from('<I', d, pe + 24 + 28)[0]
    strtab = symptr + nsym * 18
    out = {}
    s = pe + 24 + optsz
    for i in range(nsec):
        raw = d[s + 40 * i: s + 40 * i + 8].rstrip(b'\0').decode('latin1')
        if raw.startswith('/'):
            off = strtab + int(raw[1:])
            raw = d[off: d.index(b'\0', off)].decode('latin1')
        vsize, _va, rsize, rptr = struct.unpack_from('<IIII', d, s + 40 * i + 8)
        out[raw] = d[rptr: rptr + min(vsize, rsize) if vsize else rptr + rsize]
    return base, out


def functions(path):
    d = open(path, 'rb').read()
    base, secs = _sections(d)
    if '.debug_info' not in secs:
        return []
    desc = {}
    for k in _WANT:
        data = secs.get('.' + k)
        desc[k + '_sec'] = DebugSectionDescriptor(BytesIO(data), '.' + k, None, len(data), 0) if data is not None else None
    di = DWARFInfo(config=DwarfConfig(little_endian=True, default_address_size=8, machine_arch='x64'), **desc)
    out = {}
    for cu in di.iter_CUs():
        for die in cu.iter_DIEs():
            if die.tag != 'DW_TAG_subprogram':
                continue
            a = die.attributes
            lo = a.get('DW_AT_low_pc')
            nm = a.get('DW_AT_linkage_name') or a.get('DW_AT_MIPS_linkage_name')
            if lo is None or nm is None or not lo.value:
                continue
            rva = lo.value - base
            if rva > 0:
                out.setdefault(rva, nm.value.decode('latin1') if isinstance(nm.value, bytes) else nm.value)
    return sorted(out.items())


if __name__ == '__main__':
    f = functions(sys.argv[1])
    print(len(f))
    for r, n in f[:10]:
        print(hex(r), n)
