# Adds Rust libraries to a Ghidra Function ID database: every rust-<ver>.dll/.so of a std
# directory (tools\build_std.py) and every crate program of a crates directory
# (tools\build_crates.py), each with its .syms file -> Ghidra import + named functions
# (RustFidLoadSymbols) -> library added to the .fidb (RustFidPopulate).
# Crate programs come with a .json naming their library: family, version, variant.
#
# usage: powershell -File tools\build_fid.ps1 -Target x86_64-unknown-linux-gnu [-Fidb path] [-Only rust-1.80.0,...]
#   -Target picks work\std-<target> (x86_64-pc-windows-msvc: work\std), work\crates-<target>
#   (x86_64-pc-windows-msvc: work\crates), the Ghidra language and the default variant.
#   -Proj gives each parallel run its own Ghidra project.
param([string]$Target = 'x86_64-pc-windows-msvc', [string[]]$Only = @(), [string]$Fidb = "",
      [string]$Heap = '5G', [string]$Proj = "", [switch]$StdOnly, [switch]$CratesOnly)
$ErrorActionPreference = 'Continue'   # JVM warnings on stderr must not abort the run
$Only = @($Only | ForEach-Object { $_ -split '[,+]' } | Where-Object { $_ })
$root = Split-Path -Parent $PSScriptRoot
$work = Join-Path $root 'work\fid'
if (-not $Proj) { $Proj = "proj-$Target" }
$projDir = Join-Path $work $Proj
if (-not $Fidb) { $Fidb = Join-Path $root "sigs\rust-$Target.fidb" }
New-Item -ItemType Directory -Force $projDir | Out-Null
$env:GHIDRA_HEADLESS_MAXMEM = $Heap
# keep Ghidra's temp databases, settings, logs and cache off the nearly full C: drive; only this
# script's child processes see these values
$tmp = Join-Path $work "tmp-$Target"; New-Item -ItemType Directory -Force $tmp | Out-Null
$env:TMP = $tmp; $env:TEMP = $tmp
$appd = Join-Path $work "appdata-$Target"
$env:APPDATA = Join-Path $appd 'Roaming'; $env:LOCALAPPDATA = Join-Path $appd 'Local'
New-Item -ItemType Directory -Force $env:APPDATA, $env:LOCALAPPDATA | Out-Null
if (-not $env:GHIDRA_INSTALL_DIR) { throw 'Set GHIDRA_INSTALL_DIR to your Ghidra 12.2 folder' }
$gh = $env:GHIDRA_INSTALL_DIR
$H = Join-Path $gh 'support\analyzeHeadless.bat'
$S = Join-Path $root 'ghidra_scripts'
$lang = if ($Target.StartsWith('i686')) { 'x86:LE:32:default' } else { 'x86:LE:64:default' }
$stdDir = if ($Target -eq 'x86_64-pc-windows-msvc') { 'work\std' } else { "work\std-$Target" }
$crateDir = if ($Target -eq 'x86_64-pc-windows-msvc') { 'work\crates' } else { "work\crates-$Target" }

$bins = @()
if (-not $CratesOnly) { $bins += @(Get-ChildItem (Join-Path $root "$stdDir\rust-*.dll"), (Join-Path $root "$stdDir\rust-*.so") -ErrorAction SilentlyContinue) }
if (-not $StdOnly) { $bins += @(Get-ChildItem (Join-Path $root "$crateDir\*.exe"), (Join-Path $root "$crateDir\*.elf") -ErrorAction SilentlyContinue) }
$bins = @($bins | Sort-Object { if ($_.BaseName -match '^rust-1\.(\d+)') { [int]$matches[1] } else { 1000 } }, Name)
foreach ($d in $bins) {
  if ($Only.Count -and -not ($Only -contains $d.BaseName)) { continue }
  $syms = [IO.Path]::ChangeExtension($d.FullName, '.syms')
  $log = [IO.Path]::ChangeExtension($d.FullName, '.log')
  if ($d.BaseName -match '^rust-(.+)$') { $family = 'Rust'; $ver = $matches[1] } else { $family = "Rust crates $($d.BaseName)"; $ver = '' }
  $var = $Target
  $meta = [IO.Path]::ChangeExtension($d.FullName, '.json')
  if (Test-Path $meta) { $j = Get-Content $meta | ConvertFrom-Json; $family = $j.family; $ver = $j.version; $var = $j.variant }
  "=== $($d.Name): $family $ver $var  $(Get-Date -Format T)"; "=== $($d.Name)" | Out-File $log
  & $H $projDir fid -import $d.FullName -overwrite -noanalysis -scriptPath $S -postScript RustFidLoadSymbols.java "syms:$syms" *>> $log
  & $H $projDir fid -process $d.Name -noanalysis -readOnly -scriptPath $S -postScript RustFidPopulate.java "fidb:$Fidb" "family:$family" "version:$ver" "variant:$var" "lang:$lang" "programs:$($d.Name)" *>> $log
  Select-String $log -Pattern 'RustFidLoadSymbols:|RustFidPopulate:|  excluded|ERROR' | ForEach-Object { '  ' + $_.Line.Trim() }
  # the imported program is not needed any more (the .fidb holds the hashes): keep projects small
  Remove-Item -Recurse -Force (Join-Path $projDir '*') -Confirm:$false -ErrorAction SilentlyContinue
}
if (Test-Path $Fidb) { "fidb: $Fidb  $((Get-Item $Fidb).Length) bytes" }
