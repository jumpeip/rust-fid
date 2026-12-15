#!/bin/bash
# Builds the evaluation programs (not part of the FID corpus) for every target with rustc stable,
# and writes work/eval/<prog>-<target>.(exe|elf) + truth (.map for MSVC, .truth.txt otherwise,
# with the -hidden copy that has its symbols removed).
#   bash tools/build_eval.sh [prog...]      (default: implant_sim crateapp)
set -u
ROOT=$(cd "$(dirname "$0")/.." && pwd)
W=$ROOT/work
export PATH="$(ls -d $W/tools/zig-x86_64-windows-* | head -1):$PATH"
ZB=$W/tools/cargo-zigbuild/bin/cargo-zigbuild.exe
progs=${*:-implant_sim crateapp}
mkdir -p $W/eval
for p in $progs; do
  for t in x86_64-pc-windows-msvc i686-pc-windows-msvc x86_64-pc-windows-gnu x86_64-unknown-linux-gnu x86_64-unknown-linux-musl; do
    cd $W/evalsrc/$p
    export CARGO_TARGET_DIR=$W/target-eval-$t
    export CARGO_PROFILE_RELEASE_STRIP=none CARGO_PROFILE_RELEASE_DEBUG=0
    out=$W/eval/$p-$t
    case $t in
      *-msvc)
        if [ $t = i686-pc-windows-msvc ]; then envf=$W/msvcenv-x86.json; else envf=''; fi
        cargo +stable rustc -q --release --target $t --bin $p -- -C "link-arg=/MAP:$(cygpath -w $out.map)" > $out.build.log 2>&1 \
          && cp $CARGO_TARGET_DIR/$t/release/$p.exe $out.exe ;;
      *-windows-gnu)
        export CARGO_PROFILE_RELEASE_DEBUG=1   # names only from DWARF; truth.py hides it
        $ZB zigbuild -q --release --target $t --bin $p > $out.build.log 2>&1 \
          && cp $CARGO_TARGET_DIR/$t/release/$p.exe $out.full.exe \
          && python -I $ROOT/tools/truth.py $out.full.exe $out.truth.txt $out.exe ;;
      *)
        $ZB zigbuild -q --release --target $t --bin $p > $out.build.log 2>&1 \
          && cp $CARGO_TARGET_DIR/$t/release/$p $out.full.elf \
          && python -I $ROOT/tools/truth.py $out.full.elf $out.truth.txt $out.elf ;;
    esac
    echo "$p $t: exit $? $(ls $out.exe $out.elf 2>/dev/null)"
  done
done
