#!/usr/bin/env python3
"""Private client galleries for the Studio Gallery skill. Standard library only; resizing uses whichever
of Pillow, macOS `sips` or ImageMagick is on the computer. It makes no network connections and sends nothing.

  gallery.py status <folder>                          where galleries live here, and what is set
  gallery.py new <folder> --name "Maya and Jon" --from <photo folder>
                 [--date 2026-10-17] [--place "Juniper Hall, Riverton"] [--size 1600] [--spread 120]
                 [--site <website folder>]   make a gallery from a folder of finished photos
  gallery.py add <folder> <gallery> [--from <photo folder>] [--replace] [--all]
                                                    bring in new photos and re-make changed ones. --replace: photos
                                                    in another folder with the same file names are new versions.
                                                    --all: also the photos an earlier --spread left out
  gallery.py remove <folder> <gallery> <numbers>      take photos out, by the number shown under each one
  gallery.py move <folder> <gallery> <numbers> --after <n> | --before <n> | --first | --last
  gallery.py order <folder> <gallery> time|name       put the whole gallery back in order
  gallery.py candidates <folder> <gallery> [--count 12]
                                                    a few small copies spread across the day, to choose a cover from
  gallery.py cover <folder> <gallery> <number or file name>
  gallery.py section <folder> <gallery> <number> "<title>"    start a titled part at that photo ("" removes it)
  gallery.py set <folder> <gallery> <key> <value> [...]       title, date, place, note, expires, download
  gallery.py studio <folder> <key> <value> [...]      name, email, url, address, forms (netlify or none)
  gallery.py list <folder>                            every gallery: photos, size, state, expiry
  gallery.py show <folder> <gallery>                  one gallery in full, with its address
  gallery.py favorites <folder> <gallery> "<pasted list>" [--copy-to <folder>]
                                                    turn the client's numbers back into original file names
  gallery.py message <folder> <gallery>               a plain draft of the delivery message, for them to send
  gallery.py relink <folder> <gallery>                give the gallery a new private address
  gallery.py down <folder> <gallery> [--forget]       take a gallery out of the published folder
  gallery.py build <folder> <gallery>                 write the page again, and any photo that is missing
  gallery.py sample <folder> [--count 24]             a gallery of plain placeholder images, to see how it works
  gallery.py help

<folder> is the project folder: a website project made with the Studio Website skill (the folder with `site`
in it), or any empty folder for galleries that stand alone. <gallery> is its id, or any part of its title that matches exactly one gallery.
Numbers are written like  12 15-18 40.

Originals are only ever read. Web copies are JPEG with camera, location and other private details removed;
the creator and copyright lines are kept when the original has them.
"""
import concurrent.futures
import datetime
import hashlib
import html
import json
import os
import re
import secrets
import shutil
import struct
import subprocess
import sys
import tempfile
import time

IMAGE_EXT = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".heic", ".heif", ".webp")
RAW_EXT = (".cr2", ".cr3", ".nef", ".arw", ".raf", ".dng", ".orf", ".rw2")
VIEW_EDGE, THUMB_EDGE = 1600, 600
VIEW_QUALITY, THUMB_QUALITY = 80, 70
MIN_EDGE, MAX_EDGE = 1200, 2400
EASY_UPLOAD_MB = 50          # the host's own advice for drag-and-drop publishing
SRGB = "/System/Library/ColorSync/Profiles/sRGB Profile.icc"
SLUG_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"   # no look-alikes: 0 o 1 l i
SLUG_LENGTH = 16                                    # about 79 bits: not guessable
PAGE_MARK = '<meta name="generator" content="studio-gallery private page">'
RULE_START = "# studio-gallery: start (private client galleries; taken out again when the last gallery comes down)"
RULE_END = "# studio-gallery: end"
HEADER_RULE = [RULE_START, "/g/*", "  X-Robots-Tag: noindex, nofollow, noimageindex", "  Referrer-Policy: no-referrer", RULE_END]
IGNORE_LINE = "site/g/"
GALLERY_KEYS = ("title", "date", "place", "note", "expires", "download")
STUDIO_KEYS = ("name", "email", "url", "address", "forms")


def say(*a):
    print(*a)


def fail(msg):
    print("Stopped: " + msg)
    sys.exit(1)


def slug(text):
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s or "gallery"


def posix(path):
    return path.replace(os.sep, "/")


def esc(text):
    return html.escape(str(text), quote=True)


def read_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default
    except json.JSONDecodeError as e:
        fail("%s is not valid JSON (%s). Nothing was changed." % (path, e))


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, path)


def read_text(path):
    with open(path, encoding="utf-8", newline="") as f:
        return f.read()


def write_text(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    os.replace(tmp, path)


def inside(child, parent):
    child, parent = os.path.realpath(child), os.path.realpath(parent)
    return child == parent or child.startswith(parent.rstrip(os.sep) + os.sep)


def natural(name):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", name)]


def mb(n):
    return n / (1024.0 * 1024.0)


def mbs(n):
    """A size in MB, as people write it."""
    v = mb(n)
    return "%.1f MB" % v if v < 10 else "%.0f MB" % v


def nice_date(text):
    """'2026-10-17' becomes 'October 17, 2026'. Anything else is shown as written."""
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", (text or "").strip())
    if not m:
        return (text or "").strip()
    try:
        d = datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return text
    return "%s %d, %d" % (d.strftime("%B"), d.day, d.year)


# ---------------------------------------------------------------- photo details (EXIF), read and written by hand

def _segments(path, limit=1024 * 1024):
    """Yield (marker, payload) for the header segments of a JPEG."""
    try:
        with open(path, "rb") as f:
            data = f.read(limit)
    except OSError:
        return
    if data[:2] != b"\xff\xd8":
        return
    i = 2
    while i + 4 <= len(data) and data[i] == 0xFF:
        marker, size = data[i + 1], struct.unpack(">H", data[i + 2:i + 4])[0]
        if marker == 0xDA:
            return
        yield marker, data[i + 4:i + 2 + size]
        i += 2 + size


def _ifd_entries(t, off, e):
    out = {}
    if off + 2 > len(t):
        return out
    n = struct.unpack(e + "H", t[off:off + 2])[0]
    for k in range(n):
        p = off + 2 + k * 12
        if p + 12 > len(t):
            break
        tag, typ, count = struct.unpack(e + "HHI", t[p:p + 8])
        out[tag] = (typ, count, t[p + 8:p + 12])
    return out


def _ascii(t, entry, e):
    typ, count, raw = entry
    if typ != 2 or count < 1:
        return ""
    if count <= 4:
        data = raw[:count]
    else:
        off = struct.unpack(e + "I", raw)[0]
        data = t[off:off + count]
    return data.split(b"\x00")[0].decode("utf-8", "replace").strip()


def read_tiff_facts(t):
    """Capture time, creator, copyright, orientation and whether a location is stored, from an EXIF block."""
    facts = {"taken": "", "artist": "", "copyright": "", "gps": False, "orientation": 1}
    if len(t) < 8 or t[:2] not in (b"II", b"MM"):
        return facts
    e = "<" if t[:2] == b"II" else ">"
    ifd0 = _ifd_entries(t, struct.unpack(e + "I", t[4:8])[0], e)
    if 0x013B in ifd0:
        facts["artist"] = _ascii(t, ifd0[0x013B], e)
    if 0x8298 in ifd0:
        facts["copyright"] = _ascii(t, ifd0[0x8298], e)
    if 0x0112 in ifd0 and ifd0[0x0112][0] == 3:
        v = struct.unpack(e + "H", ifd0[0x0112][2][:2])[0]
        facts["orientation"] = v if 1 <= v <= 8 else 1
    if 0x8825 in ifd0:
        gps = _ifd_entries(t, struct.unpack(e + "I", ifd0[0x8825][2])[0], e)
        facts["gps"] = any(tag in gps for tag in (1, 2, 3, 4))
    taken, sub = "", ""
    if 0x8769 in ifd0:
        ex = _ifd_entries(t, struct.unpack(e + "I", ifd0[0x8769][2])[0], e)
        if 0x9003 in ex:
            taken = _ascii(t, ex[0x9003], e)
        if 0x9291 in ex:
            sub = _ascii(t, ex[0x9291], e)
    if not taken and 0x0132 in ifd0:
        taken = _ascii(t, ifd0[0x0132], e)
    m = re.match(r"^(\d{4})[:\-](\d{2})[:\-](\d{2})[ T](\d{2}):(\d{2}):(\d{2})", taken)
    if m and m.group(1) != "0000":
        facts["taken"] = "%s-%s-%s %s:%s:%s" % m.groups() + ("." + sub if sub.isdigit() else "")
    return facts


def jpeg_facts(path):
    facts = {"taken": "", "artist": "", "copyright": "", "gps": False, "orientation": 1}
    xmp = b""
    for marker, body in _segments(path):
        if marker == 0xE1 and body[:6] == b"Exif\x00\x00":
            facts = read_tiff_facts(body[6:])
        elif marker == 0xE1 and body[:28] == b"http://ns.adobe.com/xap/1.0/":
            xmp = body
    if xmp and not (facts["artist"] and facts["copyright"]):
        text = xmp.decode("utf-8", "replace")
        for key, tag in (("artist", "creator"), ("copyright", "rights")):
            if not facts[key]:
                m = re.search(r"<dc:%s>.*?<rdf:li[^>]*>(.*?)</rdf:li>" % tag, text, re.S)
                if m:
                    facts[key] = html.unescape(m.group(1)).strip()
    return facts


def other_facts(path, be):
    """The same facts for a photo that is not a JPEG, asked of whichever tool can open it."""
    facts = {"taken": "", "artist": "", "copyright": "", "gps": False, "orientation": 1}
    try:
        if be == "pillow":
            from PIL import Image
            with Image.open(path) as im:
                ex = im.getexif()
                facts["artist"] = str(ex.get(0x013B, "") or "").strip()
                facts["copyright"] = str(ex.get(0x8298, "") or "").strip()
                taken = str(ex.get_ifd(0x8769).get(0x9003, "") or ex.get(0x0132, "") or "")
        elif be == "sips":
            o = run(["sips", "-g", "creation", "-g", "artist", "-g", "copyright", path])
            get = lambda k: (re.search(r"^\s*%s:\s*(.+)$" % k, o, re.M) or [None, ""])[1].strip()
            taken = get("creation")
            facts["artist"] = "" if get("artist") == "<nil>" else get("artist")
            facts["copyright"] = "" if get("copyright") == "<nil>" else get("copyright")
        else:
            o = run(["magick", "identify", "-format", "%[EXIF:DateTimeOriginal]\n%[EXIF:Artist]\n%[EXIF:Copyright]", path + "[0]"])
            parts = (o.split("\n") + ["", "", ""])[:3]
            taken, facts["artist"], facts["copyright"] = parts[0].strip(), parts[1].strip(), parts[2].strip()
        m = re.match(r"^(\d{4})[:\-](\d{2})[:\-](\d{2})[ T](\d{2}):(\d{2}):(\d{2})", taken or "")
        if m and m.group(1) != "0000":
            facts["taken"] = "%s-%s-%s %s:%s:%s" % m.groups()
    except Exception:
        pass
    return facts


def photo_facts(path, be):
    if path.lower().endswith((".jpg", ".jpeg")):
        return jpeg_facts(path)
    return other_facts(path, be)


def _ifd(entries, base):
    """One block of EXIF fields. entries: (tag, type, count, bytes). base: where this block starts."""
    entries = sorted(entries)
    size = 2 + 12 * len(entries) + 4
    out, extra = struct.pack(">H", len(entries)), b""
    for tag, typ, count, data in entries:
        if len(data) <= 4:
            val = data.ljust(4, b"\x00")
        else:
            val = struct.pack(">I", base + size + len(extra))
            extra += data + (b"\x00" if len(data) % 2 else b"")
        out += struct.pack(">HHI", tag, typ, count) + val
    return out + b"\x00\x00\x00\x00" + extra


def _text_field(tag, text):
    data = text.encode("utf-8") + b"\x00"
    return (tag, 2, len(data), data)


def make_exif(artist="", copyright="", taken="", location=None):
    """A small EXIF block. Published photos get creator and copyright only; taken and location are for samples and tests."""
    first = []
    if artist:
        first.append(_text_field(0x013B, artist))
    if copyright:
        first.append(_text_field(0x8298, copyright))
    exif_entries = [_text_field(0x9003, taken)] if taken else []
    gps_entries = []
    if location:
        def dms(value):
            value = abs(value)
            d = int(value)
            m = int((value - d) * 60)
            s = int(round(((value - d) * 60 - m) * 60 * 100))
            return struct.pack(">IIIIII", d, 1, m, 1, s, 100)
        lat, lon = location
        gps_entries = [(1, 2, 2, b"N\x00" if lat >= 0 else b"S\x00"), (2, 5, 3, dms(lat)),
                       (3, 2, 2, b"E\x00" if lon >= 0 else b"W\x00"), (4, 5, 3, dms(lon))]
    if not (first or exif_entries or gps_entries):
        return b""
    dummy = list(first) + ([(0x8769, 4, 1, b"\x00" * 4)] if exif_entries else []) + ([(0x8825, 4, 1, b"\x00" * 4)] if gps_entries else [])
    at = 8 + len(_ifd(dummy, 8))
    exif_block = _ifd(exif_entries, at) if exif_entries else b""
    gps_at = at + len(exif_block)
    gps_block = _ifd(gps_entries, gps_at) if gps_entries else b""
    real = list(first)
    if exif_entries:
        real.append((0x8769, 4, 1, struct.pack(">I", at)))
    if gps_entries:
        real.append((0x8825, 4, 1, struct.pack(">I", gps_at)))
    return b"Exif\x00\x00" + b"MM\x00\x2a\x00\x00\x00\x08" + _ifd(real, 8) + exif_block + gps_block


def clean_jpeg(path, exif=b"", keep_profile=True):
    """Remove EXIF, XMP, IPTC and comments from a JPEG in place, then put back only the block given."""
    with open(path, "rb") as f:
        data = f.read()
    if data[:2] != b"\xff\xd8":
        return
    out, i = [b"\xff\xd8"], 2
    block = b"\xff\xe1" + struct.pack(">H", len(exif) + 2) + exif if exif and len(exif) < 65000 else b""
    while i + 4 <= len(data) and data[i] == 0xFF:
        marker = data[i + 1]
        if marker == 0xDA:                       # start of the picture itself: keep the rest untouched
            break
        size = struct.unpack(">H", data[i + 2:i + 4])[0]
        if block and marker != 0xE0:             # our block goes right after the file's own opening segment
            out.append(block)
            block = b""
        drop = marker in (0xE1, 0xED, 0xFE) or (marker == 0xE2 and not keep_profile)
        if not drop:
            out.append(data[i:i + 2 + size])
        i += 2 + size
    if block:
        out.append(block)
    out.append(data[i:])
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(b"".join(out))
    os.replace(tmp, path)


def jpeg_pixels(path):
    for marker, body in _segments(path):
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC) and len(body) >= 5:
            h, w = struct.unpack(">HH", body[1:5])
            return w, h
    return 0, 0


