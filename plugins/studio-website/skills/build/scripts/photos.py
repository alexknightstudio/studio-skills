#!/usr/bin/env python3
"""Photo prep for the Studio Website skill. Standard library only; resizing uses whichever of
Pillow, macOS `sips` or ImageMagick is on the computer.

  photos.py prep <folder> [--only <subfolder>]   web-size copies + small previews for everything in originals/
  photos.py todo <folder> [--only <subfolder>]   list photos that still need a name or a description
  photos.py names <folder>                       rename web copies to the names in .studio/photos.json
  photos.py share <folder> <image>               make site/images/og-image.jpg (1200 x 630) from one photo

Originals are only ever read. Web copies are JPEG, sRGB where possible, with camera and location data removed.
"""
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys

IMAGE_EXT = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".heic", ".heif", ".webp")
HERO_EDGE, WEB_EDGE, PREVIEW_EDGE = 2400, 1600, 1000
QUALITY, PREVIEW_QUALITY = 80, 60
SRGB = "/System/Library/ColorSync/Profiles/sRGB Profile.icc"


def say(*a):
    print(*a)


def fail(msg):
    print("Stopped: " + msg)
    sys.exit(1)


def slug(text):
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s or "photo"


def posix(path):
    return path.replace(os.sep, "/")


# ---------------------------------------------------------------- backends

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


def jpeg_orientation(path):
    """EXIF orientation (1-8) of a JPEG, or 1 when there is none."""
    try:
        with open(path, "rb") as f:
            data = f.read(256 * 1024)
    except OSError:
        return 1
    i = 2
    while i + 4 <= len(data) and data[i] == 0xFF:
        marker, size = data[i + 1], struct.unpack(">H", data[i + 2:i + 4])[0]
        if marker == 0xE1 and data[i + 4:i + 10] == b"Exif\x00\x00":
            t = data[i + 10:i + 2 + size]
            if len(t) < 8:
                return 1
            e = "<" if t[:2] == b"II" else ">"
            off = struct.unpack(e + "I", t[4:8])[0]
            if off + 2 > len(t):
                return 1
            n = struct.unpack(e + "H", t[off:off + 2])[0]
            for k in range(n):
                p = off + 2 + k * 12
                if p + 12 > len(t):
                    break
                tag, typ = struct.unpack(e + "HH", t[p:p + 4])
                if tag == 0x0112 and typ == 3:
                    v = struct.unpack(e + "H", t[p + 8:p + 10])[0]
                    return v if 1 <= v <= 8 else 1
            return 1
        if marker == 0xDA:
            break
        i += 2 + size
    return 1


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
        if marker == 0xDA:                      # start of image data: keep the rest untouched
            break
        size = struct.unpack(">H", data[i + 2:i + 4])[0]
        if marker not in (0xE1, 0xED, 0xFE):    # APP1 (EXIF/XMP), APP13 (IPTC), COM
            out.append(data[i:i + 2 + size])
        i += 2 + size
    out.append(data[i:])
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(b"".join(out))
    os.replace(tmp, path)


def size_of(path, be):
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


def resize(src, dst, edge, quality, be):
    """Write a JPEG copy of src at dst, long edge at most `edge`, upright, without metadata."""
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
        cmd = ["sips", "-s", "format", "jpeg", "-s", "formatOptions", str(quality)]
        if os.path.exists(SRGB):
            cmd += ["-m", SRGB]
        run(cmd + ["-Z", str(edge), src, "--out", dst])
        turn = {3: "180", 6: "90", 8: "270"}.get(jpeg_orientation(dst))
        if turn and not sips_turns(dst):
            run(["sips", "-r", turn, dst])
        strip_jpeg(dst)
        return
    run(["magick", src + "[0]", "-auto-orient", "-colorspace", "sRGB", "-resize", "%dx%d>" % (edge, edge),
         "-strip", "-quality", str(quality), dst])


# ---------------------------------------------------------------- manifest

def manifest_path(root):
    return os.path.join(root, ".studio", "photos.json")


