# Tdarr flow: H265 Safe (video only)
Reference export of flow `h265safe01` (live in Tdarr appdata DB on saturn, not deployed by Ansible).
Restore: POST /api/v2/cruddb {"data":{"collection":"FlowsJSONDB","mode":"insert","docID":"h265safe01","obj":<json>}}.
HEVC QSV CQ20 slow, MKV, audio/subs copied; skips hevc/av1; gates: duration +-0.5%, size 20-95%, thorough health check before replacing the original.
Libraries Movies/TV: filterCodecsSkip=hevc,av1, global queueSortType=sortSizeLargest.

## YouTube New library (id `yTnew0001`, `/media/youtube_new/`)
Cloned from TV settings (flow h265safe01). Ignores `.archive,.youtarr_tmp,.poster_backup_1116,orig-thumbs`. Library files under `__Motorsports/<Show>/Season NN/` are hardlinked to `.archive/`, so a transcode alone saves nothing: `files/tdarr/archive_cleanup.py` (installed hourly by `playbooks/tdarr-archive-cleanup.yml`) deletes archive copies once the library copy is a smaller, newer, unlinked file with the same `[videoid]`.

Flow `h265yt27` (`h265yt27.flow.json`): copy of h265safe01 with QSV CQ27, used by the YouTube New library (low-bitrate H.264 sources came out ~170% of original at CQ20).

## YouTube (`yTold0001`, `/media/youtube/`) and DVR (`dvr000001`, `/media/dvr/`) libraries
Added 2026-12-03 by cloning YouTube New settings via `cruddb` insert (`LibrarySettingsJSONDB`), then `POST scan-files` with `{"data":{"scanConfig":{"dbID":<id>,"arrayOrPath":<path>,"mode":"scanFindNew"}}}`. YouTube uses flow h265yt27 (ignores `.youtarr_tmp`); DVR (NFL .ts recordings, output becomes .mkv) uses h265safe01. Neither tree has hardlinks. Libraries live only in Tdarr's DB (not templated in Ansible).

## iGPU nodes
`roles/tdarr_node` + `playbooks/tdarr-nodes.yml`: LXC 140 on neptune (neptune-qsv, 10.20.0.57), LXC 141 on jupiter (jupiter-qsv, 10.20.0.58), 1 GPU worker each. Neptune measured 130 fps HEVC QSV.
