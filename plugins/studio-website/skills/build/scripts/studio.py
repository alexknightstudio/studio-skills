#!/usr/bin/env python3
"""Project housekeeping for the Studio Website skill. Standard library only.

  studio.py init <folder> [--rebuild]  set up a new site (never overwrites). Default: the page template.
                                     --rebuild: a plain starter, for rebuilding the site they already have
  studio.py status <folder>          show which phases are done
  studio.py done <phase> [folder]    mark a phase done
  studio.py save "<message>" [folder]  save an undo point (git commit, or a backup copy)
  studio.py apply-profile <folder>   put the studio profile into every page
  studio.py contrast <text> <background>   check two colors are readable together
  studio.py credit <on|off> [folder] add or remove the small "Built with Unbound Studio skills" footer line on every page
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(os.path.dirname(HERE), "template")
PHASES = ["setup", "profile", "words", "brand", "photos", "pages", "stories", "check", "launch"]
PHOTO_FOLDERS = ["hero", "home", "about", "portfolio", "weddings"]
PROFILE = {
    "studio_name": "", "owner_names": [""], "city": "", "region": "", "areas_served": [], "shoots": ["weddings"],
    "email": "", "phone": "", "instagram": "", "other_links": [], "domain": "", "current_site": "",
    "style_words": [], "likes": "", "pricing_display": "on request", "featured_in": [], "voice_notes": "",
    "brand": {"palette": "", "display_font": "", "body_font": ""},
}


def say(*a):
    print(*a)


def fail(msg):
    print("Stopped: " + msg)
    sys.exit(1)


def read_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default
    except json.JSONDecodeError as e:
        fail("%s is not valid JSON (%s). Fix the file, then run this again." % (path, e))


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, path)


def has_git():
    return shutil.which("git") is not None


def git(root, *args):
    return subprocess.run(["git", "-C", root] + list(args), capture_output=True, text=True)


def in_git_repo(root):
    return has_git() and git(root, "rev-parse", "--is-inside-work-tree").returncode == 0


# ---------------------------------------------------------------- init

def cmd_init(root, rebuild=False):
    root = os.path.abspath(root)
    site = os.path.join(root, "site")
    if os.path.isdir(site) and os.listdir(site):
        fail("there is already a 'site' folder here with files in it. Nothing was changed.")
    loose = [f for f in os.listdir(root) if f.lower().endswith((".html", ".htm"))] if os.path.isdir(root) else []
    if loose:
        say("Note: this folder already has web pages in it (%s). They were left alone; the new site goes in 'site/'."
            % ", ".join(sorted(loose)[:5]))
    os.makedirs(root, exist_ok=True)
    shutil.copytree(os.path.join(TEMPLATE, "base" if rebuild else "site"), site, dirs_exist_ok=True)
    made = ["site/"]
    for src, dst in (("CLAUDE-rebuild.md" if rebuild else "CLAUDE.md", "CLAUDE.md"), ("netlify.toml", "netlify.toml"), ("gitignore", ".gitignore")):
        target = os.path.join(root, dst)
        if os.path.exists(target):
            say("Kept your existing %s." % dst)
            if dst == ".gitignore":
                with open(target, encoding="utf-8") as f:
                    have = f.read()
                with open(os.path.join(TEMPLATE, src), encoding="utf-8") as f:
                    need = [l for l in f.read().splitlines() if l and l not in have.splitlines()]
                if need:
                    with open(target, "a", encoding="utf-8") as f:
                        f.write(("" if have.endswith("\n") else "\n") + "\n".join(need) + "\n")
            continue
        shutil.copyfile(os.path.join(TEMPLATE, src), target)
        made.append(dst)
    for sub in PHOTO_FOLDERS:
        os.makedirs(os.path.join(root, "originals", sub), exist_ok=True)
    made.append("originals/")
    state_path = os.path.join(root, ".studio", "state.json")
    if not os.path.exists(state_path):
        write_json(state_path, {"version": 1, "skill": "studio-website", "path": "rebuild" if rebuild else "fresh",
                                "started": time.strftime("%Y-%m-%d"), "done": []})
    profile_path = os.path.join(root, ".studio", "profile.json")
    if not os.path.exists(profile_path):
        write_json(profile_path, PROFILE)
    made.append(".studio/")
    say("Set up: " + ", ".join(made))
    if has_git():
        if not in_git_repo(root):
            git(root, "init", "-q")
            git(root, "branch", "-M", "main")
        cmd_save(root, "Starting point: " + ("empty starter for the rebuild" if rebuild else "empty site template"), quiet=True)
        say("Undo points: on (git).")
    else:
        say("Undo points: git is not installed, so saves will be backup copies in .studio/backups/.")
    if rebuild:
        say("Next: read their current site with capture.py, then rebuild the home page first.")
    else:
        say("Next: start a preview of the 'site' folder and show them the empty layout.")


# ---------------------------------------------------------------- state

def cmd_status(root):
    state = read_json(os.path.join(root, ".studio", "state.json"))
    if state is None:
        say("No studio site has been started in this folder (.studio/state.json is missing).")
        return
    done = state.get("done", [])
    say("Path: %s" % ("rebuild of their current site (read references/rebuild.md)" if state.get("path") == "rebuild" else "fresh layout from the template"))
    for p in PHASES:
        say("  [%s] %s" % ("x" if p in done else " ", p))
    left = [p for p in PHASES if p not in done]
    say("Next phase: " + (left[0] if left else "none, the build is complete"))
    stories = state.get("stories", [])
    if stories:
        say("Wedding stories: " + ", ".join(stories))
    if state.get("credit") in ("on", "off"):
        say("Footer credit: %s (their choice; leave it as it is)." % state["credit"])
    elif "setup" not in done:
        say("Footer credit: not asked yet. Ask once during setup (see SKILL.md).")


def cmd_done(phase, root):
    if phase not in PHASES:
        fail("'%s' is not a phase. Phases: %s" % (phase, ", ".join(PHASES)))
    path = os.path.join(root, ".studio", "state.json")
    state = read_json(path)
    if state is None:
        fail("no .studio/state.json here. Run init first.")
    if phase not in state.setdefault("done", []):
        state["done"].append(phase)
    state["updated"] = time.strftime("%Y-%m-%d")
    write_json(path, state)
    left = [p for p in PHASES if p not in state["done"]]
    say("Marked '%s' done. Next: %s" % (phase, left[0] if left else "nothing, the build is complete"))


# ---------------------------------------------------------------- footer credit

CREDIT_LINE = '<p class="footer-credit">Built with <a href="https://unboundstudio.ai">Unbound Studio</a> skills</p>'
CREDIT_RE = re.compile(r'(?:[ \t]*<!-- CREDIT[^>]*-->[ \t]*\r?\n)?[ \t]*<p class="footer-credit">.*?</p>[ \t]*\r?\n?', re.S)


def cmd_credit(choice, root):
    """The credit is the photographer's choice. On: one line before </footer> on every page. Off: gone from every page."""
    if choice not in ("on", "off"):
        fail("say on or off:  credit on   or   credit off")
    root = os.path.abspath(root)
    site = os.path.join(root, "site")
    if not os.path.isdir(site):
        fail("there is no 'site' folder here.")
    changed = 0
    for folder, dirs, files in os.walk(site):
        dirs[:] = [d for d in dirs if d not in ("admin", "g")]   # the locked admin page and private client galleries are not site pages
        for name in sorted(files):
            if not name.lower().endswith((".html", ".htm")):
                continue
            path = os.path.join(folder, name)
            with open(path, encoding="utf-8") as fh:
                html = fh.read()
            new = CREDIT_RE.sub("", html)
            if choice == "on":
                at = new.rfind("</footer>")
                if at == -1:
                    continue
                line_start = new.rfind("\n", 0, at) + 1
                indent = new[line_start:at] if not new[line_start:at].strip() else ""
                new = new[:line_start] + indent + "  " + CREDIT_LINE + "\n" + new[line_start:]
            if new != html:
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(new)
                changed += 1
    state_path = os.path.join(root, ".studio", "state.json")
    state = read_json(state_path)
    if state is not None:
        state["credit"] = choice
        state["updated"] = time.strftime("%Y-%m-%d")
        write_json(state_path, state)
    if choice == "on":
        say("Footer credit: on. %d page(s) changed. It reads: Built with Unbound Studio skills." % changed)
    else:
        say("Footer credit: off. Removed from %d page(s). Do not add it back unless they ask." % changed)


