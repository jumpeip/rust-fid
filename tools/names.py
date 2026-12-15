"""Rust symbol name normalisation for Function ID.

The same function must get the same name in every compiler version and every program, otherwise
Function ID finds several candidate names for one body of code and falls back to a shared "base
name" (for v0 impl paths Ghidra makes that "<>").

- Legacy mangling (_ZN...17h<16 hex>E): the per-build hash is replaced by zeros.
- v0 mangling (_R...): crate disambiguators (Cs<base62>_, a per-compilation hash) are replaced by
  zeros of the same length, so the back references (byte offsets into the name) stay valid; the
  optional instantiating crate after the path (which program instantiated a generic) and any
  vendor suffix are removed. Ghidra's demangler leaves both out of the readable name anyway.
- i686 Windows: the leading C underscore (__ZN..., __R...) is removed.
- ThinLTO's .llvm.<n> suffix is removed."""
import re
_LEGACY_HASH = re.compile(r'17h[0-9a-f]{16}E$')
_LLVM_SUFFIX = re.compile(r'\.llvm\.\d+$')
_V0_DISAMBIG = re.compile(r'(?<=C)s([0-9A-Za-z]+)_(?=u?\d)')
_BASIC = set('abcdefhijlmnostuvxyzp')


class _V0:
    """Skips over v0 grammar productions (RFC 2603); only positions matter."""

    def __init__(self, s):
        self.s, self.depth = s, 0

    def ch(self, i):
        return self.s[i] if i < len(self.s) else ''

    def base62(self, i):
        while self.ch(i) not in ('_', ''):
            if not self.ch(i).isalnum():
                raise ValueError
            i += 1
        if self.ch(i) != '_':
            raise ValueError
        return i + 1

    def decimal(self, i):
        j = i
        while self.ch(j).isdigit():
            j += 1
        if j == i:
            raise ValueError
        return j, int(self.s[i:j])

    def undis(self, i):
        if self.ch(i) == 'u':
            i += 1
        i, n = self.decimal(i)
        if self.ch(i) == '_':
            i += 1
        if i + n > len(self.s):
            raise ValueError
        return i + n

    def ident(self, i):
        if self.ch(i) == 's':
            i = self.base62(i + 1)
        return self.undis(i)

    def path(self, i):
        self.depth += 1
        if self.depth > 300:
            raise ValueError
        c = self.ch(i); i += 1
        if c == 'C':
            i = self.ident(i)
        elif c == 'M':
            if self.ch(i) == 's': i = self.base62(i + 1)
            i = self.type(self.path(i))
        elif c == 'X':
            if self.ch(i) == 's': i = self.base62(i + 1)
            i = self.path(self.type(self.path(i)))
        elif c == 'Y':
            i = self.path(self.type(i))
        elif c == 'N':
            i = self.path(i + 1)   # namespace letter, then parent path
            i = self.ident(i)
        elif c == 'I':
            i = self.path(i)
            while self.ch(i) != 'E':
                i = self.generic_arg(i)
            i += 1
        elif c == 'B':
            i = self.base62(i)
        else:
            raise ValueError
        self.depth -= 1
        return i

    def generic_arg(self, i):
        c = self.ch(i)
        if c == 'L':
            return self.base62(i + 1)
        if c == 'K':
            return self.const(i + 1)
        return self.type(i)

    def const(self, i):
        c = self.ch(i)
        if c == 'p':
            return i + 1
        if c == 'B':
            return self.base62(i + 1)
        if c in ('A', 'T'):      # structural array / tuple constant
            i += 1
            while self.ch(i) != 'E':
                i = self.const(i)
            return i + 1
        if c == 'R' or c == 'Q':
            return self.const(i + 1)
        if c == 'V':             # value of an ADT: path, then fields
            i = self.path(i + 1)
            k = self.ch(i)
            if k == 'U':
                return i + 1
            i += 1
            while self.ch(i) != 'E':
                if k == 'S':
                    i = self.undis(i)
                i = self.const(i)
            return i + 1
        i = self.type(i)
        if self.ch(i) == 'n':
            i += 1
        while self.ch(i) not in ('_', ''):
            i += 1
        return i + 1

    def type(self, i):
        self.depth += 1
        if self.depth > 300:
            raise ValueError
        c = self.ch(i)
        if c in _BASIC:
            i += 1
        elif c == 'A':
            i = self.const(self.type(i + 1))
        elif c == 'S' or c == 'P' or c == 'O':
            i = self.type(i + 1)
        elif c == 'T':
            i += 1
            while self.ch(i) != 'E':
                i = self.type(i)
            i += 1
        elif c in ('R', 'Q'):
            i += 1
            if self.ch(i) == 'L':
                i = self.base62(i + 1)
            i = self.type(i)
        elif c == 'F':
            i += 1
            if self.ch(i) == 'G': i = self.base62(i + 1)
            if self.ch(i) == 'U': i += 1
            if self.ch(i) == 'K':
                i += 1
                i = i + 1 if self.ch(i) == 'C' else self.undis(i)
            while self.ch(i) != 'E':
                i = self.type(i)
            i = self.type(i + 1)
        elif c == 'D':
            i += 1
            if self.ch(i) == 'G': i = self.base62(i + 1)
            while self.ch(i) != 'E':
                i = self.path(i)
                while self.ch(i) == 'p':
                    i = self.type(self.undis(i + 1))
            i += 1
            if self.ch(i) != 'L':
                raise ValueError
            i = self.base62(i + 1)
        elif c == 'B':
            i = self.base62(i + 1)
        else:
            i = self.path(i)
        self.depth -= 1
        return i


def _v0_main_path(name):
    """name without the instantiating crate / vendor suffix, or name unchanged if unparsable"""
    try:
        i = 2
        if name[i:i + 1].isdigit():
            i, _ = _V0(name).decimal(i)
        end = _V0(name).path(i)
        return name[:end]
    except (ValueError, IndexError, RecursionError):
        return name


def normalize(name, target=''):
    name = _LLVM_SUFFIX.sub('', name)
    if target.startswith('i686') and name.startswith(('__ZN', '__R')):
        name = name[1:]
    if name.startswith(('_ZN', '__ZN')):
        return _LEGACY_HASH.sub('17h0000000000000000E', name)
    if name.startswith('_R'):
        name = _V0_DISAMBIG.sub(lambda m: 's' + '0' * len(m.group(1)) + '_', name)
        return _v0_main_path(name)
    return name
