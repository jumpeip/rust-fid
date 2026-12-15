# Builds every crate sample configuration (sequentially: cargo uses all cores).
#   x86_64-pc-windows-msvc : rustc 1.70 / 1.75 / 1.80 / 1.85 / 1.90 with their era's crates (all
#                            programs), rustc 1.100 for the programs added after rust.fidb
#   i686 msvc, x86_64 MinGW, Linux glibc, Linux musl : rustc 1.100, all programs for that OS
# Each line of output is one program/profile; logs in work\crates-<toolchain>-<target>.log.
$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$new = 'kitchen_crypto2,kitchen_comms,kitchen_formats,kitchen_util,kitchen_win2'
$runs = @(
  @('1.70.0', 'x86_64-pc-windows-msvc', ''),
  @('1.75.0', 'x86_64-pc-windows-msvc', ''),
  @('1.80.0', 'x86_64-pc-windows-msvc', ''),
  @('1.85.0', 'x86_64-pc-windows-msvc', ''),
  @('1.90.0', 'x86_64-pc-windows-msvc', ''),
  @('stable', 'x86_64-pc-windows-msvc', $new),
  @('stable', 'i686-pc-windows-msvc', ''),
  @('stable', 'x86_64-pc-windows-gnu', ''),
  @('stable', 'x86_64-unknown-linux-gnu', ''),
  @('stable', 'x86_64-unknown-linux-musl', '')
)
foreach ($r in $runs) {
  $tc, $t, $bins = $r
  $log = "work\crates-$tc-$t.log"
  "=== $tc $t  $(Get-Date -Format T)"
  $args = @('-I', 'tools\build_crates.py', '--toolchain', $tc, '--target', $t)
  if ($bins) { $args += @('--bins', $bins) }
  python @args *> $log
  Get-Content $log | Where-Object { $_ -match 'functions$|FAILED|no buildable|not built' }
}
"=== done $(Get-Date -Format T)"