# ---------------------------------------------------------------- save

def cmd_save(root, message, quiet=False):
    root = os.path.abspath(root)
    if in_git_repo(root):
        git(root, "add", "-A")
        if git(root, "diff", "--cached", "--quiet").returncode == 0:
            if not quiet:
                say("Nothing has changed since the last save.")
            return
        args = []
        if not git(root, "config", "user.email").stdout.strip():
            args = ["-c", "user.name=Studio Website", "-c", "user.email=studio@localhost"]
        r = subprocess.run(["git", "-C", root] + args + ["commit", "-q", "-m", message], capture_output=True, text=True)
        if r.returncode != 0:
            fail("could not save an undo point: " + (r.stderr.strip() or r.stdout.strip()))
        if not quiet:
            say("Saved: " + message)
        return
    site = os.path.join(root, "site")
    if not os.path.isdir(site):
        fail("no 'site' folder to back up.")
    backups = os.path.join(root, ".studio", "backups")
    dest = os.path.join(backups, time.strftime("%Y-%m-%d-%H%M%S"))
    shutil.copytree(site, dest, ignore=shutil.ignore_patterns("images"))
    with open(os.path.join(dest, "SAVED.txt"), "w", encoding="utf-8") as f:
        f.write(message + "\n")
    old = sorted(d for d in os.listdir(backups) if os.path.isdir(os.path.join(backups, d)))
    for d in old[:-12]:
        shutil.rmtree(os.path.join(backups, d), ignore_errors=True)
    if not quiet:
        say("Saved a backup copy (pages and styles, not photos): " + os.path.relpath(dest, root))


