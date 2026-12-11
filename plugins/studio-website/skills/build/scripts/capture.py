#!/usr/bin/env python3
"""Read a photographer's current website so it can be rebuilt as plain files. Standard library only.

  capture.py site <folder> <https://their-site.com> [--max 12] [--only /about /contact]
        reads the main pages; saves each page's words, headings, photos list and code under .studio/capture/,
        and writes .studio/capture/summary.md: the platform, the menu, the fonts and the colors
  capture.py images <folder> <page-name> [--max 40]
        downloads that page's photos (their own, at the largest size offered) as stand-ins until fresh exports arrive

Only reads public pages, a few at a time, and nothing behind a login. The saved code is for reading measurements
from (colors, fonts, spacing), never for copying into the new site.
"""
import gzip
import html
import html.parser
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15 studio-website-skill"
SKIP_EXT = re.compile(r"\.(jpe?g|png|gif|webp|svg|pdf|css|js|xml|ico|mp4|mov|zip)(\?|$)", re.I)
POSTY = re.compile(r"/(blog|journal|stories|weddings|posts?|news|category|tag|tags|author|20\d\d)/[^/]+", re.I)
PLATFORMS = (("Squarespace", r"squarespace(-cdn)?\.com|static1\.squarespace"), ("Showit", r"showit\.(co|com)|static\.showit"),
             ("Wix", r"wixstatic\.com|parastorage\.com"), ("WordPress", r"/wp-content/|/wp-includes/"),
             ("Pixieset", r"pixieset\.com|pixiesetcdn"), ("Webflow", r"webflow\.(com|io)|website-files\.com"),
             ("Format", r"format\.com|formatcdn"), ("Shopify", r"cdn\.shopify\.com"), ("Pic-Time", r"pic-time\.com"))
GENERIC = {"serif", "sans-serif", "monospace", "cursive", "system-ui", "inherit", "initial", "unset", "ui-sans-serif",
           "ui-serif", "-apple-system", "blinkmacsystemfont", "fantasy", "emoji", "math"}


def say(*a):
    print(*a)


def fail(msg):
    print("Stopped: " + msg)
    sys.exit(1)


def fetch(url, limit=6 * 1024 * 1024, binary=False):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*", "Accept-Language": "en"})
    with urllib.request.urlopen(req, timeout=25) as r:
        data = r.read(limit)
        final = r.geturl()
        ctype = r.headers.get("Content-Type", "")
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    if binary:
        return data, final, ctype
    return data.decode("utf-8", errors="replace"), final, ctype


def page_name(path):
    s = re.sub(r"[^a-z0-9]+", "-", urllib.parse.unquote(path).lower()).strip("-")
    return s or "home"


# ---------------------------------------------------------------- reading one page

