#!/usr/bin/env python3
"""Wedding story builder for the Studio Story skill. Standard library only; resizing uses whichever of
Pillow, macOS `sips` or ImageMagick is on the computer.

  story.py new <folder> "<couple venue city>"   make the folders and an empty story file for one wedding
  story.py photos <folder> <story>              small look-at copies of every export, numbered in the order of the day
  story.py build <folder> <story>               check the story file, size and name the chosen photos, write the page
  story.py status <folder>                      list the stories in this folder and where each one stands

Two kinds of folder, worked out automatically:
  a site made with the Studio Website skill   -> the page goes in site/weddings/, photos in site/images/weddings/
  any other folder                            -> a ready-to-post package in stories/<story>/post/

Originals are only ever read. Web copies are JPEG, sRGB where possible, with camera and location data removed.
"""
import datetime
import html
import json
import os
import re
import shutil
import struct
import subprocess
import sys

IMAGE_EXT = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".heic", ".heif", ".webp")
THUMB_EDGE, WEB_EDGE, HERO_EDGE = 480, 1600, 2400
THUMB_QUALITY, QUALITY = 60, 80
SRGB = "/System/Library/ColorSync/Profiles/sRGB Profile.icc"
HERE = os.path.dirname(os.path.abspath(__file__))
FILLER = re.compile(r"lorem ipsum|dolor sit amet|sed do eiusmod", re.I)
LINK = re.compile(r"\[([^\]\[]+)\]\(([^)\s]+)\)")


def say(*a):
    print(*a)


def fail(msg):
    print("Stopped: " + msg)
    sys.exit(1)


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")


def posix(path):
    return path.replace(os.sep, "/")


def natural(s):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


# ---------------------------------------------------------------- image tools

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


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout).strip()[:300])
    return r.stdout


def _segments(path, limit=512 * 1024):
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


def _ifd(t, e, off):
    out = {}
    if off + 2 > len(t):
        return out
    n = struct.unpack(e + "H", t[off:off + 2])[0]
    for k in range(n):
        p = off + 2 + k * 12
        if p + 12 > len(t):
            break
        tag, typ, cnt = struct.unpack(e + "HHI", t[p:p + 8])
        out[tag] = (typ, cnt, t[p + 8:p + 12])
    return out


def _exif(path):
    for marker, body in _segments(path):
        if marker == 0xE1 and body[:6] == b"Exif\x00\x00" and len(body) >= 14:
            t = body[6:]
            e = "<" if t[:2] == b"II" else ">"
            return t, e, _ifd(t, e, struct.unpack(e + "I", t[4:8])[0])
    return None, None, {}


def jpeg_orientation(path):
    t, e, ifd0 = _exif(path)
    if 0x0112 in ifd0 and ifd0[0x0112][0] == 3:
        v = struct.unpack(e + "H", ifd0[0x0112][2][:2])[0]
        return v if 1 <= v <= 8 else 1
    return 1


def capture_time(path):
    """When the photo was taken, as 'YYYY:MM:DD HH:MM:SS', or '' when the file does not say."""
    if not path.lower().endswith((".jpg", ".jpeg")):
        return ""
    t, e, ifd0 = _exif(path)
    if t is None:
        return ""

    def text(entry):
        typ, cnt, val = entry
        if typ != 2 or cnt < 19:
            return ""
        off = struct.unpack(e + "I", val)[0]
        s = t[off:off + 19].decode("ascii", "ignore")
        return s if re.match(r"\d{4}:\d\d:\d\d \d\d:\d\d:\d\d$", s) and not s.startswith("0000") else ""

    if 0x8769 in ifd0:
        sub = _ifd(t, e, struct.unpack(e + "I", ifd0[0x8769][2])[0])
        for tag in (0x9003, 0x9004):
            if tag in sub and text(sub[tag]):
                return text(sub[tag])
    return text(ifd0[0x0132]) if 0x0132 in ifd0 else ""


def jpeg_pixels(path):
    """Width and height of the stored pixels of a JPEG, before any turn the file asks for."""
    for marker, body in _segments(path):
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC) and len(body) >= 5:
            h, w = struct.unpack(">HH", body[1:5])
            return w, h
    return 0, 0


_SIPS_TURNS = None


def sips_turns(sample):
    """Whether this Mac's sips already turns a photo upright as it saves it. Newer macOS does and still leaves
    the 'turn me' note in the file; older macOS does not. Worked out once, on a tiny copy."""
    global _SIPS_TURNS
    if _SIPS_TURNS is None:
        import tempfile
        d = tempfile.mkdtemp()
        try:
            a, b = os.path.join(d, "a.jpg"), os.path.join(d, "b.jpg")
            run(["sips", "-s", "format", "jpeg", "-z", "40", "80", sample, "--out", a])
            strip_jpeg(a)
            before = jpeg_pixels(a)
            with open(a, "rb") as f:
                data = f.read()
            exif = (b"Exif\x00\x00MM\x00\x2a\x00\x00\x00\x08\x00\x01"
                    b"\x01\x12\x00\x03\x00\x00\x00\x01\x00\x06\x00\x00\x00\x00\x00\x00")
            with open(a, "wb") as f:
                f.write(data[:2] + b"\xff\xe1" + struct.pack(">H", len(exif) + 2) + exif + data[2:])
            run(["sips", "-s", "format", "jpeg", a, "--out", b])
            _SIPS_TURNS = jpeg_pixels(b) == (before[1], before[0])
        except Exception:
            _SIPS_TURNS = True
        finally:
            shutil.rmtree(d, ignore_errors=True)
    return _SIPS_TURNS


def strip_jpeg(path):
    """Remove EXIF, XMP, IPTC and comments from a JPEG in place. Keeps the color profile."""
    with open(path, "rb") as f:
        data = f.read()
    if data[:2] != b"\xff\xd8":
        return
    out, i = [b"\xff\xd8"], 2
    while i + 4 <= len(data) and data[i] == 0xFF:
        marker = data[i + 1]
        if marker == 0xDA:
            break
        size = struct.unpack(">H", data[i + 2:i + 4])[0]
        if marker not in (0xE1, 0xED, 0xFE):
            out.append(data[i:i + 2 + size])
        i += 2 + size
    out.append(data[i:])
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(b"".join(out))
    os.replace(tmp, path)


