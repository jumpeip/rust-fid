# Runs tools\build_fid.ps1 for several targets, two Ghidra instances at a time (16 GB RAM).
# usage: powershell -File tools\run_fid_parallel.ps1 -Lanes "t1,t2" "t3,t4" [-Mode std|crates|all]
param([string[]]$Lanes = @('i686-pc-windows-msvc,x86_64-pc-windows-gnu', 'x86_64-unknown-linux-gnu,x86_64-unknown-linux-musl'),
      [string]$Mode = 'std')
$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $PSScriptRoot
# powershell -File passes "a,b c,d" as one string: lanes are separated by ';' or spaces there
$Lanes = @($Lanes | ForEach-Object { $_ -split '[; ]' } | Where-Object { $_ })
$jobs = foreach ($lane in $Lanes) {
  Start-Job -ArgumentList $root, $lane, $Mode -ScriptBlock {
    param($root, $lane, $Mode)
    Set-Location $root
    foreach ($t in ($lane -split ',')) {
      $flag = switch ($Mode) { 'std' { '-StdOnly' } 'crates' { '-CratesOnly' } default { '' } }
      $log = Join-Path $root "work\fid-$Mode-$t.log"
      if ($flag) { powershell -NoProfile -File tools\build_fid.ps1 -Target $t $flag *> $log }
      else { powershell -NoProfile -File tools\build_fid.ps1 -Target $t *> $log }
    }
  }
}
$jobs | Wait-Job | Out-Null
foreach ($t in ($Lanes -join ',') -split ',') {
  $log = Join-Path $root "work\fid-$Mode-$t.log"
  $n = (Select-String $log -Pattern 'RustFidPopulate: ' -ErrorAction SilentlyContinue).Count
  "== ${t}: $n libraries added"
  Select-String $log -Pattern 'ERROR|Exception' -ErrorAction SilentlyContinue | Select-Object -First 3 | ForEach-Object { '   ' + $_.Line }
  Get-Content $log -Tail 1 -ErrorAction SilentlyContinue
}
