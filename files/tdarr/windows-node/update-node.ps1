# Upgrade the Tdarr node in C:\Tdarr_Node to a given version. Idempotent; run as admin (SYSTEM/Administrator).
# Usage: powershell -ExecutionPolicy Bypass -File update-node.ps1 -Version 3.10.00
param([Parameter(Mandatory=$true)][string]$Version)
$ErrorActionPreference = 'Stop'
$dir = 'C:\Tdarr_Node'; $marker = "$dir\.version"
if ((Test-Path $marker) -and ((Get-Content $marker -Raw).Trim() -eq $Version)) { Write-Output "UNCHANGED $Version"; exit 0 }
$zip = "C:\tdarr_temp\Tdarr_Node_$Version.zip"; $stage = "C:\tdarr_temp\node_stage"; $keep = "C:\tdarr_temp\node_keep"
New-Item -ItemType Directory -Force C:\tdarr_temp | Out-Null
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
Invoke-WebRequest "https://storage.tdarr.io/versions/$Version/win32_x64/Tdarr_Node.zip" -OutFile $zip -UseBasicParsing
Remove-Item $stage,$keep -Recurse -Force -ErrorAction SilentlyContinue
Expand-Archive $zip $stage -Force
$src = if (Test-Path "$stage\Tdarr_Node.exe") { $stage } else { (Get-ChildItem $stage -Directory | Select-Object -First 1).FullName }
if (-not (Test-Path "$src\Tdarr_Node.exe")) { throw "Tdarr_Node.exe not found in zip" }
# stop watcher + node
schtasks /End /TN tdarr-watch 2>$null | Out-Null
Get-Process | Where-Object { $_.Name -like 'Tdarr_Node*' -or $_.Name -eq 'ffmpeg' } | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep 3
# keep our custom files, swap in new files, restore ours
New-Item -ItemType Directory -Force $keep | Out-Null
foreach ($f in 'run-tdarr-node.cmd','tdarr-watch.ps1') { Copy-Item "$dir\$f" $keep -Force }
Copy-Item "$src\*" $dir -Recurse -Force
foreach ($f in 'run-tdarr-node.cmd','tdarr-watch.ps1') { Copy-Item "$keep\$f" $dir -Force }
Set-Content $marker $Version
Remove-Item $zip,$stage,$keep -Recurse -Force -ErrorAction SilentlyContinue
schtasks /Run /TN tdarr-watch | Out-Null
Write-Output "UPDATED $Version"