def size_of(path, be):
    """Width and height of a photo. For a file that asks to be turned (a phone photo), use upright_size instead."""
    if be == "pillow":
        from PIL import Image, ImageOps
        with Image.open(path) as im:
            return ImageOps.exif_transpose(im).size
    if be == "sips":
        o = run(["sips", "-g", "pixelWidth", "-g", "pixelHeight", path])
        w, h = re.search(r"pixelWidth:\s*(\d+)", o), re.search(r"pixelHeight:\s*(\d+)", o)
        if not (w and h):
            raise RuntimeError("not a photo this computer can open")
        return int(w.group(1)), int(h.group(1))
    o = run(["magick", "identify", "-format", "%w %h", path + "[0]"])
    w, h = o.split()[:2]
    return int(w), int(h)


def upright_size(src, copy, be):
    """Size of the original as it is seen. `copy` is a resized copy this script made, which is always upright."""
    w, h = size_of(src, be)
    cw, ch = size_of(copy, be)
    long_edge, short_edge = max(w, h), min(w, h)
    return (long_edge, short_edge) if cw >= ch else (short_edge, long_edge)


def resize(src, dst, edge, quality, be):
    """Write a JPEG copy of src at dst, long edge at most `edge`, upright, without metadata. Never enlarges."""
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
            if icc:
                kw["icc_profile"] = icc
            im.save(dst, "JPEG", **kw)
        return
    if be == "sips":
        o = run(["sips", "-g", "pixelWidth", "-g", "pixelHeight", src])
        dims = [int(x) for x in re.findall(r"pixel(?:Width|Height):\s*(\d+)", o)]
        cmd = ["sips", "-s", "format", "jpeg", "-s", "formatOptions", str(quality)]
        if os.path.exists(SRGB):
            cmd += ["-m", SRGB]
        if dims and max(dims) > edge:
            cmd += ["-Z", str(edge)]
        run(cmd + [src, "--out", dst])
        turn = {3: "180", 6: "90", 8: "270"}.get(jpeg_orientation(dst))
        if turn and not sips_turns(dst):
            run(["sips", "-r", turn, dst])
        strip_jpeg(dst)
        return
    run(["magick", src + "[0]", "-auto-orient", "-colorspace", "sRGB", "-resize", "%dx%d>" % (edge, edge),
         "-strip", "-quality", str(quality), dst])


def shape(w, h):
    r = w / float(h)
    return "horizontal" if r > 1.12 else "vertical" if r < 0.89 else "square"


# ---------------------------------------------------------------- folders and files

def is_site(root):
    css = os.path.join(root, "site", "css", "site.css")
    if not (os.path.isfile(css) and os.path.isdir(os.path.join(root, "site", "weddings"))):
        return False
    try:
        with open(css, encoding="utf-8") as f:
            return ".st-post" in f.read()
    except OSError:
        return False


def context(root, name):
    root = os.path.abspath(root)
    if not os.path.isdir(root):
        fail("'%s' is not a folder." % root)
    s = slug(name)
    if not s:
        fail("give the story a name, for example: maya-jon-the-foundry-long-island-city")
    j = os.path.join
    if is_site(root):
        c = {"mode": "site", "originals": j(root, "originals", "weddings", s), "work": j(root, ".studio", "stories", s),
             "images": j(root, "site", "images", "weddings", s), "page": j(root, "site", "weddings", s + ".html")}
    else:
        base = j(root, "stories", s)
        c = {"mode": "post", "originals": j(base, "originals"), "work": j(base, "work"),
             "images": j(base, "post", "images"), "page": j(base, "post", "index.html")}
    c.update(root=root, slug=s, story=j(c["work"], "story.json"), manifest=j(c["work"], "photos.json"),
             thumbs=j(c["work"], "thumbs"))
    return c


def existing(root, name):
    c = context(root, name)
    if not os.path.isfile(c["story"]):
        fail("there is no story called '%s' here yet. Start one with:  story.py new <folder> \"%s\"" % (c["slug"], name))
    return c


def read_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default
    except json.JSONDecodeError as e:
        fail("%s is not valid JSON (%s). Fix it and run this again." % (path, e))


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, path)