def load(root):
    try:
        with open(manifest_path(root), encoding="utf-8") as f:
            m = json.load(f)
    except FileNotFoundError:
        m = {"version": 1, "photos": []}
    except json.JSONDecodeError as e:
        fail(".studio/photos.json is not valid JSON (%s). Fix it and run this again." % e)
    m.setdefault("photos", [])
    return m


def save(root, m):
    m["photos"].sort(key=lambda p: p["original"])
    os.makedirs(os.path.dirname(manifest_path(root)), exist_ok=True)
    tmp = manifest_path(root) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(m, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, manifest_path(root))


def shape(w, h):
    r = w / float(h)
    return "horizontal" if r > 1.12 else "vertical" if r < 0.89 else "square"


# ---------------------------------------------------------------- prep

def project(root):
    """The project folder, or stop with a plain message when this is not one."""
    root = os.path.abspath(root)
    if not os.path.isdir(os.path.join(root, ".studio")):
        fail("'%s' is not a studio site folder (no .studio folder in it). Give the project folder, usually '.'  "
             "To work on one photo folder use:  --only home" % root)
    return root


def cmd_prep(root, only=None):
    root = project(root)
    src_root = os.path.join(root, "originals")
    if not os.path.isdir(src_root):
        fail("there is no 'originals' folder here. Photos go in originals/hero, originals/portfolio and so on.")
    be = backend()
    if be is None:
        fail("this computer has no tool I can resize photos with. Easiest fix: export from Lightroom at 2400px (hero) "
             "and 1600px (everything else), quality 80, straight into site/images/. Or install Pillow: python3 -m pip install Pillow")
    m = load(root)
    known = dict((p["original"], p) for p in m["photos"])
    found, made, small, failed = 0, 0, [], []
    for folder, dirs, files in os.walk(src_root):
        dirs.sort()
        rel_dir = os.path.relpath(folder, src_root)
        if rel_dir == ".":
            loose = [f for f in files if f.lower().endswith(IMAGE_EXT)]
            if loose:
                say("Note: %d photo(s) sit directly in originals/ and were skipped. Put them in a subfolder (hero, home, about, portfolio, weddings/<couple-venue>)." % len(loose))
            continue
        top = posix(rel_dir).split("/")[0]
        if only and posix(rel_dir) != only.strip("/") and not posix(rel_dir).startswith(only.strip("/") + "/"):
            continue
        web_dir = "/".join(slug(part) for part in posix(rel_dir).split("/"))
        edge = HERO_EDGE if top == "hero" else WEB_EDGE
        for fn in sorted(files):
            if fn.startswith(".") or not fn.lower().endswith(IMAGE_EXT):
                continue
            found += 1
            src = os.path.join(folder, fn)
            key = posix(os.path.join("originals", rel_dir, fn))
            mtime = int(os.path.getmtime(src))
            old = known.get(key)
            if old and old.get("mtime") == mtime and os.path.exists(os.path.join(root, old["web"])) \
                    and os.path.exists(os.path.join(root, old["preview"])):
                continue
            if old:
                web_rel = old["web"]
            else:
                base, n = slug(os.path.splitext(fn)[0]), 1
                taken = set(p["web"] for p in m["photos"])
                web_rel = "site/images/%s/%s.jpg" % (web_dir, base)
                while web_rel in taken or (os.path.exists(os.path.join(root, web_rel)) and not old):
                    n += 1
                    web_rel = "site/images/%s/%s-%d.jpg" % (web_dir, base, n)
            prev_rel = ".studio/previews/%s/%s" % (web_dir, os.path.basename(web_rel))
            try:
                sw, sh = size_of(src, be)
                resize(src, os.path.join(root, web_rel), min(edge, max(sw, sh)), QUALITY, be)
                resize(os.path.join(root, web_rel), os.path.join(root, prev_rel), PREVIEW_EDGE, PREVIEW_QUALITY, be)
                w, h = size_of(os.path.join(root, web_rel), be)
            except Exception as e:  # one bad file must not stop the batch
                failed.append("%s (%s)" % (key, str(e)[:120]))
                continue
            entry = old or {"original": key, "name": "", "alt": ""}
            entry.update({"web": web_rel, "preview": prev_rel, "width": w, "height": h, "shape": shape(w, h),
                          "kb": int(round(os.path.getsize(os.path.join(root, web_rel)) / 1024.0)),
                          "source_long_edge": max(sw, sh), "mtime": mtime})
            if not old:
                m["photos"].append(entry)
                known[key] = entry
            made += 1
            if max(sw, sh) < edge * 0.9:
                small.append("%s (%dpx on the long edge; the layout wants %dpx)" % (key, max(sw, sh), edge))
    gone = [p for p in m["photos"] if not os.path.exists(os.path.join(root, p["original"]))]
    save(root, m)
    say("Photos in originals/: %d. New or changed and prepared now: %d. Resized with: %s." % (found, made, be))
    by = {}
    for p in m["photos"]:
        d = posix(os.path.dirname(p["web"])).replace("site/images/", "")
        s = by.setdefault(d, {"horizontal": 0, "vertical": 0, "square": 0})
        s[p["shape"]] += 1
    for d in sorted(by):
        s = by[d]
        say("  %-34s %3d horizontal  %3d vertical  %3d square" % (d, s["horizontal"], s["vertical"], s["square"]))
    if small:
        say("\nSmaller than the layout wants. Kept at their own size, never enlarged; they may look soft where shown large (ask for a bigger export):")
        for s in small[:25]:
            say("  " + s)
        if len(small) > 25:
            say("  ...and %d more" % (len(small) - 25))
    if failed:
        say("\nCould not be read (skipped):")
        for s in failed:
            say("  " + s)
    if gone:
        say("\n%d photos are listed in .studio/photos.json but their originals are gone. Their web copies were kept." % len(gone))
    todo = [p for p in m["photos"] if not p.get("name") or not p.get("alt")]
    if todo:
        say("\n%d photos still need a name and a description. Run: photos.py todo <folder>" % len(todo))


