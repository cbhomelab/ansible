#!/usr/bin/env python3
"""Pushover helper. Creds from ~/.config/pushover/env (PUSHOVER_USER, PUSHOVER_TOKEN).
send(title, message, priority=0, url=None, url_title=None, image_url=None, sound=None, html=True, ttl=None) -> bool
Message is cut to 1024 chars, title to 250. Image (<=2.5MB) is downloaded and uploaded as attachment."""
import io, json, re, urllib.request, uuid
from pathlib import Path

API = "https://api.pushover.net/1/messages.json"


def _env():
    d = {}
    for l in (Path.home() / ".config/pushover/env").read_text().splitlines():
        if "=" in l:
            k, v = l.split("=", 1)
            d[k.strip()] = v.strip()
    return d


ICON_BASE = "https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/png/"
# keyword (lowercase, matched in text) -> dashboard-icons slug. First/longest match wins.
ALIASES = {
    "proxmox": "proxmox", "neptune": "proxmox", "vzdump": "proxmox", "pve": "proxmox",
    "hass": "home-assistant", "home assistant": "home-assistant", "homeassistant": "home-assistant",
    "plex": "plex", "jellyfin": "jellyfin", "pihole": "pi-hole", "pi-hole": "pi-hole", "unifi": "unifi",
    "opnsense": "opnsense", "mattermost": "mattermost", "forgejo": "forgejo", "npm": "nginx-proxy-manager",
    "nginx": "nginx-proxy-manager", "borg": "borg", "grafana": "grafana", "prometheus": "prometheus",
    "alertmanager": "alertmanager", "tailscale": "tailscale", "sonarr": "sonarr", "radarr": "radarr",
    "lidarr": "lidarr", "prowlarr": "prowlarr", "overseerr": "overseerr", "jellyseerr": "jellyseerr",
    "qbittorrent": "qbittorrent", "frigate": "frigate", "openmediavault": "openmediavault", "omv": "openmediavault",
    "saturn": "openmediavault", "steam": "steam", "tdarr": "tdarr", "stash": "stash", "navidrome": "navidrome",
    "freshrss": "freshrss", "minecraft": "minecraft", "bazarr": "bazarr", "unbound": "unbound",
    "mosquitto": "mosquitto", "ollama": "ollama", "gluetun": "gluetun", "docker": "docker", "wan": "opnsense",
    "claude": "claude-ai", "teams": "github",
}


def icon_for(text, default=None):
    """Pick a service logo slug by scanning text for known service names."""
    t = (text or "").lower()
    best = None
    for k, v in ALIASES.items():
        m = re.search(r"(?<![a-z0-9])" + re.escape(k) + r"(?![a-z0-9])", t)
        if m and (best is None or m.start() < best[0]):
            best = (m.start(), v)
    return best[1] if best else default


def _padded_icon(slug):
    """Logo shrunk to 75% on a transparent 512px canvas so iOS's thumbnail crop doesn't clip the edges."""
    import subprocess
    cache = Path.home() / ".hermes/cache/icons"
    cache.mkdir(parents=True, exist_ok=True)
    out = cache / (slug + ".png")
    if out.exists():
        return out.read_bytes()
    raw = _fetch_image(ICON_BASE + slug + ".png")
    if not raw:
        return None
    src = cache / (slug + ".src.png")
    src.write_bytes(raw)
    ff = next(iter(sorted((Path.home() / ".hermes/tools").glob("ffmpeg*/bin/ffmpeg"))), "ffmpeg")
    r = subprocess.run([str(ff), "-y", "-loglevel", "error", "-i", str(src), "-vf",
                        "scale=384:384,format=rgba,pad=512:512:64:64:color=0x00000000", str(out)])
    src.unlink(missing_ok=True)
    return out.read_bytes() if r.returncode == 0 and out.exists() else raw


def _fetch_image(url):
    try:
        r = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        data = urllib.request.urlopen(r, timeout=10).read(2_600_000)
        return data if 0 < len(data) <= 2_500_000 else None
    except Exception:
        return None


def send(title, message, priority=0, url=None, url_title=None, image_url=None, sound=None, html=True, ttl=None, icon=None):
    icon_bytes = _padded_icon(icon) if icon and not image_url else None
    e = _env()
    f = {"token": e["PUSHOVER_TOKEN"], "user": e["PUSHOVER_USER"], "title": title[:250],
         "message": message[:1024], "priority": str(priority)}
    if html: f["html"] = "1"
    if url: f["url"] = url
    if url_title: f["url_title"] = url_title[:100]
    if sound: f["sound"] = sound
    if ttl: f["ttl"] = str(ttl)
    b = uuid.uuid4().hex
    body = io.BytesIO()
    for k, v in f.items():
        body.write(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    img = icon_bytes or (_fetch_image(image_url) if image_url else None)
    if img:
        ext, mime = ("png", "png") if img[:4] == b"\x89PNG" else ("jpg", "jpeg")
        body.write(f'--{b}\r\nContent-Disposition: form-data; name="attachment"; filename="image.{ext}"\r\n'
                   f'Content-Type: image/{mime}\r\n\r\n'.encode() + img + b"\r\n")
    body.write(f"--{b}--\r\n".encode())
    req = urllib.request.Request(API, data=body.getvalue(),
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}"}, method="POST")
    try:
        return json.loads(urllib.request.urlopen(req, timeout=20).read()).get("status") == 1
    except Exception as ex:
        print("pushover failed:", ex)
        return False


def _md_to_html(t):
    import html, re
    t = html.escape(t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"`([^`]+)`", r"<tt>\1</tt>", t)
    t = re.sub(r"(?<![\w*])_([^_\n]+)_(?![\w*])", r"<i>\1</i>", t)
    return t


def mirror(title, priority=0, fail_words=("FAILED", "failed"), sound=None, icon=None, autoicon=False):
    """Tee this script's stdout; at exit, push whatever was printed (if anything) to Pushover.
    Output still flows to stdout, so the existing cron delivery (Mattermost) is unchanged.
    Failure-looking output is bumped to priority 1."""
    import atexit, sys

    class Tee:
        def __init__(self, real): self.real, self.buf = real, []
        def write(self, s): self.buf.append(s); return self.real.write(s)
        def flush(self): self.real.flush()
        def __getattr__(self, n): return getattr(self.real, n)

    tee = Tee(sys.stdout)
    sys.stdout = tee

    def _push():
        text = "".join(tee.buf).strip()
        if not text:
            return
        bad = any(w in text for w in fail_words)
        send(("⚠️ " if bad else "") + title, _md_to_html(text), priority=max(priority, 1) if bad else priority,
             sound=sound or ("siren" if bad else None),
             icon=(icon_for(text, icon) if autoicon else icon))
    atexit.register(_push)
