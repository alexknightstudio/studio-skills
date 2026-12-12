#!/usr/bin/env python3
"""Site check for the Studio Website skill. Standard library only.

  check.py <folder> [--json]

Reads everything in <folder>/site and reports what must be fixed before launch and what should be looked at.
Exit code 1 when there is anything under "Must fix".
"""
import json
import os
import re
import sys
from html.parser import HTMLParser

BRACKET = re.compile(r"\[[A-Za-z][^\]\n\[]{2,}\]")
FILLER = re.compile(r"lorem ipsum|dolor sit amet|sed do eiusmod|ut enim ad minim|duis aute irure|excepteur sint|nisi ut aliquip", re.I)
LEFTOVERS = ("Studio Name", "yourdomain", "yourhandle")
RAW_EXT = (".psd", ".tif", ".tiff", ".dng", ".cr2", ".cr3", ".nef", ".arw", ".raf", ".orf", ".rw2", ".heic")
HEAVY_KB, TOO_HEAVY_KB = 900, 2500
PAIRS = [("--color-ink", "--color-paper", 4.5, "text on the main background"),
         ("--color-ink-soft", "--color-paper", 4.5, "secondary text on the main background"),
         ("--color-ink", "--color-paper-alt", 4.5, "text on the alternating sections"),
         ("--color-ink-soft", "--color-paper-alt", 4.5, "secondary text on the alternating sections"),
         ("--color-on-dark", "--color-dark", 4.5, "text on the dark bands"),
         ("--color-on-dark", "--color-dark-soft", 4.5, "text on the softer dark bands"),
         ("--color-ink-soft", "--color-paper-deep", 4.5, "text on the deepest light background"),
         ("--color-ink-faint", "--color-paper-alt", 4.5, "small captions on the alternating sections"),
         ("--color-ink-faint", "--color-paper-deep", 4.5, "small text on the deepest light background"),
         ("--color-on-band", "--color-band", 4.5, "text on the kind-words color band"),
         ("--color-on-band", "--color-band-alt", 4.5, "text on the menu and the closing color band"),
         ("--color-detail", "--color-dark", 4.5, "small italic notes on the dark bands"),
         ("--color-detail", "--color-band", 4.5, "small italic notes on the kind-words color band"),
         ("--color-detail", "--color-band-alt", 4.5, "small italic notes on the menu and the closing color band")]

# The Client Tracker skill can put one locked page in a site (admin/index.html). It is only an unlock
# screen, so it has no menu, footer or search description on purpose, and it is left out of the page checks.
LOCKED_MARK = 'name="generator" content="studio-crm locked page"'
# The Client Gallery skill puts private client galleries in a site (under g/). They are private by link,
# with no menu, footer or search description on purpose, and they are left out of the page checks too.
GALLERY_MARK = 'name="generator" content="studio-gallery private page"'