# ---------------------------------------------------------------- apply-profile

LD_BLOCK = re.compile(r'(<script type="application/ld\+json">)(.*?)(</script>)', re.S)


def cmd_apply_profile(root):
    root = os.path.abspath(root)
    p = read_json(os.path.join(root, ".studio", "profile.json"))
    if p is None:
        fail("no .studio/profile.json here.")
    site = os.path.join(root, "site")
    name = (p.get("studio_name") or "").strip()
    city = (p.get("city") or "").strip()
    region = (p.get("region") or "").strip()
    email = (p.get("email") or "").strip()
    insta = (p.get("instagram") or "").strip().lstrip("@").rstrip("/").split("/")[-1]
    domain = re.sub(r"^https?://", "", (p.get("domain") or "").strip()).strip("/")
    owners = [o.strip() for o in p.get("owner_names") or [] if o and o.strip()]
    owner = " and ".join(owners)
    areas = [a.strip() for a in p.get("areas_served") or [] if a and a.strip()] or [x for x in (city, region) if x]

    # (placeholder, value) pairs; the same list is used with HTML escaping in pages and JSON escaping in search data
    pairs = []
    if city and region:
        pairs.append(("[City, State]", "%s, %s" % (city, region)))
    if city:
        pairs.append(("[City]", city))
    if region:
        pairs.append(("[Region]", region))
    if email:
        pairs.append(("hello@yourdomain.com", email))
    if domain:
        pairs.append(("https://www.yourdomain.com", "https://" + domain))
        pairs.append(("www.yourdomain.com", domain))
    if insta:
        pairs.append(("yourhandle", insta))
    if owner:
        pairs.append(("[Your name]", owner))
    if name:
        pairs.append(("Studio Name", name))

    # sites built with the earlier layout carry a small initials mark in the corner; the current layout has none, so this is a no-op there
    skip = ("the", "and", "of", "by", "photography", "photo", "photos", "photographer", "studio", "studios",
            "films", "film", "weddings", "wedding", "co", "company", "llc", "inc")
    words = [w for w in re.findall(r"[A-Za-z0-9']+", name) if w.lower().strip("'") not in skip]
    initials = "".join(w[0] for w in words[:2]).upper()

    def esc_html(v):
        return v.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")

    def esc_json(v):
        return json.dumps(v, ensure_ascii=False)[1:-1].replace("</", "<\\/")

    changed, total = 0, 0
    for folder, _, files in os.walk(site):
        for fn in files:
            if not fn.endswith((".html", ".txt", ".xml")):
                continue
            path = os.path.join(folder, fn)
            with open(path, encoding="utf-8") as f:
                src = f.read()
            count = [0]

            def swap(text, esc):
                for old, new in pairs:
                    n = text.count(old)
                    if n:
                        text = text.replace(old, esc(new))
                        count[0] += n
                return text

            def ld(m):
                body = m.group(2)
                if areas and '"areaServed"' in body:
                    new_body = re.sub(r'"areaServed":\s*\[(?:\s*"[^"]*"\s*,?)*\s*\]',
                                      lambda _m: '"areaServed": ' + json.dumps(areas, ensure_ascii=False), body)
                    if new_body != body:
                        count[0] += 1
                        body = new_body
                return m.group(1) + swap(body, esc_json) + m.group(3)

            out, pos = [], 0
            for m in LD_BLOCK.finditer(src):
                out.append(swap(src[pos:m.start()], esc_html))
                out.append(ld(m))
                pos = m.end()
            out.append(swap(src[pos:], esc_html))
            new = "".join(out)
            if initials and fn.endswith(".html"):
                marked = new.replace('<span class="monogram">SN</span>', '<span class="monogram">%s</span>' % initials)
                if marked != new:
                    count[0] += 1
                    new = marked
            if new != src:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(new)
                changed += 1
                total += count[0]
    say("Profile applied: %d replacements in %d files." % (total, changed))
    missing = [k for k, v in (("studio_name", name), ("city", city), ("region", region), ("email", email),
                              ("instagram", insta), ("domain", domain), ("owner_names", owner)) if not v]
    if missing:
        say("Still empty in the profile (their placeholders were left in the pages): " + ", ".join(missing))