class Reader(html.parser.HTMLParser):
    BLOCK = {"p", "div", "section", "article", "li", "br", "tr", "blockquote", "figcaption", "header", "footer", "main", "form"}
    SKIP = {"script", "style", "noscript", "svg", "template", "iframe"}

    def __init__(self, base):
        super().__init__(convert_charrefs=True)
        self.base, self.skip, self.zone, self.heading = base, 0, [], None
        self.lines, self.cur = [], []
        self.title, self.in_title, self.meta = "", False, {}
        self.images, self.links, self.styles, self.inline_css, self.in_style = [], [], [], [], False
        self.fields, self.videos = [], []
        self.a_href, self.a_text = None, []

    def flush(self):
        t = re.sub(r"\s+", " ", "".join(self.cur)).strip()
        self.cur = []
        if t:
            self.lines.append(("#" * int(self.heading[1]) + " " if self.heading else "") + t)

    def handle_starttag(self, tag, attrs):
        a = dict((k, v or "") for k, v in attrs)
        if tag == "style":
            self.in_style = True
        if tag in self.SKIP:
            self.skip += 1
            if tag == "iframe" and a.get("src"):
                self.videos.append(urllib.parse.urljoin(self.base, a["src"]))
            return
        if tag == "title":
            self.in_title = True
        elif tag == "meta":
            key = (a.get("name") or a.get("property") or "").lower()
            if key in ("description", "og:image", "og:title", "og:site_name", "generator", "theme-color"):
                self.meta[key] = a.get("content", "")
        elif tag == "link":
            rel = a.get("rel", "").lower()
            if "stylesheet" in rel and a.get("href"):
                self.styles.append(urllib.parse.urljoin(self.base, a["href"]))
            elif "icon" in rel and a.get("href"):
                self.meta.setdefault("icon", urllib.parse.urljoin(self.base, a["href"]))
        elif tag in ("nav", "header", "footer"):
            self.flush()
            self.zone.append(tag)
        elif tag in ("h1", "h2", "h3", "h4"):
            self.flush()
            self.heading = tag
        elif tag in self.BLOCK:
            self.flush()
        elif tag == "a":
            self.a_href, self.a_text = a.get("href", ""), []
        elif tag == "img":
            cands = []
            for key in ("srcset", "data-srcset"):
                for part in a.get(key, "").split(","):
                    bits = part.strip().split()
                    if bits:
                        w = int(re.sub(r"\D", "", bits[1]) or 0) if len(bits) > 1 else 0
                        cands.append((w, bits[0]))
            src = a.get("data-src") or a.get("data-image") or a.get("src") or ""
            if cands:
                src = max(cands)[1]
            if src and not src.startswith("data:"):
                self.images.append({"src": urllib.parse.urljoin(self.base, src), "alt": a.get("alt", "").strip(),
                                    "zone": self.zone[-1] if self.zone else "page"})
        elif tag in ("input", "select", "textarea"):
            kind = a.get("type", tag)
            if kind not in ("hidden", "submit", "button"):
                self.fields.append("%s (%s)%s" % (a.get("name") or a.get("placeholder") or a.get("aria-label") or "?", kind,
                                                 ", required" if "required" in a else ""))
        elif tag in ("video", "source") and a.get("src"):
            self.videos.append(urllib.parse.urljoin(self.base, a["src"]))
        if a.get("style"):
            self.inline_css.append(a["style"])

    def handle_endtag(self, tag):
        if tag == "style":
            self.in_style = False
        if tag in self.SKIP:
            self.skip = max(0, self.skip - 1)
            return
        if tag == "title":
            self.in_title = False
        elif tag in ("nav", "header", "footer"):
            self.flush()
            if self.zone and self.zone[-1] == tag:
                self.zone.pop()
        elif tag in ("h1", "h2", "h3", "h4"):
            self.flush()
            self.heading = None
        elif tag in self.BLOCK:
            self.flush()
        elif tag == "a" and self.a_href is not None:
            text = re.sub(r"\s+", " ", "".join(self.a_text)).strip()
            if text and self.a_href and not self.a_href.startswith(("#", "javascript:")):
                self.links.append({"text": text[:60], "href": urllib.parse.urljoin(self.base, self.a_href),
                                   "zone": self.zone[-1] if self.zone else "page"})
            self.a_href = None

    def handle_data(self, data):
        if self.in_style:
            self.inline_css.append(data)
            return
        if self.skip:
            return
        if self.in_title:
            self.title += data
            return
        self.cur.append(data)
        if self.a_href is not None:
            self.a_text.append(data)


def tally(counter, key, n=1):
    counter[key] = counter.get(key, 0) + n


def read_css(css, fonts, text_colors, back_colors, faces, sizes):
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    for m in re.finditer(r"@font-face\s*{([^}]*)}", css, re.S):
        fam = re.search(r"font-family\s*:\s*([^;]+)", m.group(1))
        srcs = re.findall(r"url\(\s*['\"]?([^'\")]+)", m.group(1))
        if fam:
            name = fam.group(1).strip().strip("'\"")
            host = urllib.parse.urlparse(srcs[0]).netloc if srcs and "//" in srcs[0] else "the site itself"
            faces.setdefault(name, host)
    for m in re.finditer(r"font-family\s*:\s*([^;}{!]+)", css):
        first = m.group(1).split(",")[0].strip().strip("'\"")
        if first and first.lower() not in GENERIC and not first.startswith("var("):
            tally(fonts, first)
    for m in re.finditer(r"(?<![-\w])(background(?:-color)?|color|border(?:-[a-z]+)*-color)\s*:\s*([^;}{]+)", css):
        target = back_colors if m.group(1).startswith("background") else text_colors
        for c in re.findall(r"#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\)", m.group(2)):
            c = c.lower().replace(" ", "")
            if re.fullmatch(r"#([0-9a-f])([0-9a-f])([0-9a-f])", c):
                c = "#" + "".join(ch * 2 for ch in c[1:])
            tally(target, c)
    for m in re.finditer(r"font-size\s*:\s*([\d.]+(?:px|rem|em))", css):
        tally(sizes, m.group(1))


def top(counter, n):
    return sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))[:n]