class Page(HTMLParser):
    def __init__(self):
        HTMLParser.__init__(self, convert_charrefs=True)
        self.title, self.desc, self.canonical = "", None, None
        self.h1 = 0
        self.links, self.images, self.forms = [], [], []
        self.text = []
        self._in = []
        self._form = None
        self.attr_text = []

    def handle_starttag(self, tag, attrs):
        a = dict((k, v or "") for k, v in attrs)
        self._in.append(tag)
        if tag == "meta" and a.get("name", "").lower() == "description":
            self.desc = a.get("content", "")
        if tag == "link" and a.get("rel", "").lower() == "canonical":
            self.canonical = a.get("href", "")
        if tag == "h1":
            self.h1 += 1
        for k in ("href", "src", "poster", "data-img-left", "data-img-right"):
            if a.get(k):
                self.links.append((tag, k, a[k]))
        if a.get("srcset"):
            for part in a["srcset"].split(","):
                u = part.strip().split(" ")[0]
                if u:
                    self.links.append((tag, "srcset", u))
        if tag == "img":
            self.images.append({"src": a.get("src", ""), "alt": a.get("alt"), "has_alt": "alt" in a})
        if tag == "form":
            self._form = {"name": a.get("name", ""), "netlify": "data-netlify" in a or "netlify" in a,
                          "honeypot": a.get("netlify-honeypot", ""), "fields": [], "unnamed": 0, "form_name": None}
            self.forms.append(self._form)
        if self._form is not None and tag in ("input", "select", "textarea"):
            if a.get("type") == "hidden" and a.get("name") == "form-name":
                self._form["form_name"] = a.get("value", "")
            elif a.get("type") not in ("submit", "button"):
                if a.get("name"):
                    self._form["fields"].append(a["name"])
                else:
                    self._form["unnamed"] += 1
        for k in ("alt", "content", "placeholder", "title", "aria-label", "value"):
            if a.get(k):
                self.attr_text.append(a[k])
        if tag in ("meta", "link", "img", "input", "br", "hr", "source"):
            self._in.pop()

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in ("meta", "link", "img", "input", "br", "hr", "source") and self._in and self._in[-1] == tag:
            self._in.pop()

    def handle_endtag(self, tag):
        if tag == "form":
            self._form = None
        if tag in self._in:
            while self._in and self._in.pop() != tag:
                pass

    def handle_data(self, data):
        cur = self._in[-1] if self._in else ""
        if cur == "title":
            self.title += data
        if cur in ("style",):
            return
        if cur == "script":
            self.text.append(("script", data))
            return
        self.text.append(("text", data))


def lum(hex_):
    c = hex_.lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    vals = []
    for i in (0, 2, 4):
        v = int(c[i:i + 2], 16) / 255.0
        vals.append(v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4)
    return 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2]


def ratio(a, b):
    la, lb = lum(a), lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def block(src, start_pat, end_pat):
    m = re.search(start_pat, src)
    if not m:
        return None
    e = re.search(end_pat, src[m.start():])
    if not e:
        return None
    return src[m.start():m.start() + e.end()]


def normalise(fragment):
    f = re.sub(r'(href|src)="(\.\./)+', r'\1="', fragment)
    f = re.sub(r'\s+aria-current="[^"]*"', "", f)
    f = re.sub(r'\sclass="([^"]*)"', lambda m: ' class="%s"' % " ".join(c for c in m.group(1).split() if c not in ("active", "current")), f)
    return re.sub(r"\s+", " ", f).strip()


