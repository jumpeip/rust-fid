# rust-fid — Ghidra Function ID databases for Rust

Ghidra 12.2 Function ID databases that name library functions in stripped Rust binaries during
normal auto-analysis: the precompiled standard library of every Rust release 1.60 … 1.100, and
about 100 third-party crates commonly found in Rust malware. There is one database per target:

| Database | Target | Std (41 releases) | Crate libraries | Size |
|---|---|---|---|---|
| `sigs\rust-x86_64-pc-windows-msvc.fidb` | Windows x64, MSVC toolchain (the default on Windows) | 1.60 … 1.100 | 105: rustc 1.70, 1.75, 1.80, 1.85, 1.90 and 1.100, each with that era's crate versions | 34 MB |
| `sigs\rust-i686-pc-windows-msvc.fidb` | Windows x86 (32-bit), MSVC | 1.60 … 1.100 | 20: rustc 1.100 | 12 MB |
| `sigs\rust-x86_64-pc-windows-gnu.fidb` | Windows x64, MinGW (`cargo build` cross-compiled from Linux) | 1.60 … 1.100 | 19: rustc 1.100 | 15 MB |
| `sigs\rust-x86_64-unknown-linux-gnu.fidb` | Linux x64, glibc | 1.60 … 1.100 | 18: rustc 1.100 | 11 MB |
| `sigs\rust-x86_64-unknown-linux-musl.fidb` | Linux x64, musl (static) | 1.60 … 1.100 | 18: rustc 1.100 | 11 MB |

Attaching all five is fine: Ghidra only matches a database whose language fits the program
(the i686 database is x86:LE:32, the others x86:LE:64), and the Windows/Linux std libraries
differ in code anyway.