# ---------------------------------------------------------------- finding the pages

def site_pages(root_url, limit):
    """Main pages of the site, shortest addresses first. Blog posts and stories are counted, not read."""
    origin = "%s://%s" % urllib.parse.urlparse(root_url)[:2]
    found, posts, queue, seen = [], [], [], set()
    try:
        robots, _, _ = fetch(origin + "/robots.txt", 200000)
        queue = re.findall(r"(?im)^\s*sitemap:\s*(\S+)", robots)
    except Exception:
        pass
    queue = queue or [origin + "/sitemap.xml"]
    while queue and len(seen) < 25:
        sm = queue.pop(0)
        if sm in seen:
            continue
        seen.add(sm)
        try:
            xml, _, _ = fetch(sm)
        except Exception:
            continue
        locs = [html.unescape(x.strip()) for x in re.findall(r"<loc>\s*(.*?)\s*</loc>", xml, re.S)]
        if "<sitemapindex" in xml:
            queue += locs
            continue
        for u in locs:
            p = urllib.parse.urlparse(u)
            if SKIP_EXT.search(p.path) or p.netloc.replace("www.", "") != urllib.parse.urlparse(origin).netloc.replace("www.", ""):
                continue
            path = p.path or "/"
            (posts if POSTY.search(path) else found).append(path)
    found = sorted(set(found), key=lambda p: (p.strip("/").count("/"), len(p), p))
    return origin, found[:limit], sorted(set(posts)), len(found)


# ---------------------------------------------------------------- commands