def write_text(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def profile(root):
    p = read_json(os.path.join(root, ".studio", "profile.json"), {}) or {}
    owners = p.get("owner_names") or []
    if isinstance(owners, str):
        owners = [owners]
    return {"studio": (p.get("studio_name") or "").strip(), "owner": " and ".join(o for o in owners if o).strip(),
            "city": (p.get("city") or "").strip(), "domain": (p.get("domain") or "").strip()}


SKELETON = {
    "kind": "Real wedding", "couple": "", "ok_to_feature": False,
    "venue": "", "venue_url": "", "city": "", "region": "", "date_line": "",
    "title": "", "seo_title": "", "description": "", "excerpt": "",
    "hero": {"n": 0, "name": "", "alt": ""},
    "intro": [], "quote": {"text": "", "who": ""},
    "chapters": [{"heading": "", "text": [], "photos": [{"n": 0, "name": "", "alt": ""}]}],
    "tips": [], "vendors": [], "closing": {"heading": "", "text": ""}, "faq": [],
    "film_embed": "", "contact_url": "", "back_url": "", "page_url": "",
}


# ---------------------------------------------------------------- new / status

def cmd_new(root, name):
    c = context(root, name)
    if os.path.isfile(c["story"]):
        say("This story already exists: %s" % c["slug"])
    else:
        write_json(c["story"], SKELETON)
        say("Story started: %s" % c["slug"])
    os.makedirs(c["originals"], exist_ok=True)
    say("Kind of folder: %s" % ("a site made with the Studio Website skill; the page will go in site/weddings/"
                                if c["mode"] == "site" else "no Studio Website site here; you get a ready-to-post package"))
    say("Exported photos go in:  %s" % c["originals"])
    say("Facts and write-up go in:  %s" % c["story"])
    if not profile(c["root"])["studio"]:
        say("No studio details saved yet (.studio/profile.json). Ask for the studio name, the photographer's name, city and website address, and save them there.")


def story_folders(root):
    out = []
    for base, sub in ((os.path.join(root, ".studio", "stories"), ""), (os.path.join(root, "stories"), "work")):
        if os.path.isdir(base):
            for d in sorted(os.listdir(base)):
                if os.path.isfile(os.path.join(base, d, sub, "story.json")):
                    out.append(d)
    return sorted(set(out))


def cmd_status(root):
    root = os.path.abspath(root)
    names = story_folders(root)
    if not names:
        say("No stories started in this folder yet.")
        return
    for n in names:
        c = context(root, n)
        st = read_json(c["story"], {}) or {}
        m = read_json(c["manifest"], {}) or {}
        chosen = sum(1 for ch in st.get("chapters") or [] if isinstance(ch, dict) for e in ch.get("photos") or [] if isinstance(e, dict) and e.get("n"))
        say("%s\n  photos looked at: %d   chosen: %d   title: %s   page written: %s" % (
            n, len(m.get("photos") or []), chosen, st.get("title") or "(none yet)",
            "yes" if os.path.isfile(c["page"]) else "no"))


# ---------------------------------------------------------------- photos

def cmd_photos(root, name):
    c = existing(root, name)
    be = backend()
    if be is None:
        fail("this computer has no tool I can resize photos with. Install Pillow (python3 -m pip install Pillow), "
             "or follow 'Without Python or a resize tool' in the skill.")
    found = []
    for folder, dirs, files in os.walk(c["originals"]):
        dirs.sort()
        for fn in files:
            if not fn.startswith(".") and fn.lower().endswith(IMAGE_EXT):
                found.append(posix(os.path.relpath(os.path.join(folder, fn), c["originals"])))
    if not found:
        fail("no photos in %s yet. Export the wedding from Lightroom as JPEG, about 2500px on the long side, into that folder." % c["originals"])
    m = read_json(c["manifest"], None) or {"version": 1, "photos": [], "outputs": {}, "published": ""}
    known = dict((p["file"], p) for p in m["photos"])
    fresh = [f for f in found if f not in known]
    times = dict((f, capture_time(os.path.join(c["originals"], f))) for f in fresh)
    timed = all(times.values()) and all(p.get("time") for p in m["photos"]) if fresh else all(p.get("time") for p in m["photos"])
    fresh.sort(key=(lambda f: (times[f], natural(f))) if all(times.values()) else natural)
    nxt = max([p["n"] for p in m["photos"]] or [0]) + 1
    made, failed = 0, []
    for f in fresh:
        src = os.path.join(c["originals"], f)
        thumb = os.path.join(c["thumbs"], "%03d.jpg" % nxt)
        try:
            resize(src, thumb, THUMB_EDGE, THUMB_QUALITY, be)
            w, h = upright_size(src, thumb, be)
        except Exception as e:  # one bad file must not stop the batch
            failed.append("%s (%s)" % (f, str(e)[:120]))
            continue
        m["photos"].append({"n": nxt, "file": f, "width": w, "height": h, "shape": shape(w, h), "time": times[f],
                            "mtime": int(os.path.getmtime(src))})
        nxt += 1
        made += 1
    gone = [p["file"] for p in m["photos"] if p["file"] not in found]
    m["photos"].sort(key=lambda p: p["n"])
    write_json(c["manifest"], m)

    ps = m["photos"]
    by = {"horizontal": 0, "vertical": 0, "square": 0}
    for p in ps:
        by[p["shape"]] += 1
    say("Photos: %d (%d new). %d horizontal, %d vertical, %d square. Resized with: %s." % (
        len(ps), made, by["horizontal"], by["vertical"], by["square"], be))
    say("Look at the small copies, never the originals:  %s/NNN.jpg" % c["thumbs"])
    if timed:
        say("Numbered in the order they were taken.")
    else:
        say("These files do not all carry the time they were taken, so they are numbered by file name. Check the order of the day by eye.")
    say("")
    prev = None
    for p in ps:
        note = ""
        if prev and p.get("time") and prev.get("time") and p["shape"] == prev["shape"]:
            try:
                fmt = "%Y:%m:%d %H:%M:%S"
                gap = (datetime.datetime.strptime(p["time"], fmt) - datetime.datetime.strptime(prev["time"], fmt)).total_seconds()
                if 0 <= gap <= 2:
                    note = "  same moment as %d" % prev["n"]
            except ValueError:
                pass
        if max(p["width"], p["height"]) < WEB_EDGE * 0.9:
            note += "  small (%dpx)" % max(p["width"], p["height"])
        say("  %3d  %-10s  %s  %s%s" % (p["n"], p["shape"], (p.get("time") or "")[11:] or "--:--:--", p["file"], note))
        prev = p
    if failed:
        say("\nCould not be read (skipped):")
        for s in failed:
            say("  " + s)
    if gone:
        say("\n%d photo(s) were removed from the originals folder since last time: %s" % (len(gone), ", ".join(gone[:8])))
    if by["horizontal"] == 0:
        say("\nThere are no horizontal photos. The top of the page needs one; ask for a few.")


# ---------------------------------------------------------------- text helpers

def strings(value, skip=("venue_url", "film_embed", "contact_url", "back_url", "page_url", "url", "name_slug")):
    """Every piece of text in the story file, with where it is."""
    out = []

    def walk(v, where):
        if isinstance(v, str):
            out.append((where, v))
        elif isinstance(v, list):
            for i, x in enumerate(v):
                walk(x, "%s[%d]" % (where, i + 1))
        elif isinstance(v, dict):
            for k, x in v.items():
                if k not in skip and not (k == "name" and "n" in v):
                    walk(x, (where + "." if where else "") + k)
    walk(value, "")
    return out


def inline(s):
    """Escape text for a page; [words](address) becomes a link."""
    out, pos = [], 0
    for mt in LINK.finditer(s):
        out.append(html.escape(s[pos:mt.start()], quote=False))
        url = mt.group(2)
        ext = ' target="_blank" rel="noopener"' if url.startswith("http") else ""
        out.append('<a href="%s"%s>%s</a>' % (html.escape(url, quote=True), ext, html.escape(mt.group(1), quote=False)))
        pos = mt.end()
    out.append(html.escape(s[pos:], quote=False))
    return "".join(out)


def plain(s):
    return LINK.sub(lambda mt: mt.group(1), s)


def attr(s):
    return html.escape(plain(s), quote=True)


def safe_url(u):
    return bool(re.match(r"(https?://|mailto:|/|\.\./|[\w\-./]+\.html)", u)) and not re.match(r"\s*(javascript|data):", u, re.I)


def paras(v):
    if isinstance(v, str):
        v = [v]
    return [p.strip() for p in (v or []) if isinstance(p, str) and p.strip()]


# ---------------------------------------------------------------- checking the story file

def check(st, m, c, prof):
    must, should = [], []
    photos = dict((p["n"], p) for p in m.get("photos") or [])
    if st.get("ok_to_feature") is not True:
        must.append("ok_to_feature is not true. Ask the photographer whether the couple is happy to be featured; set it only on a clear yes.")
    for key, label in (("couple", "the couple's first names"), ("venue", "the venue name"), ("city", "the city"),
                       ("title", "the page title"), ("description", "the search description")):
        if not str(st.get(key) or "").strip():
            must.append("%s is empty (%s)." % (key, label))
    for where, text in strings(st):
        rest = LINK.sub("", text)
        if "[" in rest or "]" in rest:
            must.append("%s still has a bracketed note in it: %s" % (where, text[:70]))
        if FILLER.search(text):
            must.append("%s is filler text. Replace it with real words or leave it empty." % where)
        if "\u2014" in text or "\u2013" in text:
            must.append("%s has a long dash in it. Use a comma, a period or 'to'." % where)
        for mt in LINK.finditer(text):
            if not safe_url(mt.group(2)):
                must.append("%s links to an address I will not use: %s" % (where, mt.group(2)[:60]))
    for key in ("venue_url", "film_embed", "contact_url", "back_url", "page_url"):
        u = str(st.get(key) or "").strip()
        if u and (not safe_url(u) or (key in ("film_embed", "page_url") and not u.startswith("https://"))):
            must.append("%s is not a web address I can use: %s" % (key, u[:60]))

    used, names = {}, {}

    def one(entry, where):
        if not isinstance(entry, dict):
            must.append("%s is not written as {\"n\": ..., \"name\": ..., \"alt\": ...}." % where)
            return None
        n = entry.get("n")
        if n not in photos:
            must.append("%s: there is no photo number %r. Run 'photos' to see the numbers." % (where, n))
            return None
        nm = slug(entry.get("name") or "")
        alt = str(entry.get("alt") or "").strip()
        if not nm or re.fullmatch(r"[a-z]*-?\d+", nm):
            must.append("%s (photo %d) needs a name that says what is happening, like first-look-on-the-rooftop." % (where, n))
        elif nm in names:
            must.append("%s (photo %d) has the same name as %s: %s. Every photo needs its own." % (where, n, names[nm], nm))
        else:
            names[nm] = where
        if len(alt.split()) < 4:
            must.append("%s (photo %d) needs a one-sentence description of what is in the photo." % (where, n))
        elif re.match(r"(an? )?(image|photo|picture|photograph) of\b", alt, re.I):
            should.append("%s (photo %d): the description starts with 'photo of'. Start with what is in it." % (where, n))
        elif len(alt) > 160:
            should.append("%s (photo %d): the description is long (%d characters). One plain sentence is enough." % (where, n, len(alt)))
        return n

    hero = one(st.get("hero"), "hero")
    if hero and photos[hero]["shape"] != "horizontal":
        should.append("The top photo (number %d) is %s. A horizontal photo fills the top of the page best." % (hero, photos[hero]["shape"]))
    chapters = [ch for ch in st.get("chapters") or [] if isinstance(ch, dict)]
    total = 0
    for i, ch in enumerate(chapters):
        where = "chapter %d" % (i + 1)
        if not str(ch.get("heading") or "").strip():
            must.append("%s has no heading." % where)
        if not (ch.get("photos") or []):
            must.append("%s (%s) has no photos." % (where, ch.get("heading") or ""))
        if not paras(ch.get("text")):
            should.append("%s (%s) has photos but no words. A sentence or two helps couples and Google." % (where, ch.get("heading") or ""))
        for k, e in enumerate(ch.get("photos") or []):
            n = one(e, "%s photo %d" % (where, k + 1))
            if n:
                total += 1
                if n in used:
                    must.append("photo %d is used twice (%s and %s)." % (n, used[n], where))
                used[n] = where
    if not chapters:
        must.append("there are no chapters yet.")
    elif not (20 <= total <= 40):
        should.append("%d photos chosen. 25 to 35 tells the day without wearing the reader out." % total)
    q = st.get("quote") or {}
    if str(q.get("text") or "").strip() and not str(q.get("who") or "").strip():
        must.append("the quote has no name under it (quote.who).")
    for i, v in enumerate(st.get("vendors") or []):
        if not isinstance(v, dict) or not str(v.get("role") or "").strip() or not str(v.get("name") or "").strip():
            must.append("vendor %d needs both a role and a name." % (i + 1))
        elif str(v.get("url") or "").strip() and not str(v["url"]).startswith("http"):
            must.append("vendor %d: the website address should start with https://" % (i + 1))
    for i, f in enumerate(st.get("faq") or []):
        if not isinstance(f, dict) or not str(f.get("q") or "").strip() or not str(f.get("a") or "").strip():
            must.append("question %d needs both a question and an answer." % (i + 1))
    for i, t in enumerate(st.get("tips") or []):
        if not isinstance(t, dict) or not str(t.get("text") or "").strip():
            must.append("tip %d has no text." % (i + 1))
    title, venue, desc = str(st.get("title") or ""), str(st.get("venue") or ""), str(st.get("description") or "")
    if title and venue and venue.lower() not in title.lower():
        should.append("The title does not name the venue. Couples search by venue: lead with it.")
    if desc and not (70 <= len(desc) <= 160):
        should.append("The search description is %d characters. Aim for 70 to 160." % len(desc))
    if len(str(st.get("seo_title") or "")) > 65:
        should.append("The search title is %d characters; Google cuts it off near 60." % len(st["seo_title"]))
    if not (st.get("vendors") or []):
        should.append("No vendors credited. Ask which they would like to credit; credits are how other vendors find and share the post.")
    if not prof["studio"]:
        should.append("No studio name saved (.studio/profile.json), so the page cannot say who photographed it.")
    if c["mode"] == "post" and not str(st.get("contact_url") or "").strip():
        should.append("contact_url is empty, so the page has no 'ask about your date' button.")
    return must, should


# ---------------------------------------------------------------- laying out rows

def make_rows(items):
    """Group photos into rows that fill the width at one height. `unit` is width divided by height."""
    rows, cur, total = [], [], 0.0
    for it in items:
        if it.get("full") and it["shape"] == "horizontal":
            if cur:
                rows.append(cur)
            rows.append([it])
            cur, total = [], 0.0
            continue
        if cur and (total >= 2.6 or total + it["unit"] > 3.7 or len(cur) == 4):
            rows.append(cur)
            cur, total = [], 0.0
        cur.append(it)
        total += it["unit"]
    if cur:
        rows.append(cur)
    if len(rows) >= 2 and len(rows[-1]) == 1 and rows[-1][0]["shape"] != "horizontal" \
            and len(rows[-2]) < 5 and not rows[-2][0].get("full"):
        rows[-2].append(rows.pop()[0])
    return rows


# ---------------------------------------------------------------- build

def cmd_build(root, name):
    c = existing(root, name)
    st = read_json(c["story"], {})
    m = read_json(c["manifest"], None)
    if not m or not m.get("photos"):
        fail("no photos have been looked at yet. Run:  story.py photos <folder> %s" % c["slug"])
    prof = profile(c["root"])
    must, should = check(st, m, c, prof)
    if must:
        say("Not built. %d thing(s) to fix in %s first:" % (len(must), c["story"]))
        for x in must:
            say("  - " + x)
        if should:
            say("\nWorth a look as well:")
            for x in should:
                say("  - " + x)
        sys.exit(1)
    be = backend()
    if be is None:
        fail("this computer has no tool I can resize photos with. Install Pillow: python3 -m pip install Pillow")
    photos = dict((p["n"], p) for p in m["photos"])
    square_as = "tall" if c["mode"] == "site" else None

    def prepare(entry, edge):
        p = photos[entry["n"]]
        nm = slug(entry["name"])
        src, dst = os.path.join(c["originals"], p["file"]), os.path.join(c["images"], nm + ".jpg")
        if not os.path.isfile(src):
            fail("the original for photo %d is missing: %s" % (p["n"], src))
        want = {"n": p["n"], "edge": edge, "mtime": int(os.path.getmtime(src))}
        old = (m.get("outputs") or {}).get(nm) or {}
        if not (os.path.isfile(dst) and all(old.get(k) == v for k, v in want.items()) and old.get("width")):
            resize(src, dst, edge, QUALITY, be)
            w, h = size_of(dst, be)
            want.update(width=w, height=h, kb=int(round(os.path.getsize(dst) / 1024.0)))
        else:
            want.update(width=old["width"], height=old["height"], kb=old.get("kb", 0))
        new_out[nm] = want
        sh = p["shape"]
        return {"file": nm + ".jpg", "alt": str(entry["alt"]).strip(), "width": want["width"], "height": want["height"],
                "shape": sh, "full": bool(entry.get("full")), "kb": want["kb"], "source": max(p["width"], p["height"]),
                "unit": (1.5 if sh == "horizontal" else 0.6667) if square_as else want["width"] / float(want["height"])}

    new_out = {}
    hero = prepare(st["hero"], HERO_EDGE)
    chapters = []
    for ch in st["chapters"]:
        if isinstance(ch, dict):
            chapters.append({"heading": ch["heading"].strip(), "text": paras(ch.get("text")),
                             "rows": make_rows([prepare(e, WEB_EDGE) for e in ch["photos"]])})
    for nm in (m.get("outputs") or {}):
        if nm not in new_out:  # a photo dropped or renamed since the last build: remove the copy this script made
            try:
                os.remove(os.path.join(c["images"], nm + ".jpg"))
            except OSError:
                pass
    m["outputs"] = new_out
    m["published"] = m.get("published") or datetime.date.today().isoformat()
    write_json(c["manifest"], m)

    d = {"st": st, "hero": hero, "chapters": chapters, "prof": prof, "c": c, "published": m["published"]}
    if c["mode"] == "site":
        written = [build_site(d)]
    else:
        written = build_post(d)
    count = sum(len(r) for ch in chapters for r in ch["rows"])
    heavy = ["%s (%d KB)" % (k + ".jpg", v["kb"]) for k, v in sorted(new_out.items()) if v.get("kb", 0) > 900]
    small = sorted(set(photos[e["n"]]["file"] for e in [st["hero"]] if max(photos[e["n"]]["width"], photos[e["n"]]["height"]) < HERO_EDGE * 0.9))
    say("Built: %s, %d photos plus the top photo." % (st["title"], count))
    for w in written:
        say("  " + w)
    say("  photos: %s" % c["images"])
    if small:
        should.append("The top photo is smaller than %dpx on its long side (%s). It may look soft on a large screen; ask for a bigger export." % (HERO_EDGE, small[0]))
    if heavy:
        should.append("Heavy files, slow on a phone: " + ", ".join(heavy[:6]))
    if should:
        say("\nWorth a look:")
        for x in should:
            say("  - " + x)
    if c["mode"] == "site":
        say("\nNext: open the page in the preview, then link it from the journal and portfolio pages (and the home page if it is a favorite).")
        if os.path.isfile(os.path.join(c["root"], "site", "weddings", "sample-wedding.html")):
            say("The sample story (site/weddings/sample-wedding.html) is still there. Once this story is approved, delete it and any links to it.")
    else:
        say("\nNext: open index.html to show them the page, then follow post.md to put it on their site.")


def common(d):
    st, prof = d["st"], d["prof"]
    kind = str(st.get("kind") or "Real wedding").strip()
    place = ", ".join(x for x in (st["venue"].strip(), st["city"].strip()) if x)
    who = prof["owner"] or prof["studio"]
    trade = "wedding photographer" if "wedding" in kind.lower() else "photographer"
    q = st.get("quote") or {}
    return {
        "kind": kind, "place": place, "who": who, "trade": trade, "title": st["title"].strip(),
        "seo_title": (str(st.get("seo_title") or "").strip() or
                      " | ".join(x for x in (st["title"].strip(), prof["studio"]) if x)),
        "description": st["description"].strip(), "excerpt": str(st.get("excerpt") or "").strip(),
        "date_line": str(st.get("date_line") or "").strip(), "intro": paras(st.get("intro")),
        "quote": (str(q.get("text") or "").strip(), str(q.get("who") or "").strip()),
        "tips": [(str(t.get("lead") or "").strip(), t["text"].strip()) for t in st.get("tips") or []],
        "vendors": [(v["role"].strip(), v["name"].strip(), str(v.get("url") or "").strip()) for v in st.get("vendors") or []],
        "closing": (str((st.get("closing") or {}).get("heading") or "").strip(), str((st.get("closing") or {}).get("text") or "").strip()),
        "faq": [(f["q"].strip(), f["a"].strip()) for f in st.get("faq") or []],
        "film": str(st.get("film_embed") or "").strip(), "couple": st["couple"].strip(), "venue": st["venue"].strip(),
    }


def body_blocks(d, x, photo_html, h2="h2"):
    """The write-up from the first paragraph to the last question, shared by both kinds of page."""
    o = []
    for p in x["intro"]:
        o.append("      <p>%s</p>" % inline(p))
    if x["quote"][0]:
        o.append("      <blockquote>\n        <p>%s</p>\n        <cite>%s</cite>\n      </blockquote>" % (inline(x["quote"][0]), inline(x["quote"][1])))
    for ch in d["chapters"]:
        o.append("\n      <%s>%s</%s>" % (h2, inline(ch["heading"]), h2))
        for p in ch["text"]:
            o.append("      <p>%s</p>" % inline(p))
        o.append(photo_html(ch["rows"]))
    if x["tips"]:
        o.append("\n      <%s>Planning tips for %s</%s>" % (h2, inline(x["venue"]), h2))
        for lead, text in x["tips"]:
            o.append("      <p>%s%s</p>" % ("<strong>%s</strong> " % inline(lead) if lead else "", inline(text)))
    return o


def vendor_items(x):
    out = []
    for role, name, url in x["vendors"]:
        nm = '<a href="%s" target="_blank" rel="noopener">%s</a>' % (html.escape(url, quote=True), inline(name)) if url else inline(name)
        out.append("          <li><strong>%s</strong> &middot; %s</li>" % (inline(role), nm))
    return "\n".join(out)


def json_ld(d, x, url, images):
    data = {"@context": "https://schema.org", "@type": "BlogPosting", "headline": plain(x["title"])[:110],
            "description": plain(x["description"]), "image": images, "datePublished": d["published"],
            "dateModified": datetime.date.today().isoformat(), "mainEntityOfPage": url}
    if x["who"]:
        data["author"] = {"@type": "Person" if d["prof"]["owner"] else "Organization", "name": x["who"]}
    if d["prof"]["studio"]:
        data["publisher"] = {"@type": "Organization", "name": d["prof"]["studio"]}
    return '<script type="application/ld+json" data-story>%s</script>' % json.dumps(data, ensure_ascii=False).replace("</", "<\\/")


# ---------------------------------------------------------------- a page inside a Studio Website site

def build_site(d):
    c, st, x, hero = d["c"], d["st"], common(d), d["hero"]
    wed = os.path.join(c["root"], "site", "weddings")
    others = sorted((f for f in os.listdir(wed) if f.endswith(".html") and f != c["slug"] + ".html"),
                    key=lambda f: (f != "sample-wedding.html", -os.path.getmtime(os.path.join(wed, f))))
    shell_from = c["page"] if os.path.isfile(c["page"]) else (os.path.join(wed, others[0]) if others else None)
    if not shell_from:
        fail("there is no page in site/weddings/ to take the header and footer from. Copy one back from the Studio Website template.")
    with open(shell_from, encoding="utf-8") as f:
        shell = f.read()
    if "<main>" not in shell or "</main>" not in shell:
        fail("%s has no <main> section, so I cannot tell where the story goes." % shell_from)
    img = "../images/weddings/%s/" % c["slug"]
    site = os.path.join(c["root"], "site")
    back = "../journal.html" if os.path.isfile(os.path.join(site, "journal.html")) else "../portfolio.html"

    def photo_html(rows):
        o = ['      <div class="st-photos">']
        for row in rows:
            o.append('        <div class="st-row">')
            for p in row:
                o.append('          <img class="%s" src="%s%s" alt="%s" loading="lazy" />' % (
                    "st-wide" if p["shape"] == "horizontal" else "st-tall", img, p["file"], attr(p["alt"])))
            o.append("        </div>")
        o.append("      </div>")
        return "\n".join(o)

    o = ["<main>", '<article class="st-post">', "", '  <header class="st-hero">',
         '    <img src="%s%s" alt="%s" />' % (img, hero["file"], attr(hero["alt"])), '    <div class="st-hero-text">',
         '      <p class="label"><a href="%s">%s</a> &middot; %s</p>' % (back, inline(x["kind"]), inline(x["place"])),
         '      <h1 class="title">%s</h1>' % inline(x["title"])]
    if x["date_line"]:
        o.append('      <p class="st-date">%s</p>' % inline(x["date_line"]))
    if x["excerpt"]:
        o.append('      <p class="st-excerpt">%s</p>' % inline(x["excerpt"]))
    o += ["    </div>", "  </header>", "", '  <div class="inner">', ""]
    if x["who"]:
        o.append('    <p class="st-byline">Photographed &amp; written by <a href="../about.html">%s</a>, %s%s, at %s.</p>\n' % (
            inline(x["who"]), inline(d["prof"]["city"]) + " " if d["prof"]["city"] else "", x["trade"], inline(x["venue"])))
    if x["film"]:
        o.append('    <div class="st-film">\n      <div class="film-frame">\n        <iframe src="%s" title="%s wedding film" allow="fullscreen; picture-in-picture" loading="lazy"></iframe>\n      </div>\n      <p class="st-film-caption">%s: the wedding film</p>\n    </div>\n' % (
            html.escape(x["film"], quote=True), attr(x["couple"]), inline(x["couple"])))
    o.append('    <div class="st-content">\n')
    o += body_blocks(d, x, photo_html)
    if x["vendors"]:
        o.append('\n      <section class="st-vendors">\n        <h2>The vendors</h2>\n        <ul>\n%s\n        </ul>\n      </section>' % vendor_items(x))
    if x["closing"][1]:
        o.append("\n      <h2>%s</h2>\n      <p>%s</p>" % (inline(x["closing"][0] or "Getting married at %s?" % x["venue"]), inline(x["closing"][1])))
    if x["faq"]:
        o.append('\n      <section class="st-faq">\n        <h2>%s: questions we get</h2>' % inline(x["venue"]))
        for q, a in x["faq"]:
            o.append("        <h3>%s</h3>\n        <p>%s</p>" % (inline(q), inline(a)))
        o.append("      </section>")
    o.append('\n    </div>\n\n    <div class="st-foot">\n      <a class="btn" href="%s">Back to the %s</a>\n      <a class="btn" href="../contact.html">Inquire</a>\n    </div>' % (
        back, "journal" if "journal" in back else "portfolio"))
    cards = []
    for f in others:
        if f == "sample-wedding.html" or len(cards) == 3:
            continue
        with open(os.path.join(wed, f), encoding="utf-8") as fh:
            t = fh.read()
        h1 = re.search(r'<h1 class="title">(.*?)</h1>', t, re.S)
        im = re.search(r'<header class="st-hero">\s*<img src="([^"]+)" alt="([^"]*)"', t)
        if h1 and im:
            cards.append('        <a class="st-more-card" href="%s">\n          <img src="%s" alt="%s" loading="lazy" />\n          <p class="st-more-kind">Real Wedding</p>\n          <h3 class="title">%s</h3>\n        </a>' % (
                f, im.group(1), im.group(2), h1.group(1).strip()))
    if cards:
        o.append('\n    <aside class="st-more">\n      <h2 class="label">Keep reading</h2>\n      <div class="st-more-grid">\n%s\n      </div>\n    </aside>' % "\n".join(cards))
    o += ["", "  </div>", "</article>", "</main>"]

    page = shell[:shell.index("<main>")] + "\n".join(o) + shell[shell.index("</main>") + len("</main>"):]
    page = re.sub(r"\s*<script type=\"application/ld\+json\" data-story>.*?</script>", "", page, flags=re.S)

    def put(pattern, value, text):
        return re.sub(pattern, lambda mt: mt.group(1) + value + mt.group(2), text, count=1, flags=re.S)
    page = put(r"(<title>).*?(</title>)", html.escape(plain(x["seo_title"]), quote=False), page)
    page = put(r'(<meta name="description" content=")[^"]*(")', attr(x["description"]), page)
    page = put(r'(<meta property="og:title" content=")[^"]*(")', attr(x["seo_title"]), page)
    page = put(r'(<meta property="og:description" content=")[^"]*(")', attr(x["description"]), page)
    can = re.search(r'<link rel="canonical" href="(https?://[^"/]+)(/[^"]*)?"', page)
    if can:
        origin = can.group(1)
        url = "%s/weddings/%s.html" % (origin, c["slug"])
        share = "%s/images/weddings/%s/%s" % (origin, c["slug"], hero["file"])
        page = put(r'(<link rel="canonical" href=")[^"]*(")', url, page)
        page = put(r'(<meta property="og:image" content=")[^"]*(")', share, page)
        if "yourdomain" not in origin:
            page = page.replace("</head>", json_ld(d, x, url, [share]) + "\n</head>", 1)
    write_text(c["page"], page)
    return "page: %s" % c["page"]


# ---------------------------------------------------------------- a ready-to-post package for any other site

def build_post(d):
    c, st, x, hero = d["c"], d["st"], common(d), d["hero"]
    out = os.path.dirname(c["page"])
    contact, back, url = (str(st.get(k) or "").strip() for k in ("contact_url", "back_url", "page_url"))

    def photo_html(rows):
        o = ['      <div class="photos">']
        for row in rows:
            solo = len(row) == 1 and row[0]["shape"] != "horizontal"
            o.append('        <div class="row%s">' % (" solo" if solo else ""))
            for p in row:
                o.append('          <img style="--r:%.4f" src="images/%s" alt="%s" width="%d" height="%d" loading="lazy" />' % (
                    p["unit"], p["file"], attr(p["alt"]), p["width"], p["height"]))
            o.append("        </div>")
        o.append("      </div>")
        return "\n".join(o)

    head = ['<!DOCTYPE html>', '<html lang="en">', "<head>", '<meta charset="UTF-8" />',
            '<meta name="viewport" content="width=device-width, initial-scale=1.0" />',
            "<title>%s</title>" % html.escape(plain(x["seo_title"]), quote=False),
            '<meta name="description" content="%s" />' % attr(x["description"]),
            '<meta property="og:type" content="article" />', '<meta property="og:title" content="%s" />' % attr(x["seo_title"]),
            '<meta property="og:description" content="%s" />' % attr(x["description"])]
    if url:
        share = url.rsplit("/", 1)[0] + "/images/" + hero["file"] if url.endswith(".html") else url.rstrip("/") + "/images/" + hero["file"]
        head += ['<link rel="canonical" href="%s" />' % html.escape(url, quote=True),
                 '<meta property="og:image" content="%s" />' % html.escape(share, quote=True),
                 '<meta name="twitter:card" content="summary_large_image" />', json_ld(d, x, url, [share])]
    head += ['<link rel="stylesheet" href="story.css" />', "</head>", "<body>"]
    o = ['<article class="story">', '  <header class="story-head">',
         '    <p class="kicker">%s &middot; %s</p>' % (inline(x["kind"]), inline(x["place"])), "    <h1>%s</h1>" % inline(x["title"])]
    if x["date_line"]:
        o.append('    <p class="dateline">%s</p>' % inline(x["date_line"]))
    if x["excerpt"]:
        o.append('    <p class="excerpt">%s</p>' % inline(x["excerpt"]))
    o += ["  </header>", '  <figure class="hero"><img src="images/%s" alt="%s" width="%d" height="%d" /></figure>' % (
        hero["file"], attr(hero["alt"]), hero["width"], hero["height"]), '  <div class="content">']
    if x["who"]:
        o.append('      <p class="byline">Photographed and written by %s, %s%s, at %s.</p>' % (
            inline(x["who"]), inline(d["prof"]["city"]) + " " if d["prof"]["city"] else "", x["trade"], inline(x["venue"])))
    if x["film"]:
        o.append('      <div class="film"><iframe src="%s" title="%s wedding film" allow="fullscreen; picture-in-picture" loading="lazy"></iframe></div>' % (
            html.escape(x["film"], quote=True), attr(x["couple"])))
    o += body_blocks(d, x, photo_html)
    if x["vendors"]:
        o.append('\n      <section class="vendors">\n        <h2>The vendors</h2>\n        <ul>\n%s\n        </ul>\n      </section>' % vendor_items(x))
    if x["closing"][1]:
        o.append("\n      <h2>%s</h2>\n      <p>%s</p>" % (inline(x["closing"][0] or "Getting married at %s?" % x["venue"]), inline(x["closing"][1])))
    if x["faq"]:
        o.append('\n      <section class="faq">\n        <h2>%s: questions we get</h2>' % inline(x["venue"]))
        for q, a in x["faq"]:
            o.append("        <h3>%s</h3>\n        <p>%s</p>" % (inline(q), inline(a)))
        o.append("      </section>")
    o.append("  </div>")
    foot = []
    if back:
        foot.append('    <a class="button" href="%s">More stories</a>' % html.escape(back, quote=True))
    if contact:
        foot.append('    <a class="button solid" href="%s">Ask about your date</a>' % html.escape(contact, quote=True))
    if foot or d["prof"]["studio"]:
        o.append('  <footer class="story-foot">\n%s%s  </footer>' % ("\n".join(foot) + "\n" if foot else "",
                 "    <p>%s</p>\n" % inline(d["prof"]["studio"]) if d["prof"]["studio"] else ""))
    o += ["</article>", "</body>", "</html>", ""]
    write_text(c["page"], "\n".join(head + o))
    css = os.path.join(out, "story.css")
    if not os.path.isfile(css):  # theirs to change once it exists
        shutil.copyfile(os.path.join(HERE, "..", "assets", "story.css"), css)

    # the same story as plain text, for pasting into a blog editor
    t = ["# %s" % plain(x["title"]), "",
         "Everything here is ready to paste into your blog editor. The photos are in the `images` folder beside this file, already sized and named.", "",
         "## Post settings", "", "- Post title: %s" % plain(x["title"]), "- Search (SEO) title: %s" % plain(x["seo_title"]),
         "- Search (SEO) description: %s" % plain(x["description"]), "- Web address ending: %s" % c["slug"],
         "- Cover photo: %s" % hero["file"], "  - Description (alt text): %s" % plain(hero["alt"])]
    if x["excerpt"]:
        t.append("- Excerpt: %s" % plain(x["excerpt"]))
    t += ["", "## The post, top to bottom", ""]
    if x["date_line"]:
        t += [x["date_line"], ""]
    for p in x["intro"]:
        t += [p, ""]
    if x["quote"][0]:
        t += ["> %s" % x["quote"][0], ">", "> %s" % x["quote"][1], ""]
    for ch in d["chapters"]:
        t += ["### %s" % ch["heading"], ""]
        for p in ch["text"]:
            t += [p, ""]
        for i, row in enumerate(ch["rows"]):
            t.append("Photos, row %d (side by side):" % (i + 1) if len(row) > 1 else "Photo, full width:")
            for p in row:
                t.append("- %s | alt text: %s" % (p["file"], plain(p["alt"])))
            t.append("")
    if x["tips"]:
        t += ["### Planning tips for %s" % x["venue"], ""]
        for lead, text in x["tips"]:
            t += [("**%s** " % lead if lead else "") + text, ""]
    if x["vendors"]:
        t += ["### The vendors", ""]
        for role, nm, u in x["vendors"]:
            t.append("- %s: %s%s" % (role, nm, " (%s)" % u if u else ""))
        t.append("")
    if x["closing"][1]:
        t += ["### %s" % (x["closing"][0] or "Getting married at %s?" % x["venue"]), "", x["closing"][1], ""]
    if x["faq"]:
        t += ["### %s: questions we get" % x["venue"], ""]
        for q, a in x["faq"]:
            t += ["**%s**" % q, "", a, ""]
    write_text(os.path.join(out, "post.md"), "\n".join(t))
    return ["page to look at: %s" % c["page"], "text to paste: %s" % os.path.join(out, "post.md")]


# ---------------------------------------------------------------- entry point

def main(argv):
    a = argv[1:]
    if len(a) == 3 and a[0] == "new":
        return cmd_new(a[1], a[2])
    if len(a) == 3 and a[0] == "photos":
        return cmd_photos(a[1], a[2])
    if len(a) == 3 and a[0] == "build":
        return cmd_build(a[1], a[2])
    if len(a) == 2 and a[0] == "status":
        return cmd_status(a[1])
    say(__doc__)
    sys.exit(0 if a and a[0] in ("-h", "--help", "help") else 1)


if __name__ == "__main__":
    main(sys.argv)
