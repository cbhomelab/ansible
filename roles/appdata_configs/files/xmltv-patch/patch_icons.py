#!/usr/bin/env python3
"""Fetch the Schedules Direct hosted XMLTV and replace weak programme art with title cards.

A programme gets a generated 2:3 title card when it
  * has no <icon>, or
  * is a sports programme (SD supplies generic stock art for those, not posters).
Everything else (real posters) passes through untouched. Movies keep SD art.

Env: SD_XMLTV_URL (secret), OUT_DIR (served by xml_proxy), CARD_BASE_URL (public URL of OUT_DIR/cards).
Output: OUT_DIR/xmltv_sd.xml (atomic) + OUT_DIR/cards/<hash>.png (cached, pruned after 21 days unused).
On download/parse failure the previous output is left in place and the script exits non-zero.
"""
import gzip, hashlib, io, os, sys, time, textwrap, colorsys, urllib.request
from xml.etree import ElementTree as ET
from PIL import Image, ImageDraw, ImageFont

URL = os.environ["SD_XMLTV_URL"]
OUT = os.environ.get("OUT_DIR", "/xmltv")
BASE = os.environ.get("CARD_BASE_URL", "http://10.40.0.15/cards").rstrip("/")
CARDS = os.path.join(OUT, "cards")
W, H = 480, 720

SPORTS = {
    "Sports", "Sports event", "Sports non-event", "Sports talk", "Classic sport event", "Playoff sports",
    "Multi-sport event", "Action sports", "Acrobatics & tumbling", "Alpine skiing", "Archery", "Arm wrestling",
    "Australian rules football", "Auto racing", "Baseball", "Basketball", "Biathlon", "Bicycle racing", "Boat racing",
    "Bobsled", "Bowling", "Boxing", "Bull riding", "Cricket", "Curling", "Cycling", "Darts", "Dog racing",
    "Drag racing", "Esports", "Fencing", "Figure skating", "Fishing", "Football", "Golf", "Hockey", "Horse racing",
    "Lacrosse", "Luge", "Mixed martial arts", "Motorcycle racing", "Motorsports", "Mountain biking", "Olympics",
    "Pickleball", "Polo", "Pool", "Pro wrestling", "Rodeo", "Road cycling", "Rugby", "Rugby union", "Running",
    "Sailing", "Skeleton", "Skiing", "Snooker", "Soccer", "Softball", "Surfing", "Swimming", "Tennis",
    "Track/field", "Triathlon", "Volleyball", "Water polo", "Weightlifting", "Winter Olympics", "Wrestling",
}


FONT_PATHS = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]


def font(size):
    for fp in FONT_PATHS:
        if os.path.exists(fp):
            return ImageFont.truetype(fp, size)
    return ImageFont.load_default(size)


def card_path(title, label):
    h = hashlib.sha1(f"{title}|{label}".encode()).hexdigest()[:16]
    return h, os.path.join(CARDS, h + ".png")


def make_card(title, label, path):
    hue = int(hashlib.md5(title.encode()).hexdigest()[:6], 16) % 360 / 360
    top = tuple(int(255 * v) for v in colorsys.hls_to_rgb(hue, 0.30, 0.55))
    bot = tuple(int(255 * v) for v in colorsys.hls_to_rgb(hue, 0.10, 0.50))
    img = Image.new("RGB", (W, H))
    px = ImageDraw.Draw(img)
    for y in range(H):
        t = y / (H - 1)
        px.line([(0, y), (W, y)], fill=tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3)))
    d = ImageDraw.Draw(img)
    d.rectangle([32, 40, W - 32, 46], fill=(255, 255, 255))
    size = 64
    while True:
        f = font(size)
        lines = textwrap.wrap(title, width=max(8, int(W - 80) // max(1, int(size * 0.55))))
        widest = max(d.textlength(l, font=f) for l in lines)
        if (widest <= W - 64 and len(lines) * size * 1.2 <= H - 300) or size <= 28:
            break
        size -= 4
    lh = int(size * 1.2)
    y = (H - lh * len(lines)) // 2
    for l in lines:
        d.text(((W - d.textlength(l, font=f)) / 2, y), l, font=f, fill=(255, 255, 255))
        y += lh
    if label:
        lf = font(30)
        d.text(((W - d.textlength(label.upper(), font=lf)) / 2, H - 110), label.upper(), font=lf, fill=(235, 235, 235))
    img.save(path, "PNG", optimize=True)


def main():
    os.makedirs(CARDS, exist_ok=True)
    os.chmod(CARDS, 0o755)
    req = urllib.request.Request(URL, headers={"User-Agent": "xmltv-patch/1"})
    raw = None
    for attempt in range(4):
        try:
            raw = urllib.request.urlopen(req, timeout=180).read()
            break
        except Exception as e:  # SD front end returns sporadic 504s
            print(f"download attempt {attempt + 1} failed: {e}", file=sys.stderr)
            time.sleep(20 * (attempt + 1))
    if raw is None:
        sys.exit("download failed; previous output kept")
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    root = ET.fromstring(raw)
    if len(root.findall("programme")) < 100:
        sys.exit("implausibly small guide; previous output kept")

    used, patched, sports_n, empty_n = set(), 0, 0, 0
    for p in root.findall("programme"):
        title = (p.findtext("title") or "").strip()
        if not title:
            continue
        cats = [c.text for c in p.findall("category") if c.text]
        progid = next((e.text for e in p.findall("episode-num") if e.get("system") == "dd_progid"), "") or ""
        icon = p.find("icon")
        is_sport = any(c in SPORTS for c in cats) and not progid.startswith("MV")
        if icon is not None and not is_sport:
            continue
        label = next((c for c in cats if c in SPORTS), "") if is_sport else (cats[0] if cats else "")
        if label in ("Series", "Special", "Event"):
            label = ""
        h, path = card_path(title, label)
        if not os.path.exists(path):
            make_card(title, label, path)
        os.utime(path)
        used.add(h)
        if icon is None:
            icon = ET.Element("icon")
            # XMLTV order: icon sits after category/length/date; appending before episode-num is DTD-valid enough for consumers
            idx = next((i for i, ch in enumerate(list(p)) if ch.tag in ("country", "episode-num", "video", "audio", "new", "live")), len(p))
            p.insert(idx, icon)
            empty_n += 1
        else:
            sports_n += 1
        icon.attrib.clear()
        icon.set("src", f"{BASE}/{h}.png")
        icon.set("width", str(W))
        icon.set("height", str(H))
        patched += 1

    tmp = os.path.join(OUT, ".xmltv_sd.xml.tmp")
    ET.ElementTree(root).write(tmp, encoding="utf-8", xml_declaration=True)
    os.replace(tmp, os.path.join(OUT, "xmltv_sd.xml"))
    os.chmod(os.path.join(OUT, "xmltv_sd.xml"), 0o644)

    cutoff = time.time() - 21 * 86400
    for f in os.listdir(CARDS):
        fp = os.path.join(CARDS, f)
        if f.endswith(".png") and f[:-4] not in used and os.path.getmtime(fp) < cutoff:
            os.remove(fp)
        elif f.endswith(".png"):
            os.chmod(fp, 0o644)
    print(f"programmes={len(root.findall('programme'))} patched={patched} (sports={sports_n}, no-icon={empty_n}) cards_used={len(used)}")


if __name__ == "__main__":
    main()
