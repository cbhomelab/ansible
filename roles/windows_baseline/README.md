# windows_baseline (CB-GAMING)

Windows 11 Pro over OpenSSH + PowerShell, no Python on the target, so only
`ansible.windows` / `community.windows` modules are used.

    ansible-playbook playbooks/windows.yml                 # idempotent config
    ansible-playbook playbooks/windows.yml --tags updates  # winget + Windows Update (opt-in)

Manages: sshd (key-only, validated with `sshd -t` before restart, admin key
file append-only + ACL), SMBv1 off, RDP NLA, built-in Administrator disabled,
firewall + Defender on, timezone, Ultimate Performance power plan / never sleep.

Deliberately NOT managed: UAC (EnableLUA is a REG_SZ here - audit first),
winget pins in `windows_baseline_winget_exclude` (ViGEm, WSL, Tailscale),
automatic restarts after updates (`windows_baseline_update_reboot: false`).

## Password enforcement caveat

`windows_baseline_update_password: always` (default) resets the account password to the Bitwarden value on every run. If the live password differs, that is an admin reset and invalidates the user's DPAPI master keys: saved logins in Steam, Discord, Electron apps and Apollo are lost and must be re-entered. cb-gaming uses `on_create` for this reason. Autologon (`windows_baseline_autologon_user`) reads the same Bitwarden password, so keep the Bitwarden item equal to the real password.