# ---------------------------------------------------------------- todo / names

def cmd_todo(root, only=None):
    m = load(project(root))
    todo = [p for p in m["photos"] if not p.get("name") or not p.get("alt")]
    if only:
        want = "originals/" + only.strip("/") + "/"
        todo = [p for p in todo if p["original"].startswith(want)]
    if not todo:
        say("Every photo has a name and a description.")
        return
    cur = None
    for p in todo:
        d = os.path.dirname(p["preview"])
        if d != cur:
            cur = d
            say("\n" + d + "/")
        say("  %-44s %-10s needs: %s" % (os.path.basename(p["preview"]), p["shape"],
                                         " + ".join(x for x in ("name" if not p.get("name") else "", "alt" if not p.get("alt") else "") if x)))
    say("\n%d to do. Open each preview, then fill in \"name\" and \"alt\" for it in .studio/photos.json." % len(todo))


def cmd_names(root):
    root = project(root)
    m = load(root)
    taken = set(p["web"] for p in m["photos"])
    renamed, moves, problems = 0, [], []
    for p in m["photos"]:
        want = slug(p.get("name") or "")
        if not p.get("name"):
            continue
        if want != p["name"]:
            p["name"] = want
        folder = posix(os.path.dirname(p["web"]))
        cur = os.path.splitext(os.path.basename(p["web"]))[0]
        if cur == want or re.fullmatch(re.escape(want) + r"-\d+", cur):
            continue
        new, n = "%s/%s.jpg" % (folder, want), 1
        while new in taken or os.path.exists(os.path.join(root, new)):
            n += 1
            new = "%s/%s-%d.jpg" % (folder, want, n)
        old = p["web"]
        if not os.path.exists(os.path.join(root, old)):
            problems.append("missing web copy for %s (run prep again)" % p["original"])
            continue
        os.replace(os.path.join(root, old), os.path.join(root, new))
        new_prev = "%s/%s" % (posix(os.path.dirname(p["preview"])), os.path.basename(new))
        if os.path.exists(os.path.join(root, p["preview"])):
            os.replace(os.path.join(root, p["preview"]), os.path.join(root, new_prev))
        taken.discard(old)
        taken.add(new)
        moves.append((old[len("site/"):], new[len("site/"):]))
        p["web"], p["preview"] = new, new_prev
        renamed += 1
    save(root, m)
    fixed = 0
    if moves:                                   # keep any page that already uses a photo pointing at it
        for folder, _, files in os.walk(os.path.join(root, "site")):
            for fn in files:
                if not fn.endswith((".html", ".css", ".xml")):
                    continue
                path = os.path.join(folder, fn)
                with open(path, encoding="utf-8") as f:
                    src = f.read()
                new = src
                for a, b in moves:
                    new = new.replace(a, b)
                if new != src:
                    with open(path, "w", encoding="utf-8") as f:
                        f.write(new)
                    fixed += 1
    say("Renamed %d photos." % renamed + (" Updated %d page(s) that used them." % fixed if fixed else ""))
    no_name = [p for p in m["photos"] if not p.get("name")]
    no_alt = [p for p in m["photos"] if not (p.get("alt") or "").strip()]
    weak = [p for p in m["photos"] if re.match(r"\s*(image|photo|picture|photograph)\s+of\b", p.get("alt") or "", re.I)
            or "[" in (p.get("alt") or "") or len(p.get("alt") or "") > 180]
    if no_name:
        say("%d photos have no name yet." % len(no_name))
    if no_alt:
        say("%d photos have no description yet." % len(no_alt))
    for p in weak[:15]:
        say("Rewrite this description (no \"photo of\", no brackets, under 180 characters): %s" % p["web"])
    for s in problems:
        say("Problem: " + s)
    if not (no_name or no_alt or weak or problems):
        say("Every photo has a name and a description.")


