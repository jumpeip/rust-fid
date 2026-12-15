# Full Ghidra auto-analysis of a test binary with Function ID databases attached (one .fidb, or a
# folder of them); writes <exe>.fid.txt (functions named by analysis) and scores it against the
# truth (MSVC .map, or a truth.txt from tools\truth.py) if given.
# usage: powershell -File tools\eval.ps1 <exe> <fidb|folder> [<map|truth.txt>] [-Target t]
param([string]$Exe, [string]$Fidb, [string]$Map = "", [string]$Target = "", [string]$NoDemangle = "true", [switch]$NoFixScript)
$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $PSScriptRoot
$work = Join-Path $root 'work\fid'
$proj = Join-Path $work ("evalproj-" + [IO.Path]::GetFileNameWithoutExtension($Exe)); New-Item -ItemType Directory -Force $proj | Out-Null
$env:GHIDRA_HEADLESS_MAXMEM = '5G'
$tmp = Join-Path $work 'tmp'; New-Item -ItemType Directory -Force $tmp | Out-Null
$env:TMP = $tmp; $env:TEMP = $tmp
$appd = Join-Path $work 'appdata'
$env:APPDATA = Join-Path $appd 'Roaming'; $env:LOCALAPPDATA = Join-Path $appd 'Local'
if (-not $env:GHIDRA_INSTALL_DIR) { throw 'Set GHIDRA_INSTALL_DIR to your Ghidra 12.2 folder' }
$gh = $env:GHIDRA_INSTALL_DIR
$H = Join-Path $gh 'support\analyzeHeadless.bat'
$S = Join-Path $root 'ghidra_scripts'
$rep = "$Exe.fid.txt"; $log = "$Exe.log"
$fix = if ($NoFixScript) { @() } else { @('-postScript', 'RustFidFixNames.java') }
& $H $proj eval -import $Exe -overwrite -deleteProject -scriptPath $S -preScript RustFidAttach.java "fidb:$Fidb" "nodemangle:$NoDemangle" @fix -postScript RustFidAttach.java "fidb:$Fidb" "report:$rep" *> $log
Select-String $log -Pattern 'RustFidAttach:' | ForEach-Object { $_.Line.Trim() }
if ($Map) {
  if ($Target) { python -I (Join-Path $root 'tools\score.py') $Map $rep --target $Target }
  else { python -I (Join-Path $root 'tools\score.py') $Map $rep }
}
