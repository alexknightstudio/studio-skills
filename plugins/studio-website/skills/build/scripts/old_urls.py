#!/usr/bin/env python3
"""List the pages of an existing website from its sitemap, so every old link can be redirected.
Standard library only.

  old_urls.py https://their-current-site.com [--out .studio/old-urls.txt]

Prints one path per line (most important first: shortest paths, then alphabetical).
Only reads public pages: robots.txt and the sitemap files it points to.
"""
import gzip
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

UA = "Mozilla/5.0 (compatible; studio-website-skill; sitemap reader)"
MAX_SITEMAPS, MAX_URLS = 40, 5000
SKIP = re.compile(r"\.(jpe?g|png|gif|webp|svg|pdf|css|js|xml|ico|mp4|mov)$", re.I)


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=20) as r:
        data = r.read(8 * 1024 * 1024)
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    return data.decode("utf-8", errors="replace")


def main(argv):
    args = [a for a in argv[1:] if not a.startswith("--")]
    if not args or "--help" in argv or "-h" in argv:
        print(__doc__)
        return 0
    out = None
    if "--out" in argv:
        i = argv.index("--out")
        if i + 1 >= len(argv):
            print("Stopped: --out needs a file name.")
            return 1
        out = argv[i + 1]
        args = [a for a in args if a != out]
    site = args[0].strip()
    if not re.match(r"^https?://", site):
        site = "https://" + site
    parts = urllib.parse.urlsplit(site)
    root = "%s://%s" % (parts.scheme, parts.netloc)
    host = parts.netloc.lower().replace("www.", "")

    queue, notes = [], []
    try:
        robots = fetch(root + "/robots.txt")
        queue += [m.strip() for m in re.findall(r"(?im)^\s*sitemap:\s*(\S+)", robots)]
    except Exception as e:
        notes.append("robots.txt could not be read (%s)" % type(e).__name__)
    for guess in ("/sitemap.xml", "/sitemap_index.xml", "/wp-sitemap.xml"):
        if root + guess not in queue:
            queue.append(root + guess)

    seen, pages = set(), set()
    while queue and len(seen) < MAX_SITEMAPS and len(pages) < MAX_URLS:
        sm = queue.pop(0)
        if sm in seen:
            continue
        seen.add(sm)
        try:
            xml = fetch(sm)
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 429):
                notes.append("%s refused the request (%d)" % (sm, e.code))
            continue
        except Exception:
            continue
        locs = [re.sub(r"<!\[CDATA\[|\]\]>", "", l).strip().replace("&amp;", "&")
                for l in re.findall(r"<loc>\s*(.*?)\s*</loc>", xml, re.S)]
        if "<sitemapindex" in xml:
            queue += [l for l in locs if l not in seen]
            continue
        for l in locs:
            u = urllib.parse.urlsplit(l)
            if u.netloc.lower().replace("www.", "") != host:
                continue
            path = u.path or "/"
            if SKIP.search(path):
                continue
            pages.add(path)

    ordered = sorted(pages, key=lambda p: (p.count("/") if p != "/" else 0, p))
    if not ordered:
        print("No sitemap pages found for %s." % root)
        for n in notes:
            print("  " + n)
        print("Ask them for the page list from their old site's dashboard, or to paste the main menu links and blog post addresses.")
        return 2
    text = "\n".join(ordered) + "\n"
    if out:
        with open(out, "w", encoding="utf-8") as f:
            f.write(text)
        print("Found %d pages on %s. Saved to %s." % (len(ordered), root, out))
        tops = {}
        for p in ordered:
            seg = "/" + p.strip("/").split("/")[0] if p != "/" else "/"
            tops[seg] = tops.get(seg, 0) + 1
        for seg, n in sorted(tops.items(), key=lambda kv: -kv[1])[:15]:
            print("  %-40s %d" % (seg, n))
    else:
        sys.stdout.write(text)
        print("\n%d pages." % len(ordered), file=sys.stderr)
    if len(pages) >= MAX_URLS:
        print("Stopped at %d pages; the site has more." % MAX_URLS, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