# ---------------------------------------------------------------- resizing

def backend():
    try:
        import PIL  # noqa: F401
        return "pillow"
    except Exception:
        pass
    if sys.platform == "darwin" and shutil.which("sips"):
        return "sips"
    if shutil.which("magick"):
        return "magick"
    return None


def need_backend():
    be = backend()
    if be is None:
        fail("this computer has no tool I can resize photos with. Easiest fix: install Pillow with  "
             "python3 -m pip install Pillow  and run this again. On a Mac the built-in tool is used and nothing is needed.")
    return be


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip()[:300])
    return r.stdout


_SIPS_TURNS = None


def sips_turns(sample):
    """Whether this Mac's sips already turns a photo upright as it saves it. Worked out once, on a tiny copy."""
    global _SIPS_TURNS
    if _SIPS_TURNS is None:
        d = tempfile.mkdtemp()
        try:
            a, b = os.path.join(d, "a.jpg"), os.path.join(d, "b.jpg")
            run(["sips", "-s", "format", "jpeg", "-z", "40", "80", sample, "--out", a])
            clean_jpeg(a)
            before = jpeg_pixels(a)
            with open(a, "rb") as f:
                data = f.read()
            turn = (b"Exif\x00\x00MM\x00\x2a\x00\x00\x00\x08\x00\x01"
                    b"\x01\x12\x00\x03\x00\x00\x00\x01\x00\x06\x00\x00\x00\x00\x00\x00")
            with open(a, "wb") as f:
                f.write(data[:2] + b"\xff\xe1" + struct.pack(">H", len(turn) + 2) + turn + data[2:])
            run(["sips", "-s", "format", "jpeg", a, "--out", b])
            _SIPS_TURNS = jpeg_pixels(b) == (before[1], before[0])
        except Exception:
            _SIPS_TURNS = True
        finally:
            shutil.rmtree(d, ignore_errors=True)
    return _SIPS_TURNS


def out_orientation(path):
    for marker, body in _segments(path):
        if marker == 0xE1 and body[:6] == b"Exif\x00\x00":
            return read_tiff_facts(body[6:])["orientation"]
    return 1


def resize(src, dst, edge, quality, be, exif=b"", keep_profile=True):
    """Write a JPEG copy of src at dst: long edge at most `edge`, upright, private details removed. src is only read."""
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if be == "pillow":
        from PIL import Image, ImageOps
        with Image.open(src) as im:
            icc = im.info.get("icc_profile")
            im = ImageOps.exif_transpose(im)
            if im.mode not in ("RGB", "L"):
                im = im.convert("RGB")
            im.thumbnail((edge, edge), Image.LANCZOS)
            kw = {"quality": quality, "optimize": True, "progressive": True}
            if icc and keep_profile:
                kw["icc_profile"] = icc
            im.save(dst, "JPEG", **kw)
    elif be == "sips":
        cmd = ["sips", "-s", "format", "jpeg", "-s", "formatOptions", str(quality)]
        if os.path.exists(SRGB):
            cmd += ["-m", SRGB]
        run(cmd + ["-Z", str(edge), src, "--out", dst])
        turn = {3: "180", 6: "90", 8: "270"}.get(out_orientation(dst))
        if turn and not sips_turns(dst):
            run(["sips", "-r", turn, dst])
    else:
        run(["magick", src + "[0]", "-auto-orient", "-resize", "%dx%d>" % (edge, edge), "-quality", str(quality), dst])
    clean_jpeg(dst, exif, keep_profile)


def size_of(path, be):
    if path.lower().endswith((".jpg", ".jpeg")):
        w, h = jpeg_pixels(path)
        if w and h:
            return w, h
    if be == "pillow":
        from PIL import Image
        with Image.open(path) as im:
            return im.size
    if be == "sips":
        o = run(["sips", "-g", "pixelWidth", "-g", "pixelHeight", path])
        w, h = re.search(r"pixelWidth:\s*(\d+)", o), re.search(r"pixelHeight:\s*(\d+)", o)
        if not (w and h):
            raise RuntimeError("not a photo this computer can open")
        return int(w.group(1)), int(h.group(1))
    o = run(["magick", "identify", "-format", "%w %h", path + "[0]"])
    w, h = o.split()[:2]
    return int(w), int(h)


# ---------------------------------------------------------------- the home folder

def home_paths(root):
    root = os.path.abspath(root)
    return root, os.path.join(root, ".studio", "gallery.json"), os.path.join(root, ".studio", "galleries")


def open_home(root, create=False, site=None):
    root, cfg_path, _ = home_paths(root)
    cfg = read_json(cfg_path)
    if cfg is None:
        if not create:
            fail("no galleries have been made in '%s' yet. Start one with:  gallery.py new <folder> --name \"...\" --from <photo folder>" % root)
        if site:
            pub = os.path.abspath(site)
            if not os.path.isfile(os.path.join(pub, "index.html")):
                fail("'%s' does not look like a website folder: there is no index.html in it. Give the folder that gets published." % pub)
            mode = "site"
        elif os.path.isfile(os.path.join(root, "site", "index.html")):
            pub, mode = os.path.join(root, "site"), "site"
        elif os.path.isfile(os.path.join(root, "index.html")):
            fail("this folder looks like a website that gets published (it has an index.html). The working files, with "
                 "client names and file names in them, must not sit in a published folder. Give the folder above it as "
                 "<folder> and add  --site <this folder>.")
        else:
            pub, mode = os.path.join(root, "publish"), "standalone"
        if inside(root, pub):
            fail("the working folder would sit inside the published folder. Give a folder outside '%s' as <folder> and add  --site '%s'." % (pub, pub))
        os.makedirs(root, exist_ok=True)
        cfg = {"version": 1, "skill": "studio-gallery", "mode": mode,
               "publish": posix(os.path.relpath(pub, root)) if inside(pub, root) else pub,
               "studio": {"name": "", "email": "", "url": "", "address": "", "forms": "netlify" if mode == "site" else "none"}}
        write_json(cfg_path, cfg)
    cfg.setdefault("studio", {})
    return root, cfg


def publish_dir(root, cfg):
    p = cfg.get("publish", "publish")
    return p if os.path.isabs(p) else os.path.join(root, p)


def studio_of(root, cfg):
    """Studio details: what was set here wins, then the shared studio profile from the Website skill."""
    s = dict((k, (cfg.get("studio") or {}).get(k, "")) for k in STUDIO_KEYS)
    prof = read_json(os.path.join(root, ".studio", "profile.json")) or {}
    s["name"] = s["name"] or prof.get("studio_name", "") or ""
    s["email"] = s["email"] or prof.get("email", "") or ""
    if not s["address"] and prof.get("domain"):
        d = prof["domain"].strip().rstrip("/")
        s["address"] = d if d.startswith("http") else "https://" + d
    s["forms"] = s["forms"] or ("netlify" if cfg.get("mode") == "site" else "none")
    return s


def manifest_path(root, gid):
    return os.path.join(root, ".studio", "galleries", gid + ".json")


def all_galleries(root):
    folder = os.path.join(root, ".studio", "galleries")
    out = []
    if os.path.isdir(folder):
        for fn in sorted(os.listdir(folder)):
            if fn.endswith(".json"):
                g = read_json(os.path.join(folder, fn))
                if g and g.get("id"):
                    out.append(g)
    return out


def find_gallery(root, who):
    gs = all_galleries(root)
    if not gs:
        fail("there are no galleries in this folder yet.")
    exact = [g for g in gs if g["id"] == who]
    if exact:
        return exact[0]
    hits = [g for g in gs if who.lower() in g["id"].lower() or who.lower() in g.get("title", "").lower()]
    if len(hits) == 1:
        return hits[0]
    if not hits:
        fail("no gallery matches '%s'. Galleries here: %s" % (who, ", ".join(g["id"] for g in gs)))
    fail("'%s' matches more than one gallery: %s. Use the id." % (who, ", ".join(g["id"] for g in hits)))


def save_gallery(root, g):
    g["updated"] = time.strftime("%Y-%m-%d")
    write_json(manifest_path(root, g["id"]), g)


def gallery_dir(root, cfg, g):
    return os.path.join(publish_dir(root, cfg), "g", g["slug"])


def new_slug(gid):
    return gid[:40].strip("-") + "-" + "".join(secrets.choice(SLUG_ALPHABET) for _ in range(SLUG_LENGTH))


def orig_path(root, p):
    f = p["file"]
    return f if os.path.isabs(f) else os.path.join(root, f)


def store_path(root, path):
    path = os.path.abspath(path)
    return posix(os.path.relpath(path, root)) if inside(path, root) else path


# ---------------------------------------------------------------- search engine rules

def without_rule(text):
    lines = text.split("\n")
    out, skipping, found, last = [], False, False, False
    for i, line in enumerate(lines):
        if line.strip() == RULE_START:
            skipping = found = True
            if out and out[-1] == "":
                out.pop()
            continue
        if skipping:
            if line.strip() == RULE_END:
                skipping = False
                last = not any(x.strip() for x in lines[i + 1:])
            continue
        out.append(line)
    if skipping:
        return text, False                       # no end marker: someone edited it, leave it alone
    cleaned = "\n".join(out)
    if found and last:
        cleaned = cleaned.rstrip("\n") + "\n"
    return cleaned, found


def add_rule(root, cfg):
    """Tell search engines to leave /g/ alone, once. robots.txt is left as it is on purpose: blocking the folder
    there would stop a search engine from ever reading the do-not-list tag, and naming a gallery there would reveal it."""
    pub = publish_dir(root, cfg)
    path = os.path.join(pub, "_headers")
    if os.path.isfile(path):
        text = read_text(path)
        if RULE_START in text:
            return None
        if re.search(r"(?m)^/g(/\*?)?\s*$", text):
            return "_headers already has its own rule for /g, so it was left as it is."
        cfg["headers_before"] = hashlib.sha256(text.encode("utf-8")).hexdigest()
        write_text(path, (text.rstrip("\n") + "\n\n" if text.strip() else "") + "\n".join(HEADER_RULE) + "\n")
        cfg["headers_tail"] = text[len(text.rstrip("\n")):]
        return "Added a rule to _headers: search engines are told not to list anything under /g/, and browsers not to pass the address on."
    if cfg.get("mode") == "standalone":
        write_text(path, "/*\n  X-Content-Type-Options: nosniff\n\n" + "\n".join(HEADER_RULE) + "\n")
        cfg["headers_made"] = True
        return "Wrote a _headers file (used by hosts that read one): search engines are told not to list the galleries."
    return "There is no _headers file in this site, so each gallery relies on its own do-not-list tag."


