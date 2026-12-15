# Links every downloaded std version of one or more targets (tools\build_std.py), skipping
# versions already built. usage: powershell -File tools\build_std_all.ps1 -Targets t1,t2
param([string[]]$Targets = @('i686-pc-windows-msvc', 'x86_64-pc-windows-gnu', 'x86_64-unknown-linux-gnu', 'x86_64-unknown-linux-musl'))
$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $PSScriptRoot
$Targets = @($Targets | ForEach-Object { $_ -split ',' })
$jobs = foreach ($t in $Targets) {
  Start-Job -ArgumentList $root, $t -ScriptBlock {
    param($root, $t)
    Set-Location $root
    $dir = if ($t -eq 'x86_64-pc-windows-msvc') { 'work\std' } else { "work\std-$t" }
    $ext = if ($t -like '*linux*') { 'so' } else { 'dll' }
    New-Item -ItemType Directory -Force $dir | Out-Null
    $vers = Get-ChildItem corpus\rust-std -Directory | Where-Object { Test-Path (Join-Path $_.FullName $t) } |
      Sort-Object { [int]($_.Name.Split('.')[1]) }
    foreach ($v in $vers) {
      $out = Join-Path $dir "rust-$($v.Name).$ext"
      if ((Test-Path $out) -and (Test-Path ([IO.Path]::ChangeExtension($out, '.syms')))) { continue }
      python -I tools\build_std.py (Join-Path $v.FullName $t) -o $out --target $t 2>&1
    }
  }
}
$jobs | Wait-Job | Receive-Job
