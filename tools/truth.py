"""Ground truth for Function ID evaluation from a binary's own symbol table, and a copy of the
binary with that table hidden (identical code and layout, so the names Ghidra sees can only come
from Function ID).

  python -I tools/truth.py <binary> <truth.txt> <hidden-copy>
truth.txt lines: rva<TAB>name   (ELF: value - lowest PT_LOAD vaddr; PE: RVA)"""
import struct, sys, os
sys.path.insert(0, os.path.dirname(__file__))
import elfsyms, coffsyms, pedwarf


def main(src, truth, hidden):
    d = bytearray(open(src, 'rb').read())
    if d[:4] == b'\x7fELF':
        phoff, = struct.unpack_from('<Q', d, 0x20)
        phentsize, phnum = struct.unpack_from('<HH', d, 0x36)
        loads = [struct.unpack_from('<Q', d, phoff + i * phentsize + 0x10)[0] for i in range(phnum)
                 if struct.unpack_from('<I', d, phoff + i * phentsize)[0] == 1]
        base = min(loads) & ~0xfff if loads else 0
        rows = [(v - base, n) for v, _s, n in elfsyms.functions(bytes(d))]
        shoff, = struct.unpack_from('<Q', d, 0x28)
        shentsize, shnum = struct.unpack_from('<HH', d, 0x3a)
        for i in range(shnum):
            o = shoff + i * shentsize
            if struct.unpack_from('<I', d, o + 4)[0] in (2, 11):   # SYMTAB, DYNSYM -> NULL
                struct.pack_into('<I', d, o + 4, 0)
    else:
        rows = coffsyms.pe_functions(src) or pedwarf.functions(src)   # MinGW/zig: DWARF only
        pe, = struct.unpack_from('<I', d, 0x3c)
        struct.pack_into('<II', d, pe + 12, 0, 0)   # PointerToSymbolTable, NumberOfSymbols (also hides
        # the long /N section names, so the DWARF of a MinGW build is unreachable too)
    with open(truth, 'w', encoding='latin1') as w:
        for v, n in sorted(rows):
            w.write(f'{v:x}\t{n}\n')
    open(hidden, 'wb').write(d)
    print(f'{len(rows)} functions -> {truth}; symbols hidden in {hidden}')


if __name__ == '__main__':
    main(*sys.argv[1:4])