def remove_rule(root, cfg):
    pub = publish_dir(root, cfg)
    path = os.path.join(pub, "_headers")
    if not os.path.isfile(path):
        return None
    if cfg.pop("headers_made", False):
        return None                               # the standalone folder keeps its own file
    cleaned, found = without_rule(read_text(path))
    if not found:
        return None
    tail, before = cfg.pop("headers_tail", None), cfg.pop("headers_before", "")
    if tail is not None and hashlib.sha256((cleaned.rstrip("\n") + tail).encode("utf-8")).hexdigest() == before:
        cleaned = cleaned.rstrip("\n") + tail      # nothing else changed since: put it back exactly as it was
    write_text(path, cleaned)
    same = hashlib.sha256(cleaned.encode("utf-8")).hexdigest() == before
    return "Took the /g/ rule back out of _headers%s." % (" (the file is exactly as it was)" if same else "")


def leaks(root, cfg):
    """Places a private address must never appear: the sitemap, robots.txt, and links from the site's own pages."""
    pub, found = publish_dir(root, cfg), []
    slugs = [g["slug"] for g in all_galleries(root)]
    for name in ("sitemap.xml", "robots.txt"):
        path = os.path.join(pub, name)
        try:
            text = read_text(path) if os.path.isfile(path) else ""
        except (OSError, UnicodeDecodeError):
            text = ""
        if re.search(r"/g/[a-z0-9]", text) or any(x in text for x in slugs):
            found.append("%s mentions a gallery address. Take that line out: it tells search engines and strangers where the gallery is." % name)
    if cfg.get("mode") == "site" and slugs:
        for fn in sorted(os.listdir(pub)):
            if fn.lower().endswith((".html", ".htm")):
                try:
                    text = read_text(os.path.join(pub, fn))
                except (OSError, UnicodeDecodeError):
                    continue
                if any(x in text for x in slugs):
                    found.append("%s links to a private gallery. Take the link out unless they mean the gallery to be public." % fn)
    return found


def keep_out_of_saves(root, cfg):
    """A Studio Website folder saves undo points of the site. Galleries are rebuilt from the originals, so keep them out."""
    path = os.path.join(root, ".gitignore")
    if cfg.get("mode") != "site" or cfg.get("publish") != "site" or not os.path.isfile(path):
        return None
    text = read_text(path)
    if any(line.strip() in (IGNORE_LINE, "/" + IGNORE_LINE, IGNORE_LINE.rstrip("/")) for line in text.split("\n")):
        return None
    write_text(path, text + ("" if text.endswith("\n") or not text else "\n") + IGNORE_LINE + "\n")
    cfg["ignore_added"] = "after-newline" if text.endswith("\n") or not text else "after-text"
    return "Galleries are left out of the site's saved undo points (they are rebuilt from your originals, and they are large)."


# ---------------------------------------------------------------- the page

GALLERY_CSS = r"""/* Client gallery. Inside a studio site it takes its fonts and colors from css/brand.css; alone, the plain values below. */
:root {
  --g-paper: var(--color-paper, #FFFFFF);
  --g-alt: var(--color-paper-alt, #F4F3F0);
  --g-ink: var(--color-ink, #1F1F1F);
  --g-soft: var(--color-ink-soft, #424242);
  --g-faint: var(--color-ink-faint, #666666);
  --g-line: var(--color-line, #D9D7D2);
  --g-accent: var(--color-accent, #1F1F1F);
  --g-display: var(--font-display, Georgia, 'Times New Roman', serif);
  --g-body: var(--font-body, -apple-system, 'Segoe UI', 'Helvetica Neue', Arial, sans-serif);
  --g-label: var(--font-label, -apple-system, 'Segoe UI', 'Helvetica Neue', Arial, sans-serif);
  --g-radius: var(--radius, 0px);
}
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body { margin: 0; background: var(--g-paper); color: var(--g-ink); font-family: var(--g-body); font-size: 16px; line-height: 1.55; }
img { display: block; max-width: 100%; height: auto; }
a { color: inherit; }
button, input, textarea { font: inherit; color: inherit; }
:focus-visible { outline: 2px solid var(--g-ink); outline-offset: 3px; }
.skip { position: absolute; left: -9999px; top: 0; background: var(--g-paper); padding: 10px 14px; z-index: 5; }
.skip:focus { left: 12px; top: 12px; }
html:not(.js) .needs-js { display: none !important; }
.page { max-width: 1480px; margin: 0 auto; padding: 0 clamp(16px, 3.5vw, 48px); }
.label, .top, .frame-n, .bar button, .button, .vbtn, .facts, .count, .hint, .expires, .part-title span { font-family: var(--g-label); letter-spacing: 0.12em; text-transform: uppercase; font-size: 11px; }

.top { display: flex; justify-content: space-between; gap: 16px; padding: 22px 0; border-bottom: 1px solid var(--g-line); color: var(--g-soft); }
.top p { margin: 0; }
.top a { text-decoration: none; }
.top a:hover { text-decoration: underline; text-underline-offset: 3px; }

.intro { display: grid; grid-template-columns: minmax(0, 5fr) minmax(0, 7fr); gap: clamp(24px, 5vw, 72px); align-items: end; padding: clamp(28px, 6vw, 72px) 0 clamp(28px, 5vw, 56px); }
.intro h1 { margin: 0 0 18px; font-family: var(--g-display); font-weight: var(--display-weight, 400); text-transform: var(--display-case, none); font-size: clamp(34px, 5vw, 64px); line-height: 1.06; overflow-wrap: anywhere; }
.intro p { margin: 0 0 8px; }
.facts, .count, .expires { color: var(--g-soft); }
.facts span + span::before { content: "\00B7"; margin: 0 0.7em; }
.note { margin: 22px 0 0 !important; max-width: 46ch; font-size: 17px; color: var(--g-soft); }
.actions { margin: 26px 0 0 !important; display: flex; flex-wrap: wrap; align-items: center; gap: 12px 16px; }
.hint { color: var(--g-faint); letter-spacing: 0.08em; }
.expires { margin-top: 18px !important; }
.cover { margin: 0; justify-self: end; }
.cover img { max-height: 72vh; width: auto; }
.button { display: inline-block; padding: 14px 20px; border: 1px solid var(--g-accent); background: var(--g-accent); color: var(--g-paper); border-radius: var(--g-radius); text-decoration: none; cursor: pointer; }
.button:hover { opacity: 0.86; }
.button[disabled] { opacity: 0.4; cursor: default; }

.bar { position: sticky; top: 0; z-index: 2; display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px 16px; padding: 10px 0; background: var(--g-paper); border-top: 1px solid var(--g-line); border-bottom: 1px solid var(--g-line); }
.bar-views { display: flex; gap: 4px; }
.bar-views button { padding: 11px 14px; background: none; border: 1px solid transparent; border-radius: var(--g-radius); cursor: pointer; color: var(--g-soft); }
.bar-views button[aria-pressed="true"] { border-color: var(--g-ink); color: var(--g-ink); }
.bar .button { padding: 11px 16px; }
.plain-note { margin: 0; padding: 14px 0; border-top: 1px solid var(--g-line); border-bottom: 1px solid var(--g-line); color: var(--g-soft); font-size: 14px; }
.none { display: none; padding: 48px 0; color: var(--g-soft); max-width: 46ch; }
.only-favs .none.show { display: block; }

.part-title { display: flex; align-items: baseline; gap: 14px; margin: clamp(28px, 4vw, 48px) 0 0; padding-bottom: 10px; border-bottom: 1px solid var(--g-line); font-family: var(--g-display); font-weight: var(--display-weight, 400); font-size: clamp(20px, 2.4vw, 28px); }
.part-title span { color: var(--g-faint); }
.sheet { list-style: none; margin: 0; padding: clamp(16px, 2.4vw, 28px) 0 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 210px), 1fr)); gap: clamp(10px, 1.6vw, 22px) clamp(8px, 1.4vw, 18px); }
.frame-link { display: flex; align-items: center; justify-content: center; aspect-ratio: 1 / 1; padding: clamp(6px, 1vw, 12px); background: var(--g-alt); }
.frame-link img { width: auto; height: auto; max-width: 100%; max-height: 100%; }
.frame-foot { display: flex; justify-content: space-between; align-items: center; min-height: 44px; }
.frame-n { color: var(--g-faint); font-variant-numeric: tabular-nums; }
.fav { display: inline-flex; align-items: center; justify-content: center; width: 44px; height: 44px; margin-right: -12px; padding: 0; background: none; border: 0; border-radius: 50%; cursor: pointer; }
.fav-ring { width: 16px; height: 16px; border: 1.5px solid var(--g-ink); border-radius: 50%; }
.fav[aria-pressed="true"] .fav-ring { background: var(--g-ink); box-shadow: inset 0 0 0 3px var(--g-paper); }
.frame.is-fav .frame-n { color: var(--g-ink); }
.only-favs .frame:not(.is-fav), .only-favs .part.is-empty { display: none; }

.foot { margin-top: clamp(48px, 8vw, 96px); padding: 26px 0 48px; border-top: 1px solid var(--g-line); color: var(--g-soft); font-size: 14px; }
.foot p { margin: 0 0 6px; max-width: 62ch; }

dialog { border: 0; padding: 0; color: var(--g-ink); background: var(--g-paper); }
dialog::backdrop { background: rgba(0, 0, 0, 0.55); }
.viewer { width: 100vw; height: 100vh; height: 100dvh; max-width: none; max-height: none; margin: 0; }
.viewer[open] { display: grid; grid-template-rows: auto minmax(0, 1fr) auto; }
.viewer-top, .viewer-bar { display: flex; justify-content: space-between; align-items: center; gap: 8px; padding: 8px clamp(10px, 2vw, 24px); }
.viewer-bar { justify-content: center; flex-wrap: wrap; border-top: 1px solid var(--g-line); }
.viewer-count { margin: 0; color: var(--g-soft); font-family: var(--g-label); font-size: 11px; letter-spacing: 0.12em; text-transform: uppercase; font-variant-numeric: tabular-nums; }
.viewer-stage { display: flex; align-items: center; justify-content: center; min-height: 0; padding: 0 clamp(0px, 2vw, 24px); }
.viewer-stage img { max-width: 100%; max-height: 100%; width: auto; height: auto; object-fit: contain; }
.vbtn { display: inline-flex; align-items: center; gap: 8px; min-height: 44px; padding: 0 16px; background: none; border: 1px solid var(--g-line); border-radius: var(--g-radius); text-decoration: none; cursor: pointer; }
.vbtn:hover { border-color: var(--g-ink); }
.vbtn[aria-pressed="true"] { background: var(--g-ink); color: var(--g-paper); border-color: var(--g-ink); }
.vbtn .fav-ring { width: 12px; height: 12px; border-color: currentColor; }
.vbtn[aria-pressed="true"] .fav-ring { background: currentColor; box-shadow: none; }
.send { width: min(92vw, 520px); padding: clamp(20px, 4vw, 34px); }
.send h2 { margin: 0 0 10px; font-family: var(--g-display); font-weight: var(--display-weight, 400); font-size: 28px; line-height: 1.15; }
.send p { margin: 0 0 14px; color: var(--g-soft); }
.send label { display: block; margin: 0 0 14px; }
.send label span { display: block; margin-bottom: 6px; font-family: var(--g-label); font-size: 11px; letter-spacing: 0.12em; text-transform: uppercase; color: var(--g-soft); }
.send input[type="text"], .send textarea { width: 100%; padding: 12px; background: var(--g-paper); border: 1px solid var(--g-line); border-radius: var(--g-radius); }
.send-actions { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }
.send-actions .plain { min-height: 44px; padding: 0 14px; background: none; border: 1px solid var(--g-line); border-radius: var(--g-radius); cursor: pointer; text-decoration: none; display: inline-flex; align-items: center; font-family: var(--g-label); font-size: 11px; letter-spacing: 0.12em; text-transform: uppercase; }
.send-actions .plain:hover { border-color: var(--g-ink); }
#send-status { min-height: 1.5em; margin: 14px 0 0; color: var(--g-ink); }
#send-text { width: 100%; margin-top: 12px; padding: 12px; background: var(--g-paper); border: 1px solid var(--g-line); border-radius: var(--g-radius); }
.hp { position: absolute; left: -9999px; }

@media (max-width: 760px) {
  .intro { grid-template-columns: 1fr; align-items: start; }
  .cover { justify-self: start; }
  .cover img { max-height: 60vh; }
  .sheet { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .bar { gap: 6px; }
  .bar button { letter-spacing: 0.06em; }
  .bar-views button { padding: 11px 8px; }
  .bar .button { padding: 11px 10px; }
  .viewer-top, .viewer-bar { padding: 8px; }
  .viewer-bar { flex-wrap: nowrap; gap: 6px; }
  .vbtn { flex: 1 1 auto; justify-content: center; padding: 0 8px; letter-spacing: 0.06em; }
  .viewer-top .vbtn { flex: 0 0 auto; padding: 0 14px; }
}
@media (prefers-reduced-motion: no-preference) { html { scroll-behavior: smooth; } }
@media print { .bar, .fav, dialog { display: none !important; } }
"""

