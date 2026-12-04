# Tdarr Windows NVENC node: tb-simrig (10.10.0.99, RTX 5070)

Manual setup (not yet automated; ansible has no Windows inventory). Secrets are NOT in this repo.

- SSH: `Administrator@10.10.0.99` (hermes key in `C:\ProgramData\ssh\administrators_authorized_keys`; default shell is cmd).
- OMV user `tdarrnode` (group `users`, nologin), rw privilege on the `media` SMB share. Password in `~/.config/tdarr-node/env` on the Hermes host.
- Node 3.08.00 (must match server version) unzipped to `C:\Tdarr_Node` from `https://storage.tdarr.io/versions/<ver>/win32_x64/Tdarr_Node.zip`.
- IMPORTANT: the node reads its config from `C:\configs\Tdarr_Node_Config.json` (RootDataPath is `C:\`), not `C:\Tdarr_Node\configs`. Logs: `C:\logs`.
- Scheduled task `tdarr-watch` (SYSTEM, ONSTART) runs `C:\Tdarr_Node\tdarr-watch.ps1`: loops every 10s, kills the node + ffmpeg while any iRacing process (iRacingSim64DX11/DX12, iRacingUI) is running, and (re)starts `run-tdarr-node.cmd` 60s after iRacing closes and at boot. Log: `C:\logs\tdarr-watch.log`. The old `tdarr-node` task was removed.
- Server-side worker limits (per node ID): transcodegpu=1, everything else 0.
- Manual stop (watcher will restart it within ~10s unless you also `schtasks /End /TN tdarr-watch`): kill `Tdarr_Node*` and `ffmpeg` (`taskkill /f /im ffmpeg.exe`). Resume with `schtasks /Run /TN tdarr-watch`.
- Pilot (V for Vendetta 4 min clip, 1080p h264): hevc_nvenc p6 -qp 20 -> 20% of source size, SSIM 0.9866 (QSV pilot was 0.986). `-cq 20` would give 53% / 0.990. Flow plugin picks NVENC automatically with `-qp`.

- Version sync: `playbooks/tdarr-windows-node.yml` (imported by compose.yml and compose-update.yml) reads the server version from http://10.20.0.49:8265/api/v2/status and runs `update-node.ps1` on the node over ssh (keeps run-tdarr-node.cmd + tdarr-watch.ps1, marker `C:\Tdarr_Node\.version`). Skips with a warning if the PC is off; re-run the playbook later.

## llama-swap on tb-simrig (RTX 5070)

`tdarr-watch.ps1` also manages llama-swap (`C:\llama-swap`, listens on :8080): killed (with llama-server) while iRacing runs, started 60s after it closes and at boot. Config source: `llama-swap-config.yaml` (copy to `C:\llama-swap\config.yaml`). Models (not in repo) live in `C:\llama-swap\models`: gemma-4-12b-it-qat-q4_0 + mmproj, Qwen3.8-9B-Q5_K_M. Hermes aux slots title_generation, memory_query_rewrite, mcp, vision use it, with fallback to CB-GAMING qwen38 then Haiku.

While iRacing is open the watcher runs `llama-stub503.ps1` on :8080 (copy to `C:\llama-swap\`). Windows Firewall drops SYNs to closed ports, so without it clients wait out their full timeout; the stub returns an instant 503 and Hermes falls back to the 3090/Haiku.