# ---------------------------------------------------------------- contrast

def parse_color(c):
    c = c.strip().lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    if not re.fullmatch(r"[0-9a-fA-F]{6}", c):
        return None
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def luminance(rgb):
    def ch(v):
        v = v / 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(v) for v in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(a, b):
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def cmd_contrast(fg, bg):
    a, b = parse_color(fg), parse_color(bg)
    if a is None or b is None:
        fail("give two hex colors, like  contrast \"#1F1E1C\" \"#FFFFFF\"")
    r = contrast_ratio(a, b)
    if r >= 4.5:
        verdict = "PASS: readable at any size"
    elif r >= 3:
        verdict = "PARTLY: fine for large titles and buttons, too faint for paragraphs"
    else:
        verdict = "FAIL: too faint to read"
    say("%s on %s  ->  %.1f to 1  %s" % (fg, bg, r, verdict))
    sys.exit(0 if r >= 4.5 else 2)


# ---------------------------------------------------------------- main

def main(argv):
    if len(argv) < 2 or argv[1] in ("-h", "--help", "help"):
        say(__doc__)
        return
    cmd, rest = argv[1], argv[2:]
    if cmd == "init":
        rebuild = "--rebuild" in rest
        rest = [r for r in rest if r != "--rebuild"]
        cmd_init(rest[0] if rest else ".", rebuild)
    elif cmd == "status":
        cmd_status(rest[0] if rest else ".")
    elif cmd == "done":
        if not rest:
            fail("say which phase: " + ", ".join(PHASES))
        cmd_done(rest[0], rest[1] if len(rest) > 1 else ".")
    elif cmd == "save":
        if not rest:
            fail('give a short message, like  save "Home page approved"')
        cmd_save(rest[1] if len(rest) > 1 else ".", rest[0])
    elif cmd == "apply-profile":
        cmd_apply_profile(rest[0] if rest else ".")
    elif cmd == "credit":
        if not rest:
            fail("say on or off:  credit on   or   credit off")
        cmd_credit(rest[0], rest[1] if len(rest) > 1 else ".")
    elif cmd == "contrast":
        if len(rest) != 2:
            fail("give two hex colors: text first, background second")
        cmd_contrast(rest[0], rest[1])
    else:
        fail("unknown command '%s'. Run with --help." % cmd)


if __name__ == "__main__":
    main(sys.argv)