GALLERY_JS = r"""/* Client gallery: favorites kept in this browser, a viewer, and a way to send the list. No requests leave this page
   except the one that sends the list, and only when the visitor presses Send. */
(function () {
  "use strict";
  var page = document.querySelector("[data-gallery]");
  if (!page) return;
  document.documentElement.classList.add("js");
  var id = page.getAttribute("data-gallery");
  var title = page.getAttribute("data-title") || "";
  var KEY = "studio-gallery:" + id + ":favorites";
  var frames = Array.prototype.slice.call(document.querySelectorAll(".frame"));
  var byN = {};
  frames.forEach(function (li) { byN[li.getAttribute("data-n")] = li; });
  var favs = {};
  var $ = function (x) { return document.getElementById(x); };

  function numbers() {
    return Object.keys(favs).map(Number).sort(function (a, b) { return a - b; });
  }
  function ranges(nums) {
    var out = [], i = 0;
    while (i < nums.length) {
      var j = i;
      while (j + 1 < nums.length && nums[j + 1] === nums[j] + 1) j++;
      out.push(j > i + 1 ? nums[i] + "-" + nums[j] : (j === i ? "" + nums[i] : nums[i] + ", " + nums[j]));
      i = j + 1;
    }
    return out.join(", ");
  }
  function remember() {
    try { localStorage.setItem(KEY, JSON.stringify(numbers())); } catch (e) { /* private window: kept until the page closes */ }
  }
  function paint() {
    var nums = numbers();
    frames.forEach(function (li) {
      var on = !!favs[li.getAttribute("data-n")];
      li.classList.toggle("is-fav", on);
      var b = li.querySelector(".fav");
      if (b) {
        b.setAttribute("aria-pressed", on ? "true" : "false");
        b.setAttribute("aria-label", (on ? "Remove photo " : "Add photo ") + li.getAttribute("data-n") + (on ? " from favorites" : " to favorites"));
      }
    });
    Array.prototype.forEach.call(document.querySelectorAll(".part"), function (part) {
      part.classList.toggle("is-empty", !part.querySelector(".frame.is-fav"));
    });
    if ($("fav-count")) $("fav-count").textContent = nums.length;
    if ($("open-send")) $("open-send").disabled = nums.length === 0;
    var none = document.querySelector(".none");
    if (none) none.classList.toggle("show", nums.length === 0);
  }
  function toggle(n) {
    if (favs[n]) delete favs[n]; else favs[n] = true;
    remember();
    paint();
  }
  try {
    (JSON.parse(localStorage.getItem(KEY) || "[]") || []).forEach(function (n) { if (byN[n]) favs[n] = true; });
  } catch (e) { favs = {}; }

  frames.forEach(function (li) {
    var b = li.querySelector(".fav");
    if (b) b.addEventListener("click", function () { toggle(li.getAttribute("data-n")); });
  });

  /* ---- all photos, or favorites only ---- */
  function view(onlyFavs) {
    page.classList.toggle("only-favs", onlyFavs);
    if ($("show-all")) $("show-all").setAttribute("aria-pressed", onlyFavs ? "false" : "true");
    if ($("show-favs")) $("show-favs").setAttribute("aria-pressed", onlyFavs ? "true" : "false");
  }
  if ($("show-all")) $("show-all").addEventListener("click", function () { view(false); });
  if ($("show-favs")) $("show-favs").addEventListener("click", function () { view(true); });

  /* ---- the viewer ---- */
  var viewer = $("viewer"), at = -1, shown = [], opener = null;
  function visible() {
    return frames.filter(function (li) { return li.offsetParent !== null; });
  }
  function show(i) {
    if (!shown.length) return;
    at = (i + shown.length) % shown.length;
    var li = shown[at], a = li.querySelector(".frame-link"), n = li.getAttribute("data-n");
    var img = $("viewer-img");
    img.removeAttribute("src");
    img.width = +a.getAttribute("data-w");
    img.height = +a.getAttribute("data-h");
    img.alt = "Photo " + n;
    img.src = a.getAttribute("href");
    $("viewer-count").textContent = "No. " + n + "  ·  " + (at + 1) + " of " + shown.length;
    $("viewer-save").setAttribute("href", a.getAttribute("href"));
    $("viewer-save").setAttribute("download", id + "-" + ("000" + n).slice(-4) + ".jpg");
    $("viewer-fav").setAttribute("aria-pressed", favs[n] ? "true" : "false");
    var next = shown[(at + 1) % shown.length];
    if (next && shown.length > 1) { var pre = new Image(); pre.src = next.querySelector(".frame-link").getAttribute("href"); }
  }
  function close() {
    if (viewer.open) viewer.close();
  }
  if (viewer && typeof viewer.showModal === "function") {
    frames.forEach(function (li) {
      var a = li.querySelector(".frame-link");
      a.addEventListener("click", function (ev) {
        if (ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey) return;
        ev.preventDefault();
        shown = visible();
        opener = a;
        viewer.showModal();
        show(shown.indexOf(li));
        $("viewer-next").focus();
      });
    });
    $("viewer-prev").addEventListener("click", function () { show(at - 1); });
    $("viewer-next").addEventListener("click", function () { show(at + 1); });
    $("viewer-close").addEventListener("click", close);
    $("viewer-fav").addEventListener("click", function () {
      var n = shown[at].getAttribute("data-n");
      toggle(n);
      $("viewer-fav").setAttribute("aria-pressed", favs[n] ? "true" : "false");
    });
    viewer.addEventListener("keydown", function (ev) {
      if (ev.key === "ArrowLeft") { ev.preventDefault(); show(at - 1); }
      else if (ev.key === "ArrowRight") { ev.preventDefault(); show(at + 1); }
      else if (ev.key === "f" || ev.key === "F") { ev.preventDefault(); $("viewer-fav").click(); }
    });
    viewer.addEventListener("close", function () {
      $("viewer-img").removeAttribute("src");
      if (opener) opener.focus();
    });
    var x0 = null;
    viewer.addEventListener("touchstart", function (ev) { x0 = ev.touches.length === 1 ? ev.touches[0].clientX : null; }, { passive: true });
    viewer.addEventListener("touchend", function (ev) {
      if (x0 === null) return;
      var dx = ev.changedTouches[0].clientX - x0;
      x0 = null;
      if (Math.abs(dx) > 60) show(at + (dx < 0 ? 1 : -1));
    }, { passive: true });
  }

  /* ---- sending the list ---- */
  var send = $("send"), form = $("send-form");
  function listText() {
    var nums = numbers(), lines = ["Favorites from " + title, "Photos: " + ranges(nums), "(" + nums.length + (nums.length === 1 ? " photograph)" : " photographs)")];
    var name = form && form.elements["name"] ? form.elements["name"].value.trim() : "";
    var note = form && form.elements["note"] ? form.elements["note"].value.trim() : "";
    if (name) lines.push("From: " + name);
    if (note) lines.push("Note: " + note);
    return lines.join("\n");
  }
  function status(text) { $("send-status").textContent = text; }
  function fill() {
    var nums = numbers();
    $("send-photos").value = ranges(nums);
    $("send-count").value = nums.length;
    $("send-summary").textContent = nums.length + (nums.length === 1 ? " photograph: " : " photographs: ") + ranges(nums);
    var mail = $("send-mail");
    if (mail) mail.setAttribute("href", "mailto:" + mail.getAttribute("data-to") + "?subject=" + encodeURIComponent("Favorites from " + title) + "&body=" + encodeURIComponent(listText()));
  }
  if (send && form && typeof send.showModal === "function") {
    $("open-send").addEventListener("click", function () { status(""); $("send-text").hidden = true; fill(); send.showModal(); });
    $("send-cancel").addEventListener("click", function () { send.close(); });
    form.addEventListener("input", fill);
    $("send-copy").addEventListener("click", function () {
      var text = listText(), box = $("send-text");
      function fallback() { box.hidden = false; box.value = text; box.focus(); box.select(); status("Select the text above and copy it."); }
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(function () { status("Copied. Paste it into a message or an email to your photographer."); }, fallback);
      } else { fallback(); }
    });
    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      if (page.getAttribute("data-forms") !== "netlify") { $("send-copy").click(); return; }
      fill();
      var go = $("send-go");
      go.disabled = true;
      status("Sending...");
      fetch(location.pathname, { method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" }, body: new URLSearchParams(new FormData(form)).toString() })
        .then(function (r) { if (!r.ok) throw new Error("not sent"); status("Sent. Your photographer has your list. You can close this."); })
        .catch(function () { status("That did not go through. Use Copy my list and send it in a message or an email instead."); })
        .then(function () { go.disabled = false; });
    });
  }

  paint();
  var m = /^#p(\d+)$/.exec(location.hash);
  if (m && byN[m[1]]) byN[m[1]].scrollIntoView();
})();
"""


def stop_keeping_out(root, cfg):
    """Put .gitignore back as it was, if nothing else in it changed since."""
    how = cfg.pop("ignore_added", None)
    path = os.path.join(root, ".gitignore")
    if how is None or not os.path.isfile(path):
        return
    now = read_text(path)
    if now.endswith("\n" + IGNORE_LINE + "\n") or now == IGNORE_LINE + "\n":
        write_text(path, now[:len(now) - len(IGNORE_LINE) - (2 if how == "after-text" else 1)])
    else:                                          # they have edited the file since: take out just our line
        write_text(path, "\n".join(x for x in now.split("\n") if x.strip() != IGNORE_LINE))


BLANK_PAGE = ('<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="UTF-8" />\n'
              '<meta name="viewport" content="width=device-width, initial-scale=1.0" />\n<title>Private galleries</title>\n'
              '<meta name="description" content="Private galleries." />\n'
              '<meta name="robots" content="noindex, nofollow" />\n' + PAGE_MARK + '\n<link rel="icon" href="data:," />\n</head>\n'
              '<body style="font-family: Georgia, serif; margin: 12vh 8vw; color: #1f1f1f; background: #fff;">\n'
              '<h1 style="font-weight: normal; font-size: 28px;">Private galleries</h1>\n'
              '<p>Please use the link your photographer sent you.</p>\n</body>\n</html>\n')


def photo_word(n):
    return "%d photograph%s" % (n, "" if n == 1 else "s")


def cover_of(g):
    ph = g.get("photos") or []
    if not ph:
        return None
    for p in ph:
        if p["n"] == g.get("cover"):
            return p
    for p in ph:
        if p["w"] > p["h"]:
            return p
    return ph[0]


def site_icon(pub):
    """The site's own small icon, pointed at from two folders down."""
    try:
        m = re.search(r'<link\s[^>]*rel="(?:shortcut )?icon"[^>]*>', read_text(os.path.join(pub, "index.html")))
    except (OSError, UnicodeDecodeError):
        return ""
    if not m:
        return ""
    href = re.search(r'href="([^"]+)"', m.group(0))
    if not href or re.match(r"^(https?:)?//|^data:", href.group(1)):
        return ""
    path = href.group(1)
    fixed = path if path.startswith("/") else "../../" + path
    return m.group(0).replace('href="%s"' % path, 'href="%s"' % fixed)