**Download**: the `.fidb` files are too large for the repository; get them from the
[latest release](https://github.com/jumpeip/rust-fid/releases/latest) and put them in `sigs\`.

## Contents

**Std**: every non-generic function that ships precompiled in the official `rust-std` package of
each release and target (std, core, alloc, compiler_builtins, hashbrown, gimli, addr2line,
miniz_oxide, memchr, rustc_demangle, panic_unwind, std_detect, …). Library name `Rust`, version
`1.xx.0`, variant = the target.

**Crates**: sample programs in `crates\kitchen` exercise each crate's main API. They are built
with two profiles: `release` (cargo default) and `small` (`opt-level="z"`, `lto=true`,
`codegen-units=1`, `panic="abort"`, common for size-conscious malware). Only third-party crate
code and library generics instantiated in the program are kept; std's own precompiled code, the C
runtime and the sample's own functions are left out. Library name `Rust crates: <group>`, version
`rustc 1.xx.0`, variant `<target> <profile>`.

| Group | Crates |
|---|---|
| net_async | tokio, reqwest, hyper, serde_json |
| net_blocking | reqwest blocking, ureq, url |
| crypto | aes, aes-gcm, cbc, chacha20poly1305, rc4, rsa, sha2, md-5, rand, base64, hex |
| crypto2 | chacha20, salsa20, des, blowfish, twofish, sha1, sha3, blake2, blake3, hmac, pbkdf2, argon2, x25519, ed25519, crc32fast, ring |
| comms | tungstenite, tokio-tungstenite, socks, tokio-socks, lettre, hickory-resolver, rustls, webpki-roots |
| formats | serde_yaml, toml, bincode, rmp-serde, csv, tar, lz4_flex, zstd, brotli, quick-xml, goblin, pelite |
| data | rusqlite with bundled SQLite (the `sqlite3_*` C functions too), zip, flate2, regex, chrono, uuid, clap, anyhow, serde |
| util | rayon, crossbeam, parking_lot, once_cell, lazy_static, log, env_logger, tracing, rust-embed, include_dir, obfstr, litcrypt, dirs, hostname, local-ip-address, mac_address, self-replace, sysinfo |
| system (Windows) | windows-sys, winapi, sysinfo, winreg, whoami, libloading, walkdir, glob |
| win2 (Windows) | windows, ntapi, memexec, screenshots, arboard, clipboard-win, rdev, wmi, windows-service, native-tls |
| unix (Linux) | nix, daemonize |

The exact crate versions of each build are in `work\crates*\CRATES-<rustc>.txt`. The older x64
builds use the crate versions that were current when that rustc was released (resolved through
a time-travel view of the crates.io index), so they match binaries built back then. Some groups
couldn't be built with every old compiler (rustc 1.70 lacks comms and util, for example).

Gaps: the MinGW `kitchen_util` release build was quarantined by Defender while building (its
`small` build is in). The MinGW, i686 and Linux crate libraries come from rustc 1.100 only.

Names are stored mangled and normalized: legacy hashes are zeroed (`17h0000000000000000E`), v0
crate disambiguators are zeroed and the instantiating-crate suffix and `.llvm.<n>` are removed,
so the same function has the same name in every version and program. Ghidra's Rust demangler
turns them into readable names after Function ID runs.

## Using it

1. *Tools → Function ID → Attach existing FidDb…* for each `sigs\rust-*.fidb`, or run the
   script `AttachRustFidbs.java` (*Tools → Function ID → Attach Rust FID databases*), which
   attaches every `rust*.fidb` in `sigs`.
2. Analyze with the **Function ID** analyzer on (the default). Matched functions get a name and a
   plate comment saying which library and version matched.
3. Fix the `<>` names. With the RustTriage extension installed this is automatic: its
   **Rust Function ID Names** analyzer runs right after Function ID. Without it, run
   `RustFidFixNames.java` (*Tools → Function ID → Fix Rust FID names*) once analysis is done.

Why step 3: when several library functions with identical code match (`drop_glue` for two types
with the same layout, one generic method for two types), Ghidra strips the generic arguments
from the demangled names to find a shared name, and for Rust v0 names that leaves the useless
label `<>`. The analyzer (or script) renames those functions to the path all candidates share, for example
`core::ptr::drop_glue` or `<aes::autodetect::Aes256_as_cipher::block::BlockEncrypt>::encrypt_with_backend`.
On Linux binaries it fixes about 1,000 functions per program.

Headless (registers the databases for the run only):

```
analyzeHeadless <projdir> <proj> -import sample.exe -scriptPath <rust-fid>\ghidra_scripts ^
  -preScript RustFidAttach.java fidb:<rust-fid>\sigs ^
  -postScript RustFidFixNames.java ^
  -postScript RustFidAttach.java fidb:<rust-fid>\sigs report:C:\tmp\fid.txt
```

`fidb:` takes one `.fidb` or a folder; `report:` writes every function named by analysis.

**Stripped ELF files**: Ghidra finds only about 60% of the functions in a stripped Rust ELF
(it has no `.pdata` to go by). Function ID can only name functions that exist. [RustTriage](https://github.com/jumpeip/rust_triage) creates the missing functions from `.eh_frame` (*Apply Markup*); re-run the
Function ID analyzer afterwards (*Analysis → One Shot → Function ID*) to name them, then
*Analysis → One Shot → Rust Function ID Names* (a one-shot run doesn't trigger the follow-up analyzer).

## Measured accuracy

Test programs that were **not** used to build the databases, built with rustc 1.100, release
profile, symbols removed, full Ghidra auto-analysis plus `RustFidFixNames`, scored against the
binary's own map or symbol table (`tools\build_eval.sh`, `tools\eval.ps1`, `tools\score.py`).
"Named" counts exact names plus identical-code aliases. An alias is the same function for another
type or impl: the machine code is identical, so no signature can tell them apart. "Wrong" means
the name belongs to genuinely different code.

| Target | Test program | Rust functions named | Wrong |
|---|---|---|---|
| x64 MSVC | implant_sim (reqwest/rustls, aes-gcm, sysinfo, winreg, serde, env_logger, obfstr) | 42% | 2.5% |
| x64 MSVC | crateapp (tokio, reqwest, sysinfo, rusqlite, aes-gcm, zip) | 50% | 2.3% |
| i686 MSVC | implant_sim | 50% | 0.4% |
| i686 MSVC | crateapp | 55% | 0.4% |
| x64 MinGW | implant_sim | 38% | 1.5% |
| Linux glibc | implant_sim | 39% | 1.5% |
| Linux musl | implant_sim | 44% | 1.4% |

Functions that aren't named are mostly the program's own code and generic code instantiated
with the program's own types (`Vec<MyStruct>`, closures in `main`). No library signature can
match those. On Linux, functions Ghidra didn't discover also count as unnamed (see above).

Limits:

- Function ID only names functions whose code is byte-identical apart from addresses. Anything
  inlined or specialized by LTO differently from the sample builds won't match.
- Crate code built by a compiler version that isn't in the database matches only where codegen
  didn't change. The x64 MSVC database covers six compiler eras; the other targets only 1.100.
- No ARM64, no C runtime (MSVC CRT / glibc / musl libc functions): use Ghidra's own databases
  for those.

## Rebuilding / extending

All tools run from the repository root; set `GHIDRA_INSTALL_DIR` to your Ghidra 12.2 folder. They use the MSVC Build Tools, rustup toolchains
(`work\rustup-home` for the old ones), zig 0.17 + cargo-zigbuild (`work\tools`) for the
MinGW/Linux crate builds, and Ghidra 12.2. Big files stay in `work\`.

```
python -I tools\fetch_std.py 1.60 1.100 --target <t>      # rust-std packages -> corpus\rust-std (sha256-checked)
powershell -File tools\build_std_all.ps1                   # link each version's std into work\std[-<t>]
powershell -File tools\build_crates_all.ps1                # every crate build -> work\crates[-<t>]
python -I tools\renormalize.py                             # only after changing tools\names.py
powershell -File tools\run_fid_parallel.ps1 -Mode all -Lanes "<t1>,<t2>;<t3>,<t4>"   # populate sigs\rust-<t>.fidb
```

- `build_std.py --target <t>` links all objects of one version's std rlibs into one image so that
  every function is kept and cross-crate calls are resolved as in a real program: `link.exe /DLL
  /OPT:NOREF /FORCE` for the Windows targets, `rust-lld -flavor gnu -shared` for Linux. It writes
  a `.syms` list (RVA, normalized name).
- `build_crates.py --toolchain <tc> --target <t>` builds each `crates\kitchen` program in its own
  small cargo project (old toolchains: crate versions limited to the compiler's era by
  `ttindex.py`, manifests old cargo can't parse fixed by `fixlock.py`). Names come from the MSVC
  linker map, the ELF symbol table, or for MinGW the DWARF debug info (`pedwarf.py`; zig's COFF
  linker writes no symbol table, and debug info doesn't change the code). To add a crate, add it
  to `crates\kitchen\Cargo.toml`, use its main API in one of the `src\bin\kitchen_*.rs` programs
  (or a new one listed in `GROUPS`), and rerun.
- `build_fid.ps1 -Target <t> [-StdOnly|-CratesOnly] [-Only <names>]` imports each binary into a
  Ghidra project (`RustFidLoadSymbols.java` creates the named functions) and adds it as one
  library (`RustFidPopulate.java`). Adding to an existing `.fidb` appends libraries; never run two
  writers on the same `.fidb`.
- `tools\build_eval.sh` builds the evaluation programs for all targets; `tools\truth.py` writes
  the ground truth and a symbol-hidden copy; `tools\eval.ps1 <exe> <fidb|folder> <map|truth>
  -Target <t>` analyzes and scores.