def check(root):
    root = os.path.abspath(root)
    site = os.path.join(root, "site")
    must, should, notes = [], [], []
    if not os.path.isdir(site):
        return {"must": ["There is no 'site' folder here."], "should": [], "notes": [], "pages": 0}

    pages, all_files, locked, galleries = {}, [], [], []
    for folder, dirs, files in os.walk(site):
        dirs[:] = [d for d in dirs if d != "node_modules"]
        for fn in files:
            p = os.path.join(folder, fn)
            rel = os.path.relpath(p, site).replace(os.sep, "/")
            all_files.append(rel)
            if fn.endswith(".html"):
                with open(p, encoding="utf-8", errors="replace") as f:
                    src = f.read()
                if LOCKED_MARK in src:
                    locked.append(rel)
                    continue
                if GALLERY_MARK in src:
                    galleries.append(rel)
                    continue
                pg = Page()
                try:
                    pg.feed(src)
                except Exception as e:
                    must.append("%s: the page could not be read (%s)." % (rel, e))
                pages[rel] = (pg, src)
    existing = set(all_files)
    lower = dict((f.lower(), f) for f in all_files)

    # ---- things that must not be published
    for rel in all_files:
        low, base = rel.lower(), os.path.basename(rel)
        size_kb = os.path.getsize(os.path.join(site, rel)) / 1024.0
        if low.endswith(RAW_EXT):
            must.append("%s: this is an original or working file, not a web photo. Move it out of site/." % rel)
        elif low.endswith(".md") or base in ("profile.json", "photos.json", "state.json") or low.startswith((".studio/", "originals/")) or base == ".env":
            must.append("%s: working notes do not belong in site/. Everything in site/ is public once it is live." % rel)
        elif low.endswith((".jpg", ".jpeg", ".png", ".webp", ".gif")):
            if size_kb > TOO_HEAVY_KB:
                must.append("%s: %.1f MB. Far too heavy for a web page; resize it (photos.py prep)." % (rel, size_kb / 1024))
            elif size_kb > HEAVY_KB and not low.endswith("og-image.jpg"):
                should.append("%s: %d KB. Heavy; aim for under %d KB." % (rel, size_kb, HEAVY_KB))
        elif low.endswith(".pdf") and size_kb > 15000:
            should.append("%s: %.0f MB PDF. Compress it so couples on phones can open it." % (rel, size_kb / 1024))

    # ---- page by page
    titles, descs = {}, {}
    for rel in sorted(pages):
        pg, src = pages[rel]
        base_dir = os.path.dirname(rel)
        utility = os.path.basename(rel) in ("404.html", "thank-you.html", "guide-thank-you.html")

        visible = " ".join(t for kind, t in pg.text if kind == "text") + " " + " ".join(pg.attr_text) + " " + pg.title
        ld = " ".join(t for kind, t in pg.text if kind == "script" and "schema.org" in t)
        found = sorted(set(BRACKET.findall(visible)) | set(m for m in BRACKET.findall(ld) if not m.startswith('["')))
        if found:
            shown = ", ".join(found[:4]) + (" and %d more" % (len(found) - 4) if len(found) > 4 else "")
            must.append("%s: %d unfilled placeholder%s: %s" % (rel, len(found), "" if len(found) == 1 else "s", shown))
        if FILLER.search(visible):
            must.append("%s: filler text (lorem ipsum) still in place. Each piece stands in for a real review or message: "
                        "replace it word for word, with the couple's OK, or delete that block." % rel)
        for word in LEFTOVERS:
            n = src.count(word)
            if n:
                fix = {"Studio Name": "Add the studio name to the profile and apply it.",
                       "yourdomain": "Add the real domain to the profile and apply it (needed before launch, fine until then).",
                       "yourhandle": "Add the Instagram handle to the profile and apply it, or remove the Instagram links."}[word]
                must.append("%s: still says \"%s\" (%d time%s). %s" % (rel, word, n, "" if n == 1 else "s", fix))

        title = re.sub(r"\s+", " ", pg.title).strip()
        if not title:
            must.append("%s: no page title." % rel)
        else:
            titles.setdefault(title, []).append(rel)
            if len(title) > 68 and not utility:
                should.append("%s: the title is %d characters; Google cuts it off around 60." % (rel, len(title)))
        if pg.desc is None or not pg.desc.strip():
            (should if utility else must).append("%s: no search description." % rel)
        else:
            d = pg.desc.strip()
            descs.setdefault(d, []).append(rel)
            if not utility and (len(d) < 70 or len(d) > 170):
                should.append("%s: the search description is %d characters; aim for 120 to 160." % (rel, len(d)))
        if pg.h1 == 0:
            must.append("%s: no main heading (h1)." % rel)
        elif pg.h1 > 1:
            should.append("%s: %d main headings (h1); a page should have one." % (rel, pg.h1))
        if pg.canonical is None and not utility:
            should.append("%s: no canonical link (the page's official address)." % rel)

        for tag, attr, url in pg.links:
            u = url.strip()
            if not u or u.startswith(("http://", "https://", "mailto:", "tel:", "sms:", "data:", "#", "//", "javascript:")):
                if u == "#" and tag == "a":
                    should.append("%s: a link goes nowhere (href=\"#\")." % rel)
                continue
            path = u.split("#")[0].split("?")[0]
            if not path:
                continue
            target = os.path.normpath(os.path.join(base_dir, path)).replace(os.sep, "/") if not path.startswith("/") else path.lstrip("/")
            if target.endswith("/") or target in ("", "."):
                target = (target.rstrip("/") + "/index.html").lstrip("/")
            if "placeholders/" in target:
                continue                                    # reported once, below
            if target not in existing:
                if target + ".html" in existing:
                    continue                                # pretty URL, works on Netlify
                hint = " (the file is named %s: capital letters matter once the site is online)" % lower[target.lower()] if target.lower() in lower else ""
                must.append("%s: points to %s, which does not exist%s." % (rel, target, hint))

        n_ph = len(re.findall(r"placeholders/", src))
        if n_ph:
            must.append("%s: %d grey placeholder image%s still in use." % (rel, n_ph, "" if n_ph == 1 else "s"))
        no_alt = [im["src"] for im in pg.images if not im["has_alt"] and "placeholders/" not in im["src"]]
        if no_alt:
            must.append("%s: %d photo%s with no description (alt): %s" % (rel, len(no_alt), "" if len(no_alt) == 1 else "s", ", ".join(os.path.basename(s) for s in no_alt[:4])))
        empty_alt = [im["src"] for im in pg.images if im["has_alt"] and not (im["alt"] or "").strip() and "placeholders/" not in im["src"]]
        if len(empty_alt) > 2:
            should.append("%s: %d photos have an empty description. Fine for decoration only; real photos should be described." % (rel, len(empty_alt)))
        lazy_alt = [im["alt"] for im in pg.images if im["alt"] and re.match(r"\s*(image|photo|picture)\s+of\b", im["alt"], re.I)]
        if lazy_alt:
            should.append("%s: %d description%s start with \"photo of\"; just describe what is happening." % (rel, len(lazy_alt), "" if len(lazy_alt) == 1 else "s"))

        for fm in pg.forms:
            if not fm["netlify"]:
                continue
            label = "the '%s' form" % (fm["name"] or "unnamed")
            if not fm["name"]:
                must.append("%s: a form has no name, so Netlify can't collect it." % rel)
            if fm["form_name"] != fm["name"]:
                must.append("%s: %s is missing its hidden form-name field (or it doesn't match). Submissions would be lost." % (rel, label))
            if not fm["honeypot"] or fm["honeypot"] not in fm["fields"]:
                should.append("%s: %s has no spam trap (honeypot) field." % (rel, label))
            if fm["unnamed"]:
                must.append("%s: %s has %d field%s without a name; what people type there would not be sent." % (rel, label, fm["unnamed"], "" if fm["unnamed"] == 1 else "s"))
            if "budget" in " ".join(fm["fields"]).lower():
                should.append("%s: %s asks for a budget. It reads like a gate before you've talked; consider removing it." % (rel, label))
            if fm["name"] == "inquiry" and "email" not in fm["fields"]:
                must.append("%s: the inquiry form has no email field." % rel)
        if "—" in visible:
            should.append("%s: contains long dashes (—). Use commas, colons or full stops." % rel)

    for t, where in titles.items():
        if len(where) > 1:
            should.append("Same page title on %s. Each page needs its own." % ", ".join(where))
    for d, where in descs.items():
        real = [w for w in where if os.path.basename(w) not in ("404.html", "thank-you.html", "guide-thank-you.html")]
        if len(real) > 1:
            should.append("Same search description on %s. Each page needs its own." % ", ".join(real))

    # ---- header and footer the same everywhere
    rebuilt = False
    try:
        with open(os.path.join(root, ".studio", "state.json"), encoding="utf-8") as f:
            rebuilt = json.load(f).get("path") == "rebuild"
    except (OSError, ValueError):
        pass
    if rebuilt:
        menu_marks = (r"<header\b", r"</header>")
    elif any('<header class="site-header"' in pages[rel][1] for rel in pages):
        menu_marks = (r'<header class="site-header"', r"</header>")   # the top bar and its full-screen menu
    else:
        menu_marks = (r'<div class="menu"', r"</nav>")                # sites built with the earlier layout
    for label, start, end in (("menu", menu_marks[0], menu_marks[1]), ("footer", r"<footer", r"</footer>")):
        seen = {}
        for rel in pages:
            frag = block(pages[rel][1], start, end)
            if frag is None:
                if os.path.basename(rel) not in ("404.html",):
                    should.append("%s: no %s found." % (rel, label))
                continue
            seen.setdefault(normalise(frag), []).append(rel)
        if len(seen) > 1:
            groups = sorted(seen.values(), key=len, reverse=True)
            odd = [r for g in groups[1:] for r in g]
            should.append("The %s is not the same on every page. Different on: %s" % (label, ", ".join(sorted(odd)[:8])))

    # ---- brand contrast
    brand = os.path.join(site, "css", "brand.css")
    if os.path.exists(brand):
        with open(brand, encoding="utf-8") as f:
            css = re.sub(r"/\*.*?\*/", "", f.read(), flags=re.S)
        var = dict((m.group(1), m.group(2)) for m in re.finditer(r"(--[a-z-]+)\s*:\s*(#[0-9a-fA-F]{3,6})\b", css))
        for fg, bg, need, what in PAIRS:
            if fg in var and bg in var:
                r = ratio(var[fg], var[bg])
                if r < 3:
                    must.append("Brand colors: %s is too faint to read (%.1f to 1; needs %.1f)." % (what, r, need))
                elif r < need:
                    should.append("Brand colors: %s is a little faint (%.1f to 1; aim for %.1f)." % (what, r, need))
    else:
        must.append("css/brand.css is missing.")

    # ---- launch details
    if "images/og-image.jpg" not in existing:
        should.append("No share image yet (images/og-image.jpg): the picture shown when the site is texted or posted.")
    if "sitemap.xml" not in existing:
        should.append("No sitemap.xml yet. Add it at launch, once the domain is known.")
    if "robots.txt" in existing:
        with open(os.path.join(site, "robots.txt"), encoding="utf-8") as f:
            if not re.search(r"^\s*Sitemap:", f.read(), re.M):
                should.append("robots.txt has no Sitemap line yet. Add it at launch.")
    for rel in locked:
        notes.append("%s is the locked admin page from the Client Tracker. It is not checked here. Keep it out of the menu and the sitemap." % rel)
    if galleries:
        notes.append("%d private client gallery page(s) from the Client Gallery skill are not checked here. Keep them out of the menu and the sitemap." % len(galleries))
    stories = [r for r in pages if r.startswith("weddings/")]
    if "weddings/sample-wedding.html" in pages and len(stories) > 1:
        should.append("weddings/sample-wedding.html is still there. Delete it now that real stories exist.")
    if not rebuilt and len([s for s in stories if s != "weddings/sample-wedding.html"]) == 0:
        notes.append("No real wedding stories yet. Three to six is a good number for launch.")
    profile = os.path.join(root, ".studio", "profile.json")
    if os.path.exists(profile):
        try:
            with open(profile, encoding="utf-8") as f:
                prof = json.load(f)
            if prof.get("current_site") and "_redirects" not in existing:
                notes.append("There is an old site (%s) and no _redirects file yet. Old links need redirects before the domain moves." % prof["current_site"])
        except Exception:
            should.append(".studio/profile.json could not be read.")

    def dedupe(xs):
        out, seen = [], set()
        for x in xs:
            if x not in seen:
                seen.add(x)
                out.append(x)
        return out

    return {"must": dedupe(must), "should": dedupe(should), "notes": dedupe(notes), "pages": len(pages)}


def main(argv):
    args = [a for a in argv[1:] if not a.startswith("--")]
    if "--help" in argv or "-h" in argv:
        print(__doc__)
        return
    res = check(args[0] if args else ".")
    if "--json" in argv:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        print("Checked %d pages.\n" % res["pages"])
        for key, head in (("must", "MUST FIX before launch"), ("should", "SHOULD FIX, or decide it's fine"), ("notes", "NOTES")):
            if res[key]:
                print("%s (%d)" % (head, len(res[key])))
                for line in res[key]:
                    print("  - " + line)
                print("")
        if not res["must"] and not res["should"]:
            print("Nothing to fix. Now look at every page at phone and laptop size.")
        elif not res["must"]:
            print("Nothing that blocks launch.")
    sys.exit(1 if res["must"] else 0)


if __name__ == "__main__":
    main(sys.argv)