def write_page(root, cfg, g):
    pub, gdir = publish_dir(root, cfg), gallery_dir(root, cfg, g)
    st = studio_of(root, cfg)
    ph = g.get("photos") or []
    title = g.get("title", "")
    in_site = os.path.isfile(os.path.join(pub, "css", "brand.css"))
    home = "../../index.html" if cfg.get("mode") == "site" and os.path.isfile(os.path.join(pub, "index.html")) else (st["url"] or "")
    studio = esc(st["name"]) if st["name"] else ""
    studio_html = ('<a href="%s">%s</a>' % (esc(home), studio) if home else studio) if studio else ""
    forms = st["forms"] if st["forms"] in ("netlify", "none") else "none"
    h = ['<!DOCTYPE html>', '<html lang="en">', '<head>', '<meta charset="UTF-8" />',
         '<meta name="viewport" content="width=device-width, initial-scale=1.0" />',
         '<title>%s</title>' % esc(title + (" | " + st["name"] if st["name"] else "")),
         '<meta name="description" content="A private gallery of photographs." />',
         '<meta name="robots" content="noindex, nofollow, noimageindex" />',
         '<meta name="referrer" content="no-referrer" />', PAGE_MARK]
    if in_site:
        h.append('<link rel="stylesheet" href="../../css/brand.css" />')
    icon = site_icon(pub) if cfg.get("mode") == "site" else ""
    h.append(icon or '<link rel="icon" href="data:," />')       # no icon of its own: ask the browser not to look for one
    h += ['<link rel="stylesheet" href="gallery.css" />', '<script defer src="gallery.js"></script>', '</head>', '<body>',
          '<a class="skip" href="#photos">Skip to the photographs</a>',
          '<div class="page" data-gallery="%s" data-title="%s" data-forms="%s">' % (esc(g["id"]), esc(title), forms),
          '<header class="top">', '  <p class="studio">%s</p>' % studio_html, '  <p>Private gallery</p>', '</header>',
          '<section class="intro">', '  <div class="intro-text">', '    <h1>%s</h1>' % esc(title)]
    facts = [x for x in (nice_date(g.get("date", "")), g.get("place", "")) if x]
    if facts:
        h.append('    <p class="facts">%s</p>' % "".join("<span>%s</span>" % esc(x) for x in facts))
    h.append('    <p class="count">%s</p>' % photo_word(len(ph)))
    if g.get("note"):
        h.append('    <p class="note">%s</p>' % esc(g["note"]))
    if g.get("download"):
        host = re.sub(r"^https://([^/]+).*$", r"\1", g["download"])
        h.append('    <p class="actions"><a class="button" href="%s" target="_blank" rel="noopener noreferrer">Download all, full size</a> <span class="hint">Opens %s</span></p>' % (esc(g["download"]), esc(host)))
    if g.get("expires"):
        h.append('    <p class="expires">Available until %s</p>' % esc(nice_date(g["expires"])))
    h.append('  </div>')
    cv = cover_of(g)
    if cv:
        h.append('  <figure class="cover"><img src="p/%04d.jpg%s" width="%d" height="%d" alt="Cover photograph" fetchpriority="high" /></figure>'
                 % (cv["n"], "?v=%d" % cv["v"] if cv.get("v", 1) > 1 else "", cv["w"], cv["h"]))
    h += ['</section>',
          '<div class="bar needs-js" role="group" aria-label="Favorites">',
          '  <div class="bar-views"><button type="button" id="show-all" aria-pressed="true">All %d</button><button type="button" id="show-favs" aria-pressed="false">Favorites <span id="fav-count">0</span></button></div>' % len(ph),
          '  <button type="button" class="button" id="open-send" disabled>Send my favorites</button>', '</div>',
          '<noscript><p class="plain-note">Each photograph opens on its own without JavaScript. Choosing favorites needs JavaScript.</p></noscript>',
          '<main id="photos">',
          '<p class="none">No favorites yet. Go back to all the photographs and press the circle under any photo you love.</p>']
    starts = dict((s["n"], s["title"]) for s in g.get("sections") or [])
    open_part = False
    for i, p in enumerate(ph):
        if i == 0 or p["n"] in starts:
            if open_part:
                h += ['  </ol>', '</section>']
            h.append('<section class="part">')
            if p["n"] in starts:
                h.append('  <h2 class="part-title">%s <span>from No. %03d</span></h2>' % (esc(starts[p["n"]]), p["n"]))
            h.append('  <ol class="sheet">')
            open_part = True
        v = "?v=%d" % p["v"] if p.get("v", 1) > 1 else ""
        h.append('    <li class="frame" data-n="%d" id="p%d"><a class="frame-link" href="p/%04d.jpg%s" data-w="%d" data-h="%d">'
                 '<img src="t/%04d.jpg%s" width="%d" height="%d" alt="Photo %d"%s decoding="async" /></a>'
                 '<div class="frame-foot"><span class="frame-n">%03d</span>'
                 '<button type="button" class="fav needs-js" aria-pressed="false" aria-label="Add photo %d to favorites"><span class="fav-ring" aria-hidden="true"></span></button></div></li>'
                 % (p["n"], p["n"], p["n"], v, p["w"], p["h"], p["n"], v, p["tw"], p["th"], p["n"],
                    "" if i < 8 else ' loading="lazy"', p["n"], p["n"]))
    if open_part:
        h += ['  </ol>', '</section>']
    h.append('</main>')
    h.append('<div class="foot" role="contentinfo">')      # not a footer element: site-wide footer tools must leave this page alone
    if st["name"]:
        h.append('  <p>%s%s</p>' % (studio, ' &middot; <a href="mailto:%s">%s</a>' % (esc(st["email"]), esc(st["email"])) if st["email"] else ""))
    h += ['  <p>This page is private. Anyone who has the link can see these photographs, so please share it only with people you want to have it.</p>',
          '  <p class="needs-js">Your favorites are remembered on this phone or computer until you send them.</p>', '</div>',
          '<dialog class="viewer" id="viewer" aria-label="Photograph">',
          '  <div class="viewer-top"><p class="viewer-count" id="viewer-count" aria-live="polite"></p><button type="button" class="vbtn" id="viewer-close">Close</button></div>',
          '  <div class="viewer-stage"><img id="viewer-img" alt="" /></div>',
          '  <div class="viewer-bar"><button type="button" class="vbtn" id="viewer-prev">Previous</button>'
          '<button type="button" class="vbtn" id="viewer-fav" aria-pressed="false"><span class="fav-ring" aria-hidden="true"></span>Favorite</button>'
          '<a class="vbtn" id="viewer-save" download>Save</a>'
          '<button type="button" class="vbtn" id="viewer-next">Next</button></div>', '</dialog>',
          '<dialog class="send" id="send" aria-labelledby="send-title">']
    if forms == "netlify":
        h.append('  <form id="send-form" name="gallery-favorites" method="POST" data-netlify="true" netlify-honeypot="bot-field">')
        h.append('    <input type="hidden" name="form-name" value="gallery-favorites" />')
        h.append('    <p class="hp" aria-hidden="true"><label>Leave this empty: <input name="bot-field" tabindex="-1" autocomplete="off" /></label></p>')
    else:
        h.append('  <form id="send-form" method="POST">')
    h += ['    <input type="hidden" name="gallery" value="%s" />' % esc("%s (%s)" % (title, g["id"])),
          '    <input type="hidden" name="photos" id="send-photos" value="" />',
          '    <input type="hidden" name="count" id="send-count" value="" />',
          '    <h2 id="send-title">Send my favorites</h2>', '    <p id="send-summary"></p>',
          '    <label><span>Your name</span><input type="text" name="name" autocomplete="name" /></label>',
          '    <label><span>A note, if you like</span><textarea name="note" rows="3"></textarea></label>',
          '    <p class="send-actions">']
    if forms == "netlify":
        h.append('      <button type="submit" class="button" id="send-go">Send%s</button>' % (" to " + studio if studio else ""))
    h.append('      <button type="button" class="%s" id="send-copy">Copy my list</button>' % ("plain" if forms == "netlify" else "button"))
    if st["email"]:
        h.append('      <a class="plain" id="send-mail" data-to="%s" href="mailto:%s">Email my list</a>' % (esc(st["email"]), esc(st["email"])))
    h += ['      <button type="button" class="plain" id="send-cancel">Close</button>', '    </p>',
          '    <p id="send-status" role="status"></p>', '  </form>',
          '  <textarea id="send-text" rows="5" readonly hidden aria-label="Your list"></textarea>', '</dialog>', '</div>', '</body>', '</html>', '']
    os.makedirs(gdir, exist_ok=True)
    write_text(os.path.join(gdir, "index.html"), "\n".join(h))
    write_text(os.path.join(gdir, "gallery.css"), GALLERY_CSS)
    write_text(os.path.join(gdir, "gallery.js"), GALLERY_JS)
    # A page that lists nothing, so a host that shows folder contents cannot show the gallery addresses.
    blanks = [os.path.join(pub, "g", "index.html")] + ([os.path.join(pub, "index.html")] if cfg.get("mode") == "standalone" else [])
    for idx in blanks:
        if not os.path.exists(idx) or PAGE_MARK in read_text(idx):
            write_text(idx, BLANK_PAGE)


# ---------------------------------------------------------------- photos in, photos out

def scan_folder(folder):
    files, raw = [], 0
    for d, dirs, fns in os.walk(folder):
        dirs[:] = sorted(x for x in dirs if not x.startswith("."))
        for fn in sorted(fns):
            if fn.startswith("."):
                continue
            low = fn.lower()
            if low.endswith(IMAGE_EXT):
                files.append(os.path.join(d, fn))
            elif low.endswith(RAW_EXT):
                raw += 1
    return files, raw


def check_source(root, cfg, folder):
    """Originals are only ever read, and never sit where they could be published."""
    folder = os.path.abspath(os.path.expanduser(folder))
    if not os.path.isdir(folder):
        fail("there is no folder at '%s'." % folder)
    pub = publish_dir(root, cfg)
    if inside(folder, pub):
        fail("that photo folder is inside the folder that gets published. Originals must never go online. Move the "
             "full-size photos somewhere outside '%s' and give that folder." % pub)
    if inside(pub, folder):
        fail("the published folder sits inside that photo folder. Give the folder that holds only this shoot's finished photos.")
    if inside(folder, os.path.join(root, ".studio")):
        fail("that folder is part of the working files. Give the folder your finished photos were exported to.")
    return folder


def time_order(photos):
    """Order of the day. When most photos carry a capture time, sort by it; otherwise by file name."""
    timed = [p for p in photos if p.get("taken")]
    if photos and len(timed) >= 0.8 * len(photos):
        return (sorted(timed, key=lambda p: (p["taken"], natural(os.path.basename(p["file"])))) +
                sorted([p for p in photos if not p.get("taken")], key=lambda p: natural(os.path.basename(p["file"])))), "time"
    return sorted(photos, key=lambda p: natural(p["file"])), "name"


def render(root, gdir, p, be, edge):
    """Make the two web copies of one photo. Returns the facts to keep, or raises."""
    src = orig_path(root, p)
    facts = p.pop("_facts", None) or photo_facts(src, be)
    view = os.path.join(gdir, "p", "%04d.jpg" % p["n"])
    thumb = os.path.join(gdir, "t", "%04d.jpg" % p["n"])
    sw, sh = size_of(src, be)
    resize(src, view, min(edge, max(sw, sh)), VIEW_QUALITY, be, make_exif(artist=facts["artist"], copyright=facts["copyright"]), True)
    w, h = jpeg_pixels(view)
    # the Mac's tool has already converted to sRGB, so its small copies can drop the color profile; the others keep it
    resize(view, thumb, min(THUMB_EDGE, max(w, h)), THUMB_QUALITY, be, b"", be != "sips")
    tw, th = jpeg_pixels(thumb)
    if not (w and h and tw and th):
        raise RuntimeError("the web copy could not be read back")
    st = os.stat(src)
    p.update({"mtime": int(st.st_mtime), "bytes": st.st_size, "taken": facts["taken"], "w": w, "h": h, "tw": tw, "th": th,
              "kb": int(round(os.path.getsize(view) / 1024.0)), "tkb": int(round(os.path.getsize(thumb) / 1024.0)),
              "had_location": bool(facts["gps"])})
    return p


def render_all(root, gdir, todo, be, edge):
    done, failed = [], []
    if not todo:
        return done, failed
    if be == "sips":
        first = next((orig_path(root, p) for p in todo), None)
        if first:
            try:
                sips_turns(first)
            except Exception:
                pass
    os.makedirs(os.path.join(gdir, "p"), exist_ok=True)
    os.makedirs(os.path.join(gdir, "t"), exist_ok=True)
    workers = max(1, min(8, os.cpu_count() or 2))
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        jobs = dict((pool.submit(render, root, gdir, p, be, edge), p) for p in todo)
        for n, job in enumerate(concurrent.futures.as_completed(jobs), 1):
            p = jobs[job]
            try:
                done.append(job.result())
            except Exception as e:                      # one bad file must not stop the batch
                failed.append("%s (%s)" % (os.path.basename(p["file"]), str(e)[:120]))
            if n % 100 == 0:
                say("  %d of %d photos done" % (n, len(todo)))
    return done, failed