# ---------------------------------------------------------------- share image

def cmd_share(root, image):
    root = project(root)
    src = image if os.path.isabs(image) else os.path.join(root, image)
    if not os.path.exists(src):
        fail("can't find " + image)
    be = backend()
    if be is None:
        fail("no resize tool on this computer. Export a 1200 x 630 JPEG to site/images/og-image.jpg instead.")
    dst = os.path.join(root, "site", "images", "og-image.jpg")
    W, H = 1200, 630
    if be == "pillow":
        from PIL import Image, ImageOps
        with Image.open(src) as im:
            im = ImageOps.exif_transpose(im).convert("RGB")
            ImageOps.fit(im, (W, H), Image.LANCZOS, centering=(0.5, 0.4)).save(dst, "JPEG", quality=82, optimize=True)
    elif be == "sips":
        upright = dst + ".upright.jpg"
        resize(src, upright, 4000, 92, be)
        src = upright
        w, h = size_of(src, be)
        k = max(W / float(w), H / float(h))
        nw, nh = int(math.ceil(w * k)), int(math.ceil(h * k))
        run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "82", "-z", str(nh), str(nw), src, "--out", dst])
        run(["sips", "-c", str(H), str(W), dst])
        strip_jpeg(dst)
        os.remove(upright)
    else:
        run(["magick", src + "[0]", "-auto-orient", "-resize", "%dx%d^" % (W, H), "-gravity", "center", "-extent", "%dx%d" % (W, H),
             "-strip", "-quality", "82", dst])
    w, h = size_of(dst, be)
    say("Made site/images/og-image.jpg (%d x %d, %d KB). This is the picture people see when the site is shared." % (w, h, os.path.getsize(dst) // 1024))
    if w < W:
        say("Note: that photo is narrower than 1200px, so the share image may look soft. A wider photo would be better.")


def main(argv):
    if len(argv) < 2 or argv[1] in ("-h", "--help", "help"):
        say(__doc__)
        return
    cmd, rest = argv[1], argv[2:]
    only = None
    if "--only" in rest:
        i = rest.index("--only")
        if i + 1 >= len(rest):
            fail("--only needs a subfolder, like  --only weddings/maya-jon-the-foundry")
        only = re.sub(r"^originals/", "", rest[i + 1])
        rest = rest[:i] + rest[i + 2:]
    if cmd == "prep":
        cmd_prep(rest[0] if rest else ".", only)
    elif cmd == "todo":
        cmd_todo(rest[0] if rest else ".", only)
    elif cmd == "names":
        cmd_names(rest[0] if rest else ".")
    elif cmd == "share":
        if len(rest) != 2:
            fail("usage: photos.py share <folder> <image>")
        cmd_share(rest[0], rest[1])
    else:
        fail("unknown command '%s'. Run with --help." % cmd)


if __name__ == "__main__":
    main(sys.argv)