def cmd_site(folder, url, limit, only):
    if not re.match(r"https?://", url):
        url = "https://" + url
    folder = os.path.abspath(folder)
    out = os.path.join(folder, ".studio", "capture")
    os.makedirs(out, exist_ok=True)
    origin, paths, posts, total = site_pages(url, limit)
    from_menu = False
    if only:
        paths = [p if p.startswith("/") else "/" + p for p in only]
    elif "/" not in paths:
        paths = ["/"] + paths[:limit - 1]
    if not only and total == 0:
        from_menu = True   # no sitemap: start at the home page and follow its menu
        paths = ["/"]
    fonts, text_colors, back_colors, faces, sizes = {}, {}, {}, {}, {}
    css_seen, pages, platform_hits, menu, footer_links, blocked = {}, [], {}, [], [], []
    i = 0
    while i < len(paths) and i < limit:
        path = paths[i]
        i += 1
        try:
            src, final, ctype = fetch(urllib.parse.urljoin(origin, path))
        except urllib.error.HTTPError as e:
            blocked.append("%s (the site answered %d)" % (path, e.code))
            continue
        except Exception as e:
            blocked.append("%s (%s)" % (path, str(e)[:80]))
            continue
        if "html" not in ctype and "<html" not in src[:2000].lower():
            continue
        r = Reader(final)
        try:
            r.feed(src)
            r.flush()
        except Exception:
            pass
        name = page_name(path)
        d = os.path.join(out, name)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "page.html"), "w", encoding="utf-8") as f:
            f.write(src)
        words = sum(len(l.split()) for l in r.lines)
        with open(os.path.join(d, "text.md"), "w", encoding="utf-8") as f:
            f.write("<!-- %s  as read on %s. Word for word; do not tidy this file. -->\n\n%s\n" % (final, time.strftime("%Y-%m-%d"), "\n\n".join(r.lines)))
        imgs, dedup = [], set()
        for im in r.images:
            if im["src"] not in dedup:
                dedup.add(im["src"])
                imgs.append(im)
        with open(os.path.join(d, "images.json"), "w", encoding="utf-8") as f:
            json.dump(imgs, f, indent=1)
        for label, pat in PLATFORMS:
            if re.search(pat, src, re.I):
                tally(platform_hits, label)
        if r.meta.get("generator"):
            tally(platform_hits, r.meta["generator"].split()[0].strip(","), 3)
        for sheet in r.styles[:10]:
            if sheet not in css_seen:
                try:
                    css_seen[sheet], _, _ = fetch(sheet, 3 * 1024 * 1024)
                    time.sleep(0.3)
                except Exception:
                    css_seen[sheet] = ""
                read_css(css_seen[sheet], fonts, text_colors, back_colors, faces, sizes)
        read_css("\n".join(x if "{" in x else "x{%s}" % x for x in r.inline_css), fonts, text_colors, back_colors, faces, sizes)
        for g in re.findall(r"fonts\.googleapis\.com/css2?\?([^\"'\s>]+)", src):
            for fam in re.findall(r"family=([^&:]+)", html.unescape(g)):
                faces.setdefault(urllib.parse.unquote_plus(fam), "fonts.googleapis.com")
        if re.search(r"use\.typekit\.net|p\.typekit\.net", src):
            faces.setdefault("(an Adobe Fonts kit)", "use.typekit.net")
        if not menu:
            seen_links = set()
            for l in r.links:
                key = (l["text"].lower(), l["href"].rstrip("/"))
                if l["zone"] in ("nav", "header", "footer") and key not in seen_links:
                    seen_links.add(key)
                    (footer_links if l["zone"] == "footer" else menu).append(l)
            if not only and not from_menu:   # read the pages in the menu before anything else
                host = urllib.parse.urlparse(origin).netloc.replace("www.", "")
                first = []
                for l in menu:
                    q = urllib.parse.urlparse(l["href"])
                    qp = q.path or "/"
                    if q.netloc.replace("www.", "") == host and qp not in first and qp != path and not SKIP_EXT.search(qp) and not POSTY.search(qp):
                        first.append(qp)
                paths = paths[:i] + first + [x for x in paths[i:] if x not in first]
        if from_menu and path == "/":
            for l in menu or r.links:
                p = urllib.parse.urlparse(l["href"])
                if p.netloc.replace("www.", "") == urllib.parse.urlparse(origin).netloc.replace("www.", "") and not SKIP_EXT.search(p.path):
                    pp = p.path or "/"
                    if pp not in paths and not POSTY.search(pp):
                        paths.append(pp)
        heads = [l for l in r.lines if l.startswith("#")]
        pages.append({"path": path, "name": name, "title": r.title.strip(), "description": r.meta.get("description", ""),
                      "words": words, "images": len(imgs), "headings": heads[:14], "fields": r.fields, "videos": r.videos[:5]})
        time.sleep(0.6)
    if not pages:
        fail("I could not read any page of %s. %s Ask them to open each page and paste the text, and send screenshots." % (
            origin, ("The site said: " + "; ".join(blocked[:3]) + ".") if blocked else ""))

    platform = top(platform_hits, 1)[0][0] if platform_hits else "not recognized"
    L = ["# The current site: %s" % origin, "", "Read on %s. Platform: **%s**." % (time.strftime("%Y-%m-%d"), platform), ""]
    thin = [p for p in pages if p["words"] < 40]
    if thin:
        L += ["**%d of %d pages came back almost empty** (%s). This site draws its pages in the browser, so the saved text is incomplete. "
              "Open those pages in a browser tool and read them there, or ask for the text pasted and screenshots." % (
                  len(thin), len(pages), ", ".join(p["path"] for p in thin[:6])), ""]
    L += ["## Pages read (%d)" % len(pages), ""]
    for p in pages:
        L.append("### %s  → `.studio/capture/%s/`" % (p["path"], p["name"]))
        L.append("- Title: %s" % (p["title"] or "(none)"))
        L.append("- Search description: %s" % (p["description"] or "(none)"))
        L.append("- %d words, %d photos%s" % (p["words"], p["images"], ", video or embed: " + ", ".join(p["videos"][:2]) if p["videos"] else ""))
        if p["fields"]:
            L.append("- Form questions: " + "; ".join(p["fields"][:14]))
        if p["headings"]:
            L.append("- Headings, in order: " + " | ".join(h.lstrip("# ") for h in p["headings"]))
        L.append("")
    if total > len(pages) and not only:
        L += ["%d more pages are in the sitemap and were not read. Read one with:  capture.py site <folder> %s --only /its-address" % (total - len(pages), origin), ""]
    if posts:
        L += ["## Blog posts and stories: %d found, none read yet" % len(posts), "",
              "First few: " + ", ".join(posts[:8]), "", "Full list: `.studio/capture/posts.txt`", ""]
        with open(os.path.join(out, "posts.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(posts) + "\n")
    if menu:
        L += ["## Menu", ""] + ["- %s → %s" % (l["text"], urllib.parse.urlparse(l["href"]).path or l["href"]) for l in menu[:20]] + [""]
    if footer_links:
        L += ["## Footer links", ""] + ["- %s → %s" % (l["text"], l["href"]) for l in footer_links[:14]] + [""]
    L += ["## Fonts named in the site's styles", ""]
    if fonts or faces:
        for name, n in top(fonts, 10):
            L.append("- %s (used %d times)%s" % (name, n, ", loaded from %s" % faces[name] if name in faces else ""))
        extra = [k for k in faces if k not in fonts]
        if extra:
            L.append("- Also loaded: " + ", ".join("%s (%s)" % (k, faces[k]) for k in extra[:10]))
        L += ["", "A font loaded from fonts.googleapis.com is free to use. One from use.typekit.net is an Adobe Fonts kit and needs their own Adobe plan. "
              "One loaded from the site or its platform is licensed to that platform or bought by them: ask before using it, and never download the font file from the old site."]
    else:
        L.append("None found in the code that could be read. Read them from the page in a browser tool, or ask.")
    L += ["", "## Colors", "", "Backgrounds, most used first: " + (", ".join("%s (%d)" % kv for kv in top(back_colors, 10)) or "none found"),
          "", "Text and lines, most used first: " + (", ".join("%s (%d)" % kv for kv in top(text_colors, 10)) or "none found"),
          "", "Type sizes, most used first: " + (", ".join("%s (%d)" % kv for kv in top(sizes, 12)) or "none found"),
          "", "Platform code names hundreds of colors and fonts it never shows. Treat these lists as candidates and confirm each against what is on screen.", ""]
    if blocked:
        L += ["## Could not be read", ""] + ["- " + b for b in blocked] + [""]
    with open(os.path.join(out, "summary.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    say("Read %d page(s) of %s. Platform: %s." % (len(pages), origin, platform))
    for p in pages:
        say("  %-28s %5d words  %3d photos  %s" % (p["path"][:28], p["words"], p["images"], "(almost empty: drawn in the browser)" if p["words"] < 40 else ""))
    if posts:
        say("Blog posts and stories found but not read: %d (list in .studio/capture/posts.txt)" % len(posts))
    if blocked:
        say("Could not be read: " + "; ".join(blocked[:4]))
    say("Summary: %s" % os.path.join(out, "summary.md"))


def cmd_images(folder, name, limit):
    d = os.path.join(os.path.abspath(folder), ".studio", "capture", name)
    try:
        with open(os.path.join(d, "images.json"), encoding="utf-8") as f:
            imgs = json.load(f)
    except FileNotFoundError:
        fail("no captured page called '%s'. Page names are the folders in .studio/capture/." % name)
    dest = os.path.join(d, "images")
    os.makedirs(dest, exist_ok=True)
    got, skipped, log = 0, 0, []
    for k, im in enumerate(imgs):
        if got >= limit:
            break
        url = im["src"]
        if "squarespace-cdn.com" in url or "static1.squarespace.com" in url:
            url = re.sub(r"[?&]format=\w+", "", url) + ("&" if "?" in url else "?") + "format=2500w"
        try:
            data, final, ctype = fetch(url, 25 * 1024 * 1024, binary=True)
        except Exception:
            skipped += 1
            continue
        ext = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/gif": ".gif"}.get(ctype.split(";")[0].strip())
        if not ext or len(data) < 12000:   # icons, spacers and tracking pixels
            skipped += 1
            continue
        fn = "%02d%s" % (k + 1, ext)
        with open(os.path.join(dest, fn), "wb") as f:
            f.write(data)
        log.append({"file": fn, "from": im["src"], "alt": im.get("alt", ""), "zone": im.get("zone", "page")})
        got += 1
        time.sleep(0.3)
    with open(os.path.join(dest, "index.json"), "w", encoding="utf-8") as f:
        json.dump(log, f, indent=1)
    say("Saved %d photo(s) from '%s' to %s (%d skipped: icons, tiny files or blocked)." % (got, name, dest, skipped))
    say("These are stand-ins from the old site and are often too small. Fresh exports replace them in the photos step.")


def main(argv):
    a = argv[1:]

    def opt(flag, default):
        if flag in a:
            i = a.index(flag)
            vals = []
            while i + 1 < len(a) and not a[i + 1].startswith("--"):
                vals.append(a.pop(i + 1))
            a.pop(i)
            return vals
        return default
    only = opt("--only", [])
    mx = opt("--max", [])
    if len(a) == 3 and a[0] == "site":
        return cmd_site(a[1], a[2], int(mx[0]) if mx else 12, only)
    if len(a) == 3 and a[0] == "images":
        return cmd_images(a[1], a[2], int(mx[0]) if mx else 40)
    say(__doc__)
    sys.exit(0 if a and a[0] in ("-h", "--help", "help") else 1)


if __name__ == "__main__":
    main(sys.argv)