def take_in(root, cfg, g, folder, be, spread=None, replace=False, everything=False):
    """Read a folder of finished photos into a gallery: new ones added, changed ones made again, the rest left alone.
    A photo is known by where it sits inside its folder (its file name, for a flat folder)."""
    folder = check_source(root, cfg, folder)
    files, raw = scan_folder(folder)
    if not files:
        fail("there are no photos in '%s'%s. Export finished JPEGs from your editing program and point me at that folder."
             % (folder, " (only %d camera raw files, which cannot go online as they are)" % raw if raw else ""))
    gdir = gallery_dir(root, cfg, g)
    by_path = dict((os.path.realpath(orig_path(root, p)), p) for p in g["photos"])
    by_name = dict((p.get("rel", os.path.basename(p["file"])).lower(), p) for p in g["photos"])
    fresh, redo, same, clash = [], [], 0, []
    if everything:
        g["left_out"] = []
    left_out, still_out = set(g.get("left_out") or []), 0
    for f in files:
        rel = posix(os.path.relpath(f, folder))
        if rel in left_out:                        # an earlier spread left this one out on purpose
            still_out += 1
            continue
        p = by_path.get(os.path.realpath(f))
        st = os.stat(f)
        if p is None and rel.lower() in by_name:
            if not replace:                        # same name from another folder: a new version, or a different photo?
                clash.append(rel)
                continue
            p = by_name[rel.lower()]
            p["file"] = store_path(root, f)
        if p is None:
            fresh.append({"n": 0, "file": store_path(root, f), "rel": rel, "v": 1})
        elif (p.get("mtime") != int(st.st_mtime) or p.get("bytes") != st.st_size or
              not os.path.isfile(os.path.join(gdir, "p", "%04d.jpg" % p["n"])) or
              not os.path.isfile(os.path.join(gdir, "t", "%04d.jpg" % p["n"]))):
            if p.get("mtime") != int(st.st_mtime) or p.get("bytes") != st.st_size:
                p["v"] = p.get("v", 1) + 1
            redo.append(p)
        else:
            same += 1
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(8, os.cpu_count() or 2))) as pool:
        for p, facts in zip(fresh, pool.map(lambda q: photo_facts(orig_path(root, q), be), fresh)):
            p["_facts"], p["taken"] = facts, facts["taken"]
    fresh, how = time_order(fresh)
    skipped = 0
    if spread and len(fresh) > spread:
        step = len(fresh) / float(spread)
        keep = sorted(set(int(i * step) for i in range(spread)))
        skipped = len(fresh) - len(keep)
        g["left_out"] = sorted(left_out | set(p["rel"] for i, p in enumerate(fresh) if i not in set(keep)))
        fresh = [fresh[i] for i in keep]
    for p in fresh:
        g["next"] = g.get("next", 1)
        p["n"] = g["next"]
        g["next"] += 1
    done, failed = render_all(root, gdir, fresh + redo, be, g.get("size", VIEW_EDGE))
    ok_new = [p for p in fresh if p in done]
    g["photos"] += ok_new
    for p in g["photos"]:
        p.pop("_facts", None)
    if g.get("order", "time") != "manual":
        g["photos"], how = time_order(g["photos"])
        g["order"] = how
    gone = [p for p in g["photos"] if not os.path.isfile(orig_path(root, p))]
    if not clash:
        g["source"] = store_path(root, folder)
    return {"clash": clash, "still_out": still_out, "new": len(ok_new), "redone": len([p for p in redo if p in done]), "same": same, "failed": failed, "raw": raw,
            "skipped": skipped, "gone": len(gone), "how": g.get("order"), "located": len([p for p in done if p.get("had_location")]),
            "untimed": len([p for p in ok_new if not p.get("taken")])}


def weight(g):
    view = sum(p.get("kb", 0) for p in g["photos"]) * 1024
    thumb = sum(p.get("tkb", 0) for p in g["photos"]) * 1024
    return view, thumb


def folder_bytes(path):
    total = 0
    for d, _, fns in os.walk(path):
        for fn in fns:
            try:
                total += os.path.getsize(os.path.join(d, fn))
            except OSError:
                pass
    return total


def say_weight(root, cfg, g):
    view, thumb = weight(g)
    total = view + thumb
    say("Size online: %s for %s. Scrolling the whole page loads about %s; opening every photo large adds about %s."
        % (mbs(total), photo_word(len(g["photos"])), mbs(thumb), mbs(view)))
    whole = folder_bytes(publish_dir(root, cfg))
    say("The folder that gets published is now %s in all." % mbs(whole))
    if mb(whole) > EASY_UPLOAD_MB:
        say("That is more than drag-and-drop publishing handles comfortably (the host suggests under %d MB), and every "
            "complete viewing of this gallery uses about %.2f GB of the host's monthly allowance. Read references/hosting.md "
            "before this goes online." % (EASY_UPLOAD_MB, total / 1e9))


def address_of(root, cfg, g):
    base = studio_of(root, cfg)["address"].rstrip("/")
    return (base if base else "[your site address]") + "/g/" + g["slug"] + "/"


def finish(root, cfg, g, note=None, bring_back=False):
    """Write the page and the settings after any change. A gallery that was taken down stays down unless asked."""
    if g.get("state") == "down" and not bring_back:
        save_gallery(root, g)
        say("Saved. This gallery is taken down, so nothing was written to the published folder. Bring it back with:  build")
        return
    for line in (add_rule(root, cfg), keep_out_of_saves(root, cfg), note):
        if line:
            say(line)
    g["state"] = "ready"
    write_page(root, cfg, g)
    save_gallery(root, g)
    write_json(home_paths(root)[1], cfg)
    for line in leaks(root, cfg):
        say("PRIVACY: " + line)


def parse_numbers(text, g):
    """'12 15-18, 40' as a sorted list of photo numbers that exist in the gallery, plus the ones that do not."""
    have = set(p["n"] for p in g["photos"])
    want = []
    for a, b in re.findall(r"(\d+)(?:\s*(?:-|to|through)\s*(\d+))?", text):
        a, b = int(a), int(b) if b else int(a)
        if b < a or b - a > 5000:
            a, b = min(a, b), min(a, b)
        want += range(a, b + 1)
    want = sorted(set(want))
    return [n for n in want if n in have], [n for n in want if n not in have]


# ---------------------------------------------------------------- commands

def cmd_new(root, opt):
    name, src = opt.get("name"), opt.get("from")
    if not name or not src:
        fail('say whose gallery it is and where the photos are:  new <folder> --name "Maya and Jon" --from <photo folder>')
    be = need_backend()
    root, cfg = open_home(root, create=True, site=opt.get("site"))
    gid = base = slug(name)
    k = 1
    while os.path.exists(manifest_path(root, gid)):
        k += 1
        gid = "%s-%d" % (base, k)
    size = VIEW_EDGE
    if opt.get("size"):
        if not opt["size"].isdigit() or not MIN_EDGE <= int(opt["size"]) <= MAX_EDGE:
            fail("--size is the long edge of the large photos, from %d to %d. The usual is %d." % (MIN_EDGE, MAX_EDGE, VIEW_EDGE))
        size = int(opt["size"])
    spread = None
    if opt.get("spread"):
        if not opt["spread"].isdigit() or int(opt["spread"]) < 10:
            fail("--spread is how many photos to keep, spread evenly across the day (at least 10).")
        spread = int(opt["spread"])
    g = {"version": 1, "id": gid, "slug": new_slug(gid), "title": name.strip(), "date": opt.get("date", ""),
         "place": opt.get("place", ""), "note": "", "expires": "", "download": "", "size": size, "state": "ready",
         "created": time.strftime("%Y-%m-%d"), "order": "time", "next": 1, "cover": None, "sections": [], "photos": []}
    t0 = time.time()
    r = take_in(root, cfg, g, src, be, spread)
    if not g["photos"]:
        fail("none of the photos could be opened. First problem: %s" % (r["failed"][0] if r["failed"] else "unknown"))
    finish(root, cfg, g, bring_back=True)
    say("Made the gallery '%s' (id: %s) with %s. It took %d s." % (g["title"], gid, photo_word(len(g["photos"])), round(time.time() - t0)))
    report_intake(r)
    say_weight(root, cfg, g)
    say("Folder: %s" % posix(os.path.relpath(gallery_dir(root, cfg, g), root)))
    say("Private address once the site is published: %s" % address_of(root, cfg, g))
    say("Next: open the page in the preview, choose a cover (cover <folder> %s <number>), and add the full-size download link if they have one." % gid)


def report_intake(r):
    if r["clash"]:
        say("Left alone: %s in that folder with the same file name as a photo already in the gallery (%s%s). If they are "
            "new versions of the same photos, run this again with --replace and they keep their numbers. If they are "
            "different photos, rename the files first."
            % (photo_word(len(r["clash"])), ", ".join(r["clash"][:4]), ", ..." if len(r["clash"]) > 4 else ""))
    if r["redone"]:
        say("Made again because the original changed: %s. The numbers stay the same." % photo_word(r["redone"]))
    if r["how"] == "name":
        say("Most photos carry no capture time, so they are in file name order.")
    elif r["untimed"]:
        say("No capture time on %s, so placed at the end. Put them where they belong with:  move" % photo_word(r["untimed"]))
    if r["skipped"]:
        say("Kept an even spread across the day and left %s out of this gallery. This is a spread, not a pick of the best." % photo_word(r["skipped"]))
    if r["still_out"]:
        say("Still left out from the earlier spread: %s. Bring every one of them in with:  add ... --all" % photo_word(r["still_out"]))
    if r["located"]:
        say("Location data was removed from %s. Camera details are removed from all of them; creator and copyright lines are kept." % photo_word(r["located"]))
    if r["raw"]:
        say("%d camera raw file(s) in the folder were skipped. Only exported photos go in a gallery." % r["raw"])
    if r["gone"]:
        say("No longer in the photo folder, but still in the gallery: %s. If that is not meant, take them out with:  remove" % photo_word(r["gone"]))
    if r["failed"]:
        say("Could not open %d file(s): %s" % (len(r["failed"]), "; ".join(r["failed"][:5])))


def cmd_add(root, who, opt):
    be = need_backend()
    root, cfg = open_home(root)
    g = find_gallery(root, who)
    src = opt.get("from") or g.get("source")
    if not src:
        fail("say which folder to read:  add <folder> %s --from <photo folder>" % g["id"])
    src = src if os.path.isabs(src) else os.path.join(root, src)
    before = len(g["photos"])
    r = take_in(root, cfg, g, src, be, replace="replace" in opt, everything="all" in opt)
    finish(root, cfg, g, bring_back=True)
    say("'%s' now has %s (%d new, %d made again, %d unchanged)." % (g["title"], photo_word(len(g["photos"])), len(g["photos"]) - before, r["redone"], r["same"]))
    if g.get("order") == "manual" and r["new"]:
        say("You arranged this gallery by hand, so the new photos are at the end. Put everything back in time order with:  order <folder> %s time" % g["id"])
    report_intake(r)
    say_weight(root, cfg, g)
    say("The copy online changes the next time the site is published.")


def cmd_remove(root, who, text):
    root, cfg = open_home(root)
    g = find_gallery(root, who)
    nums, missing = parse_numbers(text, g)
    if not nums:
        fail("none of those numbers are in the gallery. Numbers are the ones shown under each photo.")
    gdir = gallery_dir(root, cfg, g)
    for n in nums:
        for sub in ("p", "t"):
            path = os.path.join(gdir, sub, "%04d.jpg" % n)
            if os.path.isfile(path):
                os.remove(path)
    g["photos"] = [p for p in g["photos"] if p["n"] not in nums]
    g["sections"] = [s for s in g.get("sections") or [] if s["n"] not in nums]
    if g.get("cover") in nums:
        g["cover"] = None
    finish(root, cfg, g)
    say("Took %s out of '%s'. %s left. The originals were not touched, and the other photos keep their numbers." % (photo_word(len(nums)), g["title"], photo_word(len(g["photos"])).capitalize()))
    if missing:
        say("Not in the gallery, so ignored: %s" % ", ".join(str(n) for n in missing[:20]))


def cmd_move(root, who, text, opt):
    root, cfg = open_home(root)
    g = find_gallery(root, who)
    nums, missing = parse_numbers(text, g)
    if not nums:
        fail("none of those numbers are in the gallery.")
    moving = [p for p in g["photos"] if p["n"] in nums]
    rest = [p for p in g["photos"] if p["n"] not in nums]
    if "first" in opt:
        at = 0
    elif "last" in opt:
        at = len(rest)
    elif opt.get("after") or opt.get("before"):
        ref = opt.get("after") or opt.get("before")
        idx = [i for i, p in enumerate(rest) if str(p["n"]) == ref.strip()]
        if not idx:
            fail("photo %s is not in the gallery (or is one of the photos being moved)." % ref)
        at = idx[0] + (1 if opt.get("after") else 0)
    else:
        fail("say where they go:  --after <number>, --before <number>, --first or --last")
    g["photos"] = rest[:at] + moving + rest[at:]
    g["order"] = "manual"
    finish(root, cfg, g)
    say("Moved %s. The numbers under the photos do not change, only where they sit." % photo_word(len(moving)))


def cmd_order(root, who, how):
    root, cfg = open_home(root)
    g = find_gallery(root, who)
    if how not in ("time", "name"):
        fail("order is  time  (when each photo was taken) or  name  (file name).")
    if how == "time":
        g["photos"], got = time_order(g["photos"])
    else:
        g["photos"], got = sorted(g["photos"], key=lambda p: natural(p["file"])), "name"
    g["order"] = got
    finish(root, cfg, g)
    say("'%s' is in %s order." % (g["title"], "capture time" if got == "time" else "file name"))
    if how == "time" and got == "name":
        say("Most photos carry no capture time, so file name order was used.")


