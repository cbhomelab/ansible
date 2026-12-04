# Stops the Tdarr node AND llama-swap (local LLM on :8080) while iRacing is running; starts both otherwise (incl. at boot).
$iracing = 'iRacingSim64DX11','iRacingSim64DX12','iRacingSim64','iRacingUI'
$nodeProcs = 'Tdarr_Node','Tdarr_Node_Rust','ffmpeg','ffprobe'
$llmProcs = 'llama-swap','llama-server'
$llmDir = 'C:\llama-swap'
$log = 'C:\logs\tdarr-watch.log'
function Log($m){ "$(Get-Date -Format s) $m" | Add-Content $log }
function LlmUp { [bool](Get-Process -Name llama-swap -ErrorAction SilentlyContinue) }
function StubProcs { Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" | Where-Object { $_.CommandLine -like '*llama-stub503*' } }
function StubUp { [bool](StubProcs) }
function NodeUp { [bool](Get-Process -Name Tdarr_Node -ErrorAction SilentlyContinue) }
$wasRacing = $false
Log 'watcher started'
while ($true) {
  $racing = [bool](Get-Process -Name $iracing -ErrorAction SilentlyContinue)
  if ($racing) {
    if ((NodeUp) -or (Get-Process -Name ffmpeg -ErrorAction SilentlyContinue)) {
      Log 'iRacing running: stopping Tdarr node'
      Get-Process -Name $nodeProcs -ErrorAction SilentlyContinue | Stop-Process -Force
    }
    if (Get-Process -Name $llmProcs -ErrorAction SilentlyContinue) {
      Log 'iRacing running: stopping llama-swap'
      Get-Process -Name $llmProcs -ErrorAction SilentlyContinue | Stop-Process -Force
      Start-Sleep 2
    }
    if ((-not (StubUp)) -and (-not (LlmUp)) -and (Test-Path "$llmDir\llama-stub503.ps1")) {
      Log 'starting 503 stub on :8080'
      Start-Process -FilePath powershell.exe -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File',"$llmDir\llama-stub503.ps1" -WindowStyle Hidden
    }
  } else {
    if ($wasRacing) { Log 'iRacing closed: waiting 60s'; Start-Sleep 60; if (Get-Process -Name $iracing -ErrorAction SilentlyContinue) { continue } }
    if (-not (NodeUp)) {
      Log 'starting Tdarr node'
      Start-Process -FilePath 'C:\Tdarr_Node\run-tdarr-node.cmd' -WindowStyle Hidden
      Start-Sleep 30
    }
    if ((-not (LlmUp)) -and (Test-Path "$llmDir\llama-swap.exe")) {
      if (StubUp) { Log 'stopping 503 stub'; StubProcs | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }; Start-Sleep 2 }
      Log 'starting llama-swap'
      Start-Process -FilePath "$llmDir\llama-swap.exe" -ArgumentList '-config',"$llmDir\config.yaml",'-listen','0.0.0.0:8080' -WorkingDirectory $llmDir -WindowStyle Hidden -RedirectStandardOutput "$llmDir\llama-swap.out.log" -RedirectStandardError "$llmDir\llama-swap.err.log"
    }
  }
  $wasRacing = $racing
  Start-Sleep 10
}