def cmd_cover(root, who, what):
    root, cfg = open_home(root)
    g = find_gallery(root, who)
    hit = [p for p in g["photos"] if str(p["n"]) == what.lstrip("0") or os.path.basename(p["file"]).lower() == what.lower()
           or os.path.splitext(os.path.basename(p["file"]))[0].lower() == what.lower()]
    if len(hit) != 1:
        fail("give one photo, by its number in the gallery or its original file name.")
    g["cover"] = hit[0]["n"]
    finish(root, cfg, g)
    say("Cover set to photo %d (%s, %s)." % (hit[0]["n"], os.path.basename(hit[0]["file"]), "horizontal" if hit[0]["w"] > hit[0]["h"] else "vertical"))


def cmd_section(root, who, number, title):
    root, cfg = open_home(root)
    g = find_gallery(root, who)
    nums, _ = parse_numbers(number, g)
    if len(nums) != 1:
        fail("give the number of the photo the part starts at.")
    g["sections"] = [s for s in g.get("sections") or [] if s["n"] != nums[0]]
    if title.strip():
        g["sections"].append({"n": nums[0], "title": title.strip()})
    finish(root, cfg, g)
    say(("A part called '%s' now starts at photo %d." % (title.strip(), nums[0])) if title.strip() else "Removed the part title at photo %d." % nums[0])


def cmd_set(root, who, pairs):
    root, cfg = open_home(root)
    g = find_gallery(root, who)
    if not pairs or len(pairs) % 2:
        fail("give a key and a value. Keys: " + ", ".join(GALLERY_KEYS))
    for key, value in zip(pairs[0::2], pairs[1::2]):
        value = value.strip()
        if key not in GALLERY_KEYS:
            fail("'%s' is not something a gallery has. Keys: %s" % (key, ", ".join(GALLERY_KEYS)))
        if key == "title" and not value:
            fail("a gallery needs a title.")
        if key == "download" and value and not re.match(r"^https://[^\s/]+\.[^\s/]+(/\S*)?$", value):
            fail("the download link must be a full address starting with https://, copied from the photographer's own storage.")
        if key in ("date", "expires") and value and not re.match(r"^\d{4}-\d{2}-\d{2}$", value):
            say("Note: '%s' is not written as YYYY-MM-DD, so it is shown exactly as typed and cannot be checked against today." % value)
        g[key] = value
        say("%s: %s" % (key, value or "(cleared)"))
    finish(root, cfg, g)


def cmd_studio(root, pairs):
    root, cfg = open_home(root, create=False)
    if not pairs or len(pairs) % 2:
        fail("give a key and a value. Keys: " + ", ".join(STUDIO_KEYS))
    for key, value in zip(pairs[0::2], pairs[1::2]):
        value = value.strip()
        if key not in STUDIO_KEYS:
            fail("'%s' is not a studio setting. Keys: %s" % (key, ", ".join(STUDIO_KEYS)))
        if key == "forms" and value not in ("netlify", "none"):
            fail("forms is  netlify  (the Send button posts the list through the host's form service) or  none  (copy and email only).")
        if key in ("url", "address") and value and not re.match(r"^https?://", value):
            value = "https://" + value
        cfg["studio"][key] = value.rstrip("/") if key in ("url", "address") else value
        say("%s: %s" % (key, value or "(cleared)"))
    write_json(home_paths(root)[1], cfg)
    n = 0
    for g in all_galleries(root):
        if g.get("state") == "ready":
            write_page(root, cfg, g)
            n += 1
    if n:
        say("Wrote %d gallery page(s) again with the new details." % n)


def cmd_status(root):
    root, cfg_path, _ = home_paths(root)
    cfg = read_json(cfg_path)
    be = backend()
    tool = {"pillow": "Pillow", "sips": "the Mac's built-in tool", "magick": "ImageMagick", None: "NOTHING FOUND (see references/limits.md)"}[be]
    if cfg is None:
        if os.path.isfile(os.path.join(root, "site", "index.html")):
            say("No galleries here yet. This is a website project folder: galleries will be made inside site/g/ and go online with the site.")
        elif os.path.isfile(os.path.join(root, "index.html")):
            say("No galleries here yet. This folder is itself a published website folder. Use the folder above it as <folder> and add  --site <this folder>  to the first  new.")
        elif os.path.isdir(root) and [x for x in os.listdir(root) if not x.startswith(".")]:
            say("No galleries here yet, and this folder holds other things. Galleries would be made in a 'publish' folder here; a folder of their own is tidier.")
        else:
            say("No galleries here yet. With no website in this folder, galleries are made in a 'publish' folder that can be uploaded to any host.")
        say("Photos are resized with: %s." % tool)
        return
    st = studio_of(root, cfg)
    gs = all_galleries(root)
    say("Galleries live in: %s (%s)." % (cfg.get("publish"), "inside the website, online when the site is published" if cfg.get("mode") == "site" else "a folder of their own, online when it is uploaded to a host"))
    say("Studio name: %s. Email: %s. Site address: %s." % (st["name"] or "(not set)", st["email"] or "(not set)", st["address"] or "(not set: the link in a message cannot be written yet)"))
    say("Send my favorites: %s." % ("posts the list through the host's form service, with copy and email as the fallback" if st["forms"] == "netlify" else "copy and email only"))
    say("%d galler%s, %d of them in the published folder (%s in all)." % (len(gs), "y" if len(gs) == 1 else "ies", len([g for g in gs if g.get("state") == "ready"]), mbs(folder_bytes(publish_dir(root, cfg)))))
    late = [g["id"] for g in gs if expired(g) and g.get("state") == "ready"]
    if late:
        say("Past their date and still up: %s." % ", ".join(late))
    say("Photos are resized with: %s." % tool)
    for line in leaks(root, cfg):
        say("PRIVACY: " + line)


def cmd_candidates(root, who, opt):
    root, cfg = open_home(root)
    g = find_gallery(root, who)
    count = int(opt["count"]) if opt.get("count", "").isdigit() else 12
    count = max(3, min(count, 16))
    wide = [p for p in g["photos"] if p["w"] > p["h"]] or g["photos"]
    step = len(wide) / float(min(count, len(wide)))
    picks = [wide[int(i * step + step / 2)] for i in range(min(count, len(wide)))]
    gdir = gallery_dir(root, cfg, g)
    say("%d horizontal photos spread across '%s'. These are the small copies; look at these and nothing larger." % (len(picks), g["title"]))
    for p in picks:
        say("  %4d  %s" % (p["n"], posix(os.path.relpath(os.path.join(gdir, "t", "%04d.jpg" % p["n"]), root))))
    say("A spread across the day, not a ranking. Set the one they choose with:  cover <folder> %s <number>" % g["id"])


def expired(g):
    m = re.match(r"^\d{4}-\d{2}-\d{2}$", g.get("expires") or "")
    return bool(m) and g["expires"] < time.strftime("%Y-%m-%d")


def cmd_list(root):
    root, cfg = open_home(root)
    gs = all_galleries(root)
    if not gs:
        say("No galleries yet.")
        return
    say("%d galler%s. Published folder: %s (%s in all)." % (len(gs), "y" if len(gs) == 1 else "ies", cfg.get("publish"), mbs(folder_bytes(publish_dir(root, cfg)))))
    for g in gs:
        view, thumb = weight(g)
        state = "taken down" if g.get("state") == "down" else "ready"
        extra = []
        if g.get("expires"):
            extra.append(("PAST its date, %s: ask whether to take it down" if expired(g) and state == "ready" else "until %s") % g["expires"])
        if not g.get("download"):
            extra.append("no full-size link")
        say("  %-28s %-26s %4d photos  %8s  %s%s" % (g["id"], g.get("title", "")[:26], len(g["photos"]), mbs(view + thumb), state, ("  (" + "; ".join(extra) + ")") if extra else ""))
    for line in leaks(root, cfg):
        say("PRIVACY: " + line)


def cmd_show(root, who):
    root, cfg = open_home(root)
    g = find_gallery(root, who)
    view, thumb = weight(g)
    cv = cover_of(g)
    say("%s  (id: %s, %s)" % (g["title"], g["id"], "taken down" if g.get("state") == "down" else "ready"))
    for label, key in (("Date", "date"), ("Place", "place"), ("Note", "note"), ("Available until", "expires"), ("Full-size download", "download")):
        say("  %-19s %s" % (label + ":", g.get(key) or "(not set)"))
    say("  %-19s %s, %s order, large photos up to %dpx" % ("Photos:", photo_word(len(g["photos"])), {"time": "capture time", "name": "file name", "manual": "hand-arranged"}.get(g.get("order"), "capture time"), g.get("size", VIEW_EDGE)))
    if cv:
        say("  %-19s photo %d (%s)%s" % ("Cover:", cv["n"], os.path.basename(cv["file"]), "" if g.get("cover") else "  [not chosen yet: this is the first horizontal]"))
    for s in sorted(g.get("sections") or [], key=lambda s: s["n"]):
        say("  %-19s '%s' from photo %d" % ("Part:", s["title"], s["n"]))
    say("  %-19s %s (%s of small photos, %s of large ones)" % ("Size online:", mbs(view + thumb), mbs(thumb), mbs(view)))
    say("  %-19s %s" % ("Photos read from:", g.get("source") or "(unknown)"))
    say("  %-19s %s" % ("Folder:", posix(os.path.relpath(gallery_dir(root, cfg, g), root))))
    say("  %-19s %s" % ("Private address:", address_of(root, cfg, g)))
    if expired(g) and g.get("state") != "down":
        say("  This gallery is past its date. Ask whether to take it down.")


def cmd_favorites(root, who, text, opt):
    root, cfg = open_home(root)
    g = find_gallery(root, who)
    m = re.search(r"(?im)^\s*photos\s*:\s*(.+)$", text)
    nums, missing = parse_numbers(m.group(1) if m else text, g)
    if not nums:
        fail("no photo numbers from this gallery were found in that text. The list looks like:  Photos: 3, 17, 42-45")
    order = dict((p["n"], i) for i, p in enumerate(g["photos"]))
    chosen = sorted([p for p in g["photos"] if p["n"] in nums], key=lambda p: order[p["n"]])
    names = [os.path.basename(p["file"]) for p in chosen]
    out = os.path.join(root, ".studio", "galleries", "%s-favorites-%s.txt" % (g["id"], time.strftime("%Y-%m-%d")))
    lines = ["Favorites for %s, read %s" % (g["title"], time.strftime("%Y-%m-%d")), "%s" % photo_word(len(chosen)), "",
             "Number  Original file"] + ["%6d  %s" % (p["n"], orig_path(root, p)) for p in chosen] + \
            ["", "File names on one line, for a file name search in your photo program:", " ".join(os.path.splitext(n)[0] for n in names), ""]
    write_text(out, "\n".join(lines))
    say("%s chosen in '%s'." % (photo_word(len(chosen)).capitalize(), g["title"]))
    for p in chosen[:40]:
        say("  %4d  %s" % (p["n"], os.path.basename(p["file"])))
    if len(chosen) > 40:
        say("  ... and %d more." % (len(chosen) - 40))
    say("Full list saved to %s" % posix(os.path.relpath(out, root)))
    if missing:
        say("These numbers are not in the gallery and were left out: %s" % ", ".join(str(n) for n in missing[:30]))
    if opt.get("copy-to"):
        dest = os.path.abspath(os.path.expanduser(opt["copy-to"]))
        if inside(dest, publish_dir(root, cfg)):
            fail("that folder is inside the folder that gets published. Full-size files must not go there. Choose a folder elsewhere.")
        if any(os.path.realpath(dest) == os.path.realpath(os.path.dirname(orig_path(root, p))) for p in chosen):
            fail("that is the folder the originals are in. Choose a new folder for the copies.")
        os.makedirs(dest, exist_ok=True)
        copied, lost = 0, []
        for p in chosen:
            src = orig_path(root, p)
            target = os.path.join(dest, os.path.basename(src))
            if not os.path.isfile(src):
                lost.append(os.path.basename(src))
                continue
            if os.path.exists(target) and os.path.getsize(target) == os.path.getsize(src):
                continue
            if os.path.exists(target):
                target = os.path.join(dest, "%04d-%s" % (p["n"], os.path.basename(src)))
            shutil.copy2(src, target)
            copied += 1
        say("Copied %d full-size file(s) to %s. The originals are where they were." % (copied, dest))
        if lost:
            say("Could not find %d original(s): %s" % (len(lost), ", ".join(lost[:8])))


def cmd_message(root, who):
    root, cfg = open_home(root)
    g = find_gallery(root, who)
    st = studio_of(root, cfg)
    link = address_of(root, cfg, g)
    first = re.split(r"\s+(?:and|&|\+)\s+", g["title"])
    hello = " and ".join(x.split()[0] for x in first if x.split()) or "there"
    say("A plain draft. Put it in the photographer's own words, show it to them, and let them send it. Nothing is sent from here.")
    say("")
    say("Subject: Your photographs are ready")
    say("")
    say("Hi %s," % hello)
    say("")
    say("Your gallery is ready: %s" % link)
    say("")
    say("There are %s, in the order of the day. Tap any photo to see it large and save it.%s"
        % (photo_word(len(g["photos"])), " To download everything at full size, use the Download all link at the top." if g.get("download") else ""))
    say("")
    say("To choose favorites, tap the circle under a photo, then Send my favorites when you are done. They are kept on the phone or computer you chose them on until you send them.")
    if g.get("expires"):
        say("")
        say("The gallery will be available until %s." % nice_date(g["expires"]))
    say("")
    say("One thing to know: the link is the key. Anyone you pass it to can see the photos, so share it only with people you want to have it.")
    say("")
    say(st["name"] or "[sign-off]")
    say("")
    if "[your site address]" in link:
        say("Note: the site address is not known yet. Set it with:  studio <folder> address https://www.theirsite.com")
    if g.get("state") == "down":
        say("Note: this gallery has been taken down. Build it again before sending the link.")
    if not g.get("download"):
        say("Note: there is no full-size download link yet. Ask if they want one (set <folder> %s download <link>)." % g["id"])
    say("Note: the link works only after the site has been published with this gallery in it. Check the live page before the message goes out.")


def cmd_relink(root, who):
    root, cfg = open_home(root)
    g = find_gallery(root, who)
    old = gallery_dir(root, cfg, g)
    g["slug"] = new_slug(g["id"])
    if os.path.isdir(old):
        os.rename(old, gallery_dir(root, cfg, g))
    finish(root, cfg, g)
    say("'%s' has a new private address: %s" % (g["title"], address_of(root, cfg, g)))
    if g.get("state") != "down":
        say("The old address keeps working until the site is published again. After that it shows nothing, so send the client the new one.")


def cmd_down(root, who, opt):
    root, cfg = open_home(root)
    g = find_gallery(root, who)
    gdir = gallery_dir(root, cfg, g)
    pub = publish_dir(root, cfg)
    if os.path.isdir(gdir) and inside(gdir, os.path.join(pub, "g")) and PAGE_MARK in (read_text(os.path.join(gdir, "index.html")) if os.path.isfile(os.path.join(gdir, "index.html")) else PAGE_MARK):
        shutil.rmtree(gdir)
    g["state"] = "down"
    if "forget" in opt:
        os.remove(manifest_path(root, g["id"]))
        say("Took '%s' down and forgot it. The original photos were not touched." % g["title"])
    else:
        save_gallery(root, g)
        say("Took '%s' out of the published folder. Its settings are kept, so  build  brings it back at the same address. The original photos were not touched." % g["title"])
    if not [x for x in all_galleries(root) if x.get("state") == "ready"]:
        line = remove_rule(root, cfg)
        if line:
            say(line)
        stop_keeping_out(root, cfg)
        gfolder = os.path.join(pub, "g")
        blank = os.path.join(gfolder, "index.html")
        if os.path.isfile(blank) and PAGE_MARK in read_text(blank) and os.listdir(gfolder) == ["index.html"]:
            os.remove(blank)
        if os.path.isdir(gfolder) and not os.listdir(gfolder):
            os.rmdir(gfolder)
    write_json(home_paths(root)[1], cfg)
    say("The copy that is already online stays there until the site is published again. Do that now if the gallery should be gone.")


def cmd_build(root, who):
    be = need_backend()
    root, cfg = open_home(root)
    g = find_gallery(root, who)
    gdir = gallery_dir(root, cfg, g)
    todo = [p for p in g["photos"] if not (os.path.isfile(os.path.join(gdir, "p", "%04d.jpg" % p["n"])) and os.path.isfile(os.path.join(gdir, "t", "%04d.jpg" % p["n"])))]
    lost = [p for p in todo if not os.path.isfile(orig_path(root, p))]
    todo = [p for p in todo if p not in lost]
    done, failed = render_all(root, gdir, todo, be, g.get("size", VIEW_EDGE))
    bad = set(id(p) for p in todo if p not in done) | set(id(p) for p in lost)
    g["photos"] = [p for p in g["photos"] if id(p) not in bad]
    finish(root, cfg, g, bring_back=True)
    say("Wrote the page for '%s' again (%s%s)." % (g["title"], photo_word(len(g["photos"])), ", %d made again from the originals" % len(done) if done else ""))
    if lost:
        say("%d photo(s) were left out because their originals are no longer where they were: %s" % (len(lost), ", ".join(os.path.basename(p["file"]) for p in lost[:8])))
    if failed:
        say("Could not open %d file(s): %s" % (len(failed), "; ".join(failed[:5])))
    say("Address: %s" % address_of(root, cfg, g))


# ---------------------------------------------------------------- a sample to look at

def _bmp(path, w, h, top, bottom):
    """A plain two-tone gradient with a lighter block in it, written as a BMP so any tool can turn it into a JPEG."""
    row_len = (w * 3 + 3) // 4 * 4
    with open(path, "wb") as f:
        f.write(b"BM" + struct.pack("<IHHI", 54 + row_len * h, 0, 0, 54))
        f.write(struct.pack("<IiiHHIIiiII", 40, w, h, 1, 24, 0, row_len * h, 2835, 2835, 0, 0))
        x0, x1, y0, y1 = int(w * 0.40), int(w * 0.60), int(h * 0.34), int(h * 0.80)
        for y in range(h - 1, -1, -1):                   # BMP rows run bottom to top
            t = y / float(h - 1)
            c = [int(top[k] + (bottom[k] - top[k]) * t) for k in range(3)]
            px = bytes((c[2], c[1], c[0]))
            if y0 <= y < y1:
                lighter = bytes(min(255, v + 18) for v in (c[2], c[1], c[0]))
                row = px * x0 + lighter * (x1 - x0) + px * (w - x1)
            else:
                row = px * w
            f.write(row + b"\x00" * (row_len - w * 3))


def cmd_sample(root, opt):
    be = need_backend()
    count = int(opt["count"]) if opt.get("count", "").isdigit() else 24
    count = max(6, min(count, 200))
    root = os.path.abspath(root)
    src = os.path.join(root, "sample-photos")
    if os.path.isdir(src) and os.listdir(src):
        fail("there is already a 'sample-photos' folder here. Delete it first, or make the gallery from it with:  new")
    os.makedirs(src, exist_ok=True)
    tones = [((126, 120, 108), (196, 186, 170)), ((96, 106, 98), (168, 176, 162)), ((74, 82, 92), (150, 158, 166)),
             ((172, 150, 136), (224, 208, 196)), ((112, 108, 104), (190, 186, 180)), ((142, 132, 112), (214, 204, 184)),
             ((88, 92, 84), (158, 160, 148))]
    start = datetime.datetime(2026, 10, 17, 13, 5, 0)
    tmp = tempfile.mkdtemp()
    try:
        for i in range(count):
            vertical = i % 4 == 2
            w, h = (1600, 2400) if vertical else (2400, 1600)
            bmp = os.path.join(tmp, "s.bmp")
            _bmp(bmp, w, h, *tones[i % len(tones)])
            cam = "A" if i % 3 else "B"                  # two cameras, so file name order is not the order of the day
            out = os.path.join(src, "%s_%04d.jpg" % (cam, 4100 + (i * 7) % 997 if cam == "A" else 200 + i))
            if be == "pillow":
                from PIL import Image
                with Image.open(bmp) as im:
                    im.save(out, "JPEG", quality=88)
            elif be == "sips":
                run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "88", bmp, "--out", out])
            else:
                run(["magick", bmp, "-quality", "88", out])
            taken = (start + datetime.timedelta(seconds=i * 53)).strftime("%Y:%m:%d %H:%M:%S")
            clean_jpeg(out, make_exif(artist="Sample Studio", copyright="(c) Sample Studio", taken=taken))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    say("Made %d placeholder images in sample-photos/. They are plain gradients, not real photographs." % count)
    cmd_new(root, {"name": "Maya and Jon", "from": src, "date": "2026-10-17", "place": "Juniper Hall, Riverton", "site": opt.get("site")})


# ---------------------------------------------------------------- command line

def split_args(rest, flags=(), switches=()):
    """Positional words, and a dict of --flag value pairs and bare --switches."""
    words, opt, i = [], {}, 0
    while i < len(rest):
        a = rest[i]
        if a.startswith("--") and a[2:] in switches:
            opt[a[2:]] = True
        elif a.startswith("--") and a[2:] in flags:
            if i + 1 >= len(rest):
                fail("%s needs a value after it." % a)
            opt[a[2:]] = rest[i + 1]
            i += 1
        elif a.startswith("--"):
            fail("unknown option %s. Run with  help  to see the commands." % a)
        else:
            words.append(a)
        i += 1
    return words, opt


def main(argv):
    if len(argv) < 2 or argv[1] in ("-h", "--help", "help"):
        say(__doc__)
        return
    cmd, rest = argv[1], argv[2:]
    need = lambda words, n, usage: fail("use:  gallery.py " + usage) if len(words) < n else None
    if cmd == "new":
        w, o = split_args(rest, ("name", "from", "date", "place", "size", "spread", "site"))
        need(w, 1, 'new <folder> --name "..." --from <photo folder>')
        cmd_new(w[0], o)
    elif cmd == "add":
        w, o = split_args(rest, ("from",), ("replace", "all"))
        need(w, 2, "add <folder> <gallery> [--from <photo folder>] [--replace] [--all]")
        cmd_add(w[0], w[1], o)
    elif cmd == "remove":
        w, o = split_args(rest)
        need(w, 3, "remove <folder> <gallery> <numbers>")
        cmd_remove(w[0], w[1], " ".join(w[2:]))
    elif cmd == "move":
        w, o = split_args(rest, ("after", "before"), ("first", "last"))
        need(w, 3, "move <folder> <gallery> <numbers> --after <n> | --before <n> | --first | --last")
        cmd_move(w[0], w[1], " ".join(w[2:]), o)
    elif cmd == "order":
        w, o = split_args(rest)
        need(w, 3, "order <folder> <gallery> time|name")
        cmd_order(w[0], w[1], w[2])
    elif cmd == "cover":
        w, o = split_args(rest)
        need(w, 3, "cover <folder> <gallery> <number or file name>")
        cmd_cover(w[0], w[1], w[2])
    elif cmd == "section":
        w, o = split_args(rest)
        need(w, 4, 'section <folder> <gallery> <number> "<title>"')
        cmd_section(w[0], w[1], w[2], w[3])
    elif cmd == "set":
        w, o = split_args(rest)
        need(w, 4, "set <folder> <gallery> <key> <value>")
        cmd_set(w[0], w[1], w[2:])
    elif cmd == "studio":
        w, o = split_args(rest)
        need(w, 3, "studio <folder> <key> <value>")
        cmd_studio(w[0], w[1:])
    elif cmd == "status":
        w, o = split_args(rest)
        cmd_status(w[0] if w else ".")
    elif cmd == "candidates":
        w, o = split_args(rest, ("count",))
        need(w, 2, "candidates <folder> <gallery> [--count 12]")
        cmd_candidates(w[0], w[1], o)
    elif cmd == "list":
        w, o = split_args(rest)
        cmd_list(w[0] if w else ".")
    elif cmd == "show":
        w, o = split_args(rest)
        need(w, 2, "show <folder> <gallery>")
        cmd_show(w[0], w[1])
    elif cmd == "favorites":
        w, o = split_args(rest, ("copy-to",))
        need(w, 3, 'favorites <folder> <gallery> "<pasted list>"')
        cmd_favorites(w[0], w[1], " ".join(w[2:]), o)
    elif cmd == "message":
        w, o = split_args(rest)
        need(w, 2, "message <folder> <gallery>")
        cmd_message(w[0], w[1])
    elif cmd == "relink":
        w, o = split_args(rest)
        need(w, 2, "relink <folder> <gallery>")
        cmd_relink(w[0], w[1])
    elif cmd == "down":
        w, o = split_args(rest, (), ("forget",))
        need(w, 2, "down <folder> <gallery> [--forget]")
        cmd_down(w[0], w[1], o)
    elif cmd == "build":
        w, o = split_args(rest)
        need(w, 2, "build <folder> <gallery>")
        cmd_build(w[0], w[1])
    elif cmd == "sample":
        w, o = split_args(rest, ("count", "site"))
        cmd_sample(w[0] if w else ".", o)
    else:
        fail("unknown command '%s'. Run with  help." % cmd)


if __name__ == "__main__":
    main(sys.argv)
