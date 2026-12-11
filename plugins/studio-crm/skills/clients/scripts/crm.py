#!/usr/bin/env python3
"""Client tracker for the Studio CRM skill. Standard library only. Everything it writes stays in one
private folder on this computer. It sends nothing to anyone and it never sends email.

  crm.py init <folder> ["Studio name"]            make the tracker folder (never inside a website folder)
  crm.py set <folder> <key> <value> [...]         change a setting: studio_name, sign_off, currency,
                                                  reply_within_days, follow_up_days (like 3,7), cold_after_days,
                                                  shoot_heads_up_days, balance_heads_up_days,
                                                  balance_due_days_before, review_after_days
  crm.py package <folder> "<name>" <price>        add or change a package and its starting price
  crm.py add <folder> --name "..." [fields]       a new inquiry
  crm.py update <folder> <client> [fields]        correct or fill in fields on a client
  crm.py sent <folder> <client> ["what"]          they wrote to the client today (reply, follow-up, proposal)
  crm.py heard <folder> <client> ["what"]         the client wrote back; it is the photographer's turn
  crm.py stage <folder> <client> <stage>          move along: inquiry replied call proposal booked shot
                                                  delivered reviewed lost   [--call "YYYY-MM-DD HH:MM"] [--reason "..."]
  crm.py note <folder> <client> "<text>"          add a dated note
  crm.py money <folder> <client> [--package "..."] [--price N] [--paid N] [--note "..."] [--due DATE]
  crm.py due <folder>                             who is waiting on you today, and what is coming up
  crm.py show <folder> <client>                   everything on one client
  crm.py find <folder> "<text>"                   search names, emails, venues and notes
  crm.py remove <folder> <client>                 delete one client for good (a mistake, or they asked)
  crm.py list <folder> [stage]                    one line per client
  crm.py import <folder> <file.csv>               bring in a form export or another system's export
  crm.py export <folder> [file.csv]               write every client to one CSV
  crm.py dashboard <folder>                       write dashboard.html, one page to look at
  crm.py status <folder>                          settings and counts

Fields for add and update: --name --partner --email --phone --type --date --venue --city --guests
--budget --source --message --received. Dates are YYYY-MM-DD; other common formats are read too.
<client> is the client's id, or any part of a name or email that matches exactly one client.
"""
import argparse
import csv
import datetime
import html
import json
import os
import re
import sys

STAGES = ["inquiry", "replied", "call", "proposal", "booked", "shot", "delivered", "reviewed", "lost"]
OPEN = ("inquiry", "replied", "call", "proposal")
FIELDS = ["name", "partner", "email", "phone", "type", "date", "venue", "city", "guests", "budget",
          "source", "message", "received"]
DEFAULTS = {
    "studio_name": "",
    "sign_off": "",
    "currency": "$",
    "reply_within_days": 1,
    "follow_up_days": [3, 7],
    "cold_after_days": 14,
    "shoot_heads_up_days": 14,
    "balance_heads_up_days": 14,
    "balance_due_days_before": 30,
    "review_after_days": 14,
    "packages": [],
}
NUMBER_KEYS = ("reply_within_days", "cold_after_days", "shoot_heads_up_days", "balance_heads_up_days",
               "balance_due_days_before", "review_after_days")
MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september",
          "october", "november", "december"]
TODAY = datetime.date.today()


def say(*a):
    print(*a)


def fail(msg):
    print("Stopped: " + msg)
    sys.exit(1)


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")


def read_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default
    except (ValueError, OSError) as e:
        fail("could not read %s (%s). Nothing was changed." % (path, e))


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, path)


def write_text(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


# ---------------------------------------------------------------- dates and money

def parse_date(text):
    """Return YYYY-MM-DD for the common ways a date is written, or None."""
    s = str(text or "").strip()
    if not s:
        return None
    m = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})", s)
    if m:
        y, mo, d = (int(x) for x in m.groups())
    else:
        m = re.match(r"^(\d{1,2})[/.](\d{1,2})[/.](\d{2,4})", s)
        if m:
            mo, d, y = (int(x) for x in m.groups())
            if mo > 12 >= d:
                mo, d = d, mo
            if y < 100:
                y += 2000
        else:
            low = s.lower().replace(",", " ")
            words = re.findall(r"[a-z]+|\d+", low)
            mo = next((i + 1 for w in words for i, name in enumerate(MONTHS) if len(w) >= 3 and name.startswith(w)), None)
            nums = [int(w) for w in words if w.isdigit()]
            years = [n for n in nums if n > 1900]
            days = [n for n in nums if 1 <= n <= 31]
            if not (mo and years and days):
                return None
            y, d = years[0], days[0]
    try:
        return datetime.date(y, mo, d).isoformat()
    except ValueError:
        return None


def as_date(iso):
    try:
        return datetime.date.fromisoformat(str(iso)[:10])
    except (ValueError, TypeError):
        return None


def days_since(iso):
    d = as_date(iso)
    return (TODAY - d).days if d else None


def days_until(iso):
    d = as_date(iso)
    return (d - TODAY).days if d else None


def nice(iso):
    d = as_date(iso)
    if not d:
        return "no date"
    return "%s %d, %d" % (MONTHS[d.month - 1][:3].capitalize(), d.day, d.year)


def nice_call(text):
    """'2027-03-02 17:30' -> 'Mar 2, 2027 at 5:30 pm'."""
    day = nice(text)
    m = re.search(r"(\d{1,2}):(\d{2})\s*$", str(text or ""))
    if not m:
        return day
    hour, minute = int(m.group(1)), m.group(2)
    return "%s at %d:%s %s" % (day, hour % 12 or 12, minute, "am" if hour < 12 else "pm")


def ago(n):
    if n is None:
        return ""
    if n == 0:
        return "today"
    if n == 1:
        return "yesterday"
    return "%d days ago" % n


def ahead(n):
    if n == 0:
        return "today"
    if n == 1:
        return "tomorrow"
    if n < 0:
        return ago(-n)
    return "in %d days" % n


def number(text):
    s = re.sub(r"[^0-9.]", "", str(text))
    if not s:
        fail("'%s' is not an amount. Give a plain number, like 4000." % text)
    v = float(s)
    return int(v) if v == int(v) else v


def cash(settings, amount):
    return "%s%s" % (settings.get("currency", "$"), format(amount, ",.0f" if amount == int(amount) else ",.2f"))


# ---------------------------------------------------------------- the folder

def paths(root):
    return {
        "settings": os.path.join(root, ".studio", "crm.json"),
        "clients": os.path.join(root, "clients"),
        "dashboard": os.path.join(root, "dashboard.html"),
    }


def is_site_folder(root):
    """True when this folder, or one above it, is a website project. Client data never goes there."""
    here = os.path.abspath(root)
    if os.path.isdir(os.path.join(here, "site")):
        return True
    for _ in range(5):
        if os.path.isfile(os.path.join(here, ".studio", "state.json")):
            return True
        up = os.path.dirname(here)
        if up == here:
            break
        here = up
    return False


def settings_of(root):
    s = read_json(paths(root)["settings"])
    if s is None:
        fail("no client tracker in this folder yet. Run: crm.py init <folder>")
    out = dict(DEFAULTS)
    out.update(s)
    return out


def load_all(root):
    folder = paths(root)["clients"]
    out = []
    if os.path.isdir(folder):
        for name in sorted(os.listdir(folder)):
            if name.endswith(".json"):
                c = read_json(os.path.join(folder, name))
                if isinstance(c, dict) and c.get("id"):
                    out.append(c)
    return out


def save(root, c):
    c["updated"] = TODAY.isoformat()
    write_json(os.path.join(paths(root)["clients"], c["id"] + ".json"), c)


def first(name):
    return str(name or "").strip().split(" ")[0] if str(name or "").strip() else ""


def label(c):
    a, b = first(c.get("name")), first(c.get("partner"))
    if a and b:
        return "%s and %s" % (a, b)
    return c.get("name") or c.get("email") or c["id"]


def find_client(root, query):
    everyone = load_all(root)
    q = str(query).strip().lower()
    for c in everyone:
        if c["id"] == q:
            return c
    def words(c):
        return re.findall(r"[a-z0-9']+", ("%s %s" % (c.get("name", ""), c.get("partner", ""))).lower())

    tiers = [
        lambda c: q in (str(c.get("name", "")).lower(), str(c.get("email", "")).lower(), label(c).lower()),
        lambda c: q in words(c),
        lambda c: any(w.startswith(q) for w in words(c)) or c["id"].startswith(q),
        lambda c: q in c["id"] or q in str(c.get("name", "")).lower() or q in str(c.get("partner", "")).lower()
        or q in str(c.get("email", "")).lower(),
    ]
    for test in tiers if q else []:
        hits = [c for c in everyone if test(c)]
        if len(hits) == 1:
            return hits[0]
        if hits:
            fail("'%s' matches more than one client. Use the id: %s" % (query, ", ".join(c["id"] for c in hits)))
    fail("no client matches '%s'. Try: crm.py find <folder> \"%s\"" % (query, query))


def log(c, what):
    c.setdefault("history", []).append({"date": TODAY.isoformat(), "what": what})


def new_id(root, name, partner):
    base = slug("%s %s" % (name, first(partner))) or "client"
    taken = {c["id"] for c in load_all(root)}
    out, n = base, 2
    while out in taken:
        out, n = "%s-%d" % (base, n), n + 1
    return out


def balance(c):
    m = c.get("money") or {}
    return (m.get("price") or 0) - sum(p.get("amount", 0) for p in m.get("payments", []))


def clashes(everyone, c):
    if not c.get("date"):
        return []
    return [o for o in everyone if o["id"] != c["id"] and o.get("date") == c["date"] and o.get("stage") != "lost"]


# ---------------------------------------------------------------- commands

OWNER_README = """YOUR CLIENT TRACKER

This folder holds your clients. It is private: it stays on this computer, nothing in it is sent
anywhere, and it must never be copied into a website folder or uploaded with your site.

  clients/         one file per client. Claude keeps these up to date; you do not need to open them.
  dashboard.html   open this in your browser to see everyone at a glance.
  .studio/         your settings (packages, how fast you follow up).

To use it, open this folder in Claude and say things like:
  "Who's waiting on me?"
  "Add this inquiry" and paste the email
  "Draft a reply to Maya"
  "Maya and Jon booked. They paid the retainer."
  "Show me the dashboard"

Back this folder up the way you back up your photos. If you lose it, the tracker is gone.
"""


def cmd_init(root, studio=None):
    if is_site_folder(root):
        fail("this is a website folder, or sits inside one. Client data must never be kept with a site that "
             "gets published. Make a separate folder beside the website folder, for example ../studio-clients, "
             "and run init there.")
    p = paths(root)
    fresh = not os.path.isfile(p["settings"])
    s = dict(DEFAULTS)
    s.update(read_json(p["settings"], {}) or {})
    if studio:
        s["studio_name"] = studio
    os.makedirs(p["clients"], exist_ok=True)
    write_json(p["settings"], s)
    ignore = os.path.join(root, ".gitignore")
    if not os.path.exists(ignore):
        write_text(ignore, "# Private client data. Nothing in this folder should ever be committed or uploaded.\n*\n")
    readme = os.path.join(root, "README.txt")
    if not os.path.exists(readme):
        write_text(readme, OWNER_README)
    say("%s the client tracker in %s" % ("Made" if fresh else "Kept", os.path.abspath(root)))
    say("Clients go in clients/, settings in .studio/crm.json. This folder is private and stays on this computer.")
    if not s["packages"]:
        say("No packages saved yet. Add each one with: crm.py package <folder> \"<name>\" <starting price>")


def cmd_set(root, pairs):
    if not pairs or len(pairs) % 2:
        fail("give settings as pairs: <key> <value> [<key> <value> ...]")
    s = settings_of(root)
    for key, value in zip(pairs[::2], pairs[1::2]):
        if key in NUMBER_KEYS:
            s[key] = int(number(value))
        elif key == "follow_up_days":
            days = [int(x) for x in re.findall(r"\d+", value)]
            if not days:
                fail("follow_up_days needs numbers, like 3,7")
            s[key] = sorted(days)
        elif key in ("studio_name", "sign_off", "currency"):
            s[key] = value
        else:
            fail("'%s' is not a setting. See: crm.py status <folder>" % key)
        say("%s = %s" % (key, s[key]))
    write_json(paths(root)["settings"], s)


def cmd_package(root, name, price):
    s = settings_of(root)
    amount = number(price)
    for p in s["packages"]:
        if p["name"].lower() == name.lower():
            p["price"] = amount
            break
    else:
        s["packages"].append({"name": name, "price": amount})
    write_json(paths(root)["settings"], s)
    say("Packages: " + "; ".join("%s from %s" % (p["name"], cash(s, p["price"])) for p in s["packages"]))


def apply_fields(c, given):
    notes = []
    for k in FIELDS:
        v = given.get(k)
        if v is None:
            continue
        v = str(v).strip()
        if k in ("date", "received"):
            iso = parse_date(v)
            if v and not iso:
                notes.append("could not read the %s '%s'; left as it was" % (k, v))
                continue
            c[k] = iso or ""
        elif k == "guests":
            digits = re.sub(r"[^0-9]", "", v)
            c[k] = int(digits) if digits else ""
        elif k == "email":
            c[k] = v.lower()
        else:
            c[k] = v
    return notes


def blank(cid):
    c = {"id": cid}
    for k in FIELDS:
        c[k] = ""
    c.update({"type": "wedding", "stage": "inquiry", "ball": "you", "ball_since": "", "follow_ups": 0,
              "last_contact": "", "call": "",
              "money": {"package": "", "price": 0, "payments": [], "balance_due": ""},
              "stage_dates": {}, "notes": [], "history": [], "created": TODAY.isoformat()})
    return c


def cmd_add(root, given):
    settings_of(root)
    if not (given.get("name") or "").strip():
        fail("an inquiry needs at least --name")
    everyone = load_all(root)
    email = (given.get("email") or "").strip().lower()
    for o in everyone:
        if email and o.get("email") == email:
            fail("%s is already here as %s (stage: %s). Use update, note or heard instead."
                 % (email, o["id"], o.get("stage")))
    c = blank(new_id(root, given["name"], given.get("partner") or ""))
    problems = apply_fields(c, given)
    if not c["received"]:
        c["received"] = TODAY.isoformat()
    c["ball_since"] = c["received"]
    c["stage_dates"]["inquiry"] = c["received"]
    log(c, "Inquiry added")
    save(root, c)
    say("Added %s (id: %s). Stage: inquiry, received %s." % (label(c), c["id"], nice(c["received"])))
    if c["date"]:
        same = clashes(everyone, c)
        if same:
            say("Same date as: " + "; ".join("%s (%s)" % (label(o), o["stage"]) for o in same))
        else:
            say("%s is open: no other client has that date." % nice(c["date"]))
    else:
        say("No date yet.")
    for p in problems:
        say("Note: " + p)


def cmd_update(root, who, given):
    c = find_client(root, who)
    changed = [k for k in FIELDS if given.get(k) is not None]
    if not changed:
        fail("nothing to change. Give at least one field, like --venue \"...\"")
    problems = apply_fields(c, given)
    log(c, "Updated " + ", ".join(changed))
    save(root, c)
    say("Updated %s: %s" % (label(c), ", ".join("%s = %s" % (k, c[k]) for k in changed)))
    if "date" in changed and c["date"]:
        same = clashes(load_all(root), c)
        if same:
            say("Same date as: " + "; ".join("%s (%s)" % (label(o), o["stage"]) for o in same))
        due = (c.get("money") or {}).get("balance_due")
        if due and balance(c) > 0:
            say("The balance due date is still %s. Change it with: crm.py money <folder> %s --due YYYY-MM-DD" % (nice(due), c["id"]))
    for p in problems:
        say("Note: " + p)


def set_stage(c, stage, when=None):
    c["stage"] = stage
    c.setdefault("stage_dates", {})[stage] = when or TODAY.isoformat()


def cmd_sent(root, who, what=None):
    c = find_client(root, who)
    was_follow_up = c.get("ball") == "them" and c.get("stage") in OPEN
    c["follow_ups"] = c.get("follow_ups", 0) + 1 if was_follow_up else 0
    c["ball"], c["ball_since"], c["last_contact"] = "them", TODAY.isoformat(), TODAY.isoformat()
    if c["stage"] == "inquiry":
        set_stage(c, "replied")
    log(c, "Sent: " + (what or ("follow-up %d" % c["follow_ups"] if was_follow_up else "reply")))
    save(root, c)
    s = settings_of(root)
    steps = s["follow_up_days"]
    if c["stage"] in OPEN and c["follow_ups"] < len(steps):
        nxt = TODAY + datetime.timedelta(days=steps[c["follow_ups"]])
        say("Noted. Now waiting on %s. If they stay quiet, follow up on %s." % (label(c), nice(nxt.isoformat())))
    else:
        say("Noted. Now waiting on %s." % label(c))


def cmd_heard(root, who, what=None):
    c = find_client(root, who)
    c["ball"], c["ball_since"], c["follow_ups"] = "you", TODAY.isoformat(), 0
    log(c, "Heard back" + (": " + what if what else ""))
    if what:
        c.setdefault("notes", []).append({"date": TODAY.isoformat(), "text": "They wrote: " + what})
    save(root, c)
    say("Noted. %s wrote back. It is your turn." % label(c))


def cmd_stage(root, who, stage, call=None, reason=None):
    s = settings_of(root)
    c = find_client(root, who)
    stage = stage.lower()
    if stage not in STAGES:
        fail("'%s' is not a stage. Use one of: %s" % (stage, " ".join(STAGES)))
    set_stage(c, stage)
    if call:
        m = re.match(r"^\s*(.+?)(?:[ T]+(\d{1,2}:\d{2}))?\s*$", call)
        day = parse_date(m.group(1)) if m else None
        if not day:
            fail("could not read the call time '%s'. Use \"YYYY-MM-DD HH:MM\"." % call)
        c["call"] = day + (" " + m.group(2) if m.group(2) else "")
    if stage == "inquiry":
        c["ball"], c["ball_since"] = "you", TODAY.isoformat()
    else:
        c["ball"], c["ball_since"] = "them", TODAY.isoformat()
    if stage in ("replied", "proposal"):
        c["last_contact"], c["follow_ups"] = TODAY.isoformat(), 0
    log(c, "Stage: " + stage + (" (" + reason + ")" if reason else ""))
    if reason:
        c.setdefault("notes", []).append({"date": TODAY.isoformat(), "text": "%s: %s" % (stage.capitalize(), reason)})
    say("%s moved to: %s." % (label(c), stage))
    if stage == "call":
        say("Call: %s." % (nice_call(c["call"]) if c["call"] else "no time saved yet; add it with --call \"YYYY-MM-DD HH:MM\""))
    if stage == "booked":
        same = [o for o in clashes(load_all(root), c)]
        if same:
            say("Check the date. Also on %s: %s" % (nice(c["date"]), "; ".join("%s (%s)" % (label(o), o["stage"]) for o in same)))
        m = c.setdefault("money", {"package": "", "price": 0, "payments": [], "balance_due": ""})
        if not m.get("balance_due") and as_date(c.get("date")):
            m["balance_due"] = (as_date(c["date"]) - datetime.timedelta(days=s["balance_due_days_before"])).isoformat()
        if not m.get("price"):
            say("No package or price saved. Record it with: crm.py money <folder> %s --package \"<name>\" --paid <retainer>" % c["id"])
        elif not m.get("payments"):
            say("No retainer recorded yet.")
    save(root, c)


def cmd_note(root, who, text):
    c = find_client(root, who)
    c.setdefault("notes", []).append({"date": TODAY.isoformat(), "text": text.strip()})
    save(root, c)
    say("Note saved on %s." % label(c))


def cmd_money(root, who, package=None, price=None, paid=None, note=None, due=None):
    s = settings_of(root)
    c = find_client(root, who)
    m = c.setdefault("money", {"package": "", "price": 0, "payments": [], "balance_due": ""})
    if package is not None:
        m["package"] = package
        known = next((p for p in s["packages"] if p["name"].lower() == package.lower()), None)
        if known and price is None and not m.get("price"):
            m["price"] = known["price"]
    if price is not None:
        m["price"] = number(price)
    if paid is not None:
        m.setdefault("payments", []).append({"date": TODAY.isoformat(), "amount": number(paid), "note": note or ""})
        log(c, "Payment recorded: %s" % cash(s, number(paid)))
    if due is not None:
        iso = parse_date(due)
        if not iso:
            fail("could not read the due date '%s'. Use YYYY-MM-DD." % due)
        m["balance_due"] = iso
    if any(v is not None for v in (package, price, paid, due)):
        save(root, c)
    got = sum(p.get("amount", 0) for p in m.get("payments", []))
    line = "%s: %s %s. Paid %s." % (label(c), m.get("package") or "no package saved,", cash(s, m.get("price") or 0), cash(s, got))
    left = balance(c)
    if m.get("price") and left > 0:
        line += " Balance %s%s." % (cash(s, left), " due " + nice(m["balance_due"]) if m.get("balance_due") else ", no due date saved")
    elif m.get("price"):
        line += " Paid in full."
    say(line)
    say("This only keeps the record. It does not send an invoice or take a payment.")


def due_items(root, s):
    """Return {section: [(client, text)]} for today's list."""
    out = {"Waiting on you": [], "Follow up": [], "Coming up": [], "Money": [], "Tidy up": []}
    everyone = load_all(root)
    steps = s["follow_up_days"]
    for c in everyone:
        st, name = c.get("stage"), label(c)
        since = days_since(c.get("ball_since"))
        when = " for %s" % nice(c["date"]) if c.get("date") else ""
        if st == "lost":
            continue
        if c.get("ball") == "you" and st not in ("delivered", "reviewed"):
            if st == "inquiry":
                late = since is not None and since > s["reply_within_days"]
                out["Waiting on you"].append((c, "%s: new inquiry%s, received %s%s. Reply."
                                              % (name, when, ago(since), " (late)" if late else "")))
            else:
                out["Waiting on you"].append((c, "%s (%s): they wrote %s. Your turn." % (name, st, ago(since))))
            continue
        if st in OPEN:
            call_day = as_date(c.get("call"))
            if st == "call" and call_day and call_day >= TODAY:
                out["Coming up"].append((c, "%s: call %s, %s." % (name, ahead((call_day - TODAY).days), nice_call(c["call"]))))
                continue
            if st == "call" and call_day and call_day < TODAY:
                out["Tidy up"].append((c, "%s: the call was %s. Send the proposal or note what happened."
                                       % (name, ago((TODAY - call_day).days))))
                continue
            done = c.get("follow_ups", 0)
            quiet = days_since(c.get("last_contact"))
            if quiet is None:
                continue
            if done < len(steps):
                if quiet >= steps[done]:
                    out["Follow up"].append((c, "%s (%s): quiet since you wrote %s. Follow-up %d of %d."
                                             % (name, st, ago(quiet), done + 1, len(steps))))
            elif quiet >= s["cold_after_days"]:
                out["Tidy up"].append((c, "%s (%s): no answer after %d follow-ups, last written %s. Mark lost, or send one last note."
                                       % (name, st, done, ago(quiet))))
        if st == "booked":
            to_go = days_until(c.get("date"))
            if to_go is None:
                out["Tidy up"].append((c, "%s: booked with no date saved." % name))
            elif to_go < 0:
                out["Tidy up"].append((c, "%s: the date was %s. Mark as shot." % (name, ago(-to_go))))
            elif to_go <= s["shoot_heads_up_days"]:
                where = " at %s" % c["venue"] if c.get("venue") else ""
                out["Coming up"].append((c, "%s: %s%s, %s." % (name, nice(c["date"]), where, ahead(to_go))))
        if st == "shot":
            n = days_since(c.get("stage_dates", {}).get("shot") or c.get("date"))
            out["Tidy up"].append((c, "%s: shot %s, gallery not marked delivered." % (name, ago(n))))
        if st == "delivered":
            n = days_since(c.get("stage_dates", {}).get("delivered"))
            if n is not None and n >= s["review_after_days"]:
                out["Tidy up"].append((c, "%s: delivered %s. Ask for a review, then mark reviewed." % (name, ago(n))))
        if st in ("booked", "shot", "delivered"):
            m = c.get("money") or {}
            left = balance(c)
            if not m.get("price"):
                if st == "booked":
                    out["Money"].append((c, "%s: booked with no price saved." % name))
            elif not m.get("payments") and st == "booked":
                out["Money"].append((c, "%s: no retainer recorded." % name))
            elif left > 0:
                n = days_until(m.get("balance_due"))
                if n is None:
                    out["Money"].append((c, "%s: balance %s with no due date saved." % (name, cash(s, left))))
                elif n < 0:
                    out["Money"].append((c, "%s: balance %s was due %s." % (name, cash(s, left), ago(-n))))
                elif n <= s["balance_heads_up_days"]:
                    out["Money"].append((c, "%s: balance %s due %s." % (name, cash(s, left), ahead(n))))
    out["Waiting on you"].sort(key=lambda row: row[0].get("ball_since") or "")
    seen = {}
    for c in everyone:
        if c.get("date") and c.get("stage") in ("booked", "shot"):
            seen.setdefault(c["date"], []).append(c)
    for day, group in sorted(seen.items()):
        if len(group) > 1 and as_date(day) and as_date(day) >= TODAY:
            out["Tidy up"].append((group[0], "Two bookings on %s: %s." % (nice(day), " and ".join(label(c) for c in group))))
    return out


def cmd_due(root):
    s = settings_of(root)
    items = due_items(root, s)
    total = sum(len(v) for v in items.values())
    say("%s, %s" % (s["studio_name"] or "Client tracker", nice(TODAY.isoformat())))
    if not total:
        say("Nobody is waiting on you and nothing is due.")
        return
    for section, rows in items.items():
        if rows:
            say("")
            say(section.upper())
            for c, text in rows:
                say("  %s  [%s]" % (text, c["id"]))


def cmd_show(root, who):
    s = settings_of(root)
    c = find_client(root, who)
    say("%s  [%s]" % (label(c), c["id"]))
    say("Stage: %s. Waiting on %s since %s." % (c["stage"], c.get("ball", "you"), nice(c.get("ball_since"))))
    for k in FIELDS:
        if c.get(k) not in ("", None):
            say("%s: %s" % (k, c[k]))
    if c.get("call"):
        say("call: " + nice_call(c["call"]))
    m = c.get("money") or {}
    if m.get("price") or m.get("payments"):
        got = sum(p.get("amount", 0) for p in m.get("payments", []))
        say("money: %s %s, paid %s, balance %s%s" % (m.get("package") or "", cash(s, m.get("price") or 0), cash(s, got),
                                                     cash(s, balance(c)), ", due " + m["balance_due"] if m.get("balance_due") else ""))
    for n in c.get("notes", []):
        say("note %s: %s" % (n["date"], n["text"]))
    for h in c.get("history", [])[-8:]:
        say("%s  %s" % (h["date"], h["what"]))


def cmd_remove(root, who):
    c = find_client(root, who)
    os.remove(os.path.join(paths(root)["clients"], c["id"] + ".json"))
    say("Deleted %s (%s) from the tracker. This cannot be undone." % (label(c), c["id"]))
    say("The dashboard and any export file made earlier still show them until they are written again or deleted.")


def one_line(c):
    bits = [c["stage"].ljust(9), label(c)]
    if c.get("date"):
        bits.append(nice(c["date"]))
    if c.get("venue"):
        bits.append(c["venue"])
    return "  ".join(bits) + "  [%s]" % c["id"]


def cmd_list(root, stage=None):
    settings_of(root)
    everyone = load_all(root)
    if stage:
        stage = stage.lower()
        if stage not in STAGES:
            fail("'%s' is not a stage. Use one of: %s" % (stage, " ".join(STAGES)))
        everyone = [c for c in everyone if c.get("stage") == stage]
    if not everyone:
        say("No clients%s." % (" at stage " + stage if stage else " yet"))
        return
    everyone.sort(key=lambda c: (STAGES.index(c.get("stage", "inquiry")), c.get("date") or "9999"))
    for c in everyone:
        say(one_line(c))


def cmd_find(root, text):
    settings_of(root)
    q = text.strip().lower()
    hits = []
    for c in load_all(root):
        blob = " ".join([c["id"]] + [str(c.get(k, "")) for k in FIELDS] + [n.get("text", "") for n in c.get("notes", [])]).lower()
        if q in blob:
            hits.append(c)
    if not hits:
        say("Nothing matches '%s'." % text)
    for c in hits:
        say(one_line(c))


# ---------------------------------------------------------------- import and export

ALIASES = {
    "name": ["name", "fullname", "yourname", "names", "yournames", "clientname", "client", "couple", "contactname", "contact"],
    "first": ["firstname", "first", "yourfirstname"],
    "last": ["lastname", "last", "surname", "yourlastname"],
    "partner": ["partner", "partnername", "partnersname", "fiance", "fiancee", "spouse", "partnerfirstname", "partnerfullname"],
    "email": ["email", "emailaddress", "youremail", "mail"],
    "phone": ["phone", "phonenumber", "mobile", "cell", "telephone", "tel"],
    "type": ["type", "eventtype", "sessiontype", "service", "inquirytype"],
    "date": ["date", "weddingdate", "eventdate", "sessiondate", "dateofwedding", "dateofevent", "yourdate"],
    "venue": ["venue", "weddingvenue", "location", "venuename", "eventlocation", "venuelocation"],
    "city": ["city", "town", "citystate"],
    "guests": ["guests", "guestcount", "numberofguests", "guestnumber", "howmanyguests"],
    "budget": ["budget", "photographybudget", "estimatedbudget", "investment"],
    "source": ["source", "leadsource", "referral", "referredby", "howdidyouhearaboutus", "howdidyoufindus",
               "howdidyouhearaboutme", "howdidyoufindme", "hearabout"],
    "message": ["message", "details", "comments", "tellusmore", "tellmemore", "yourmessage", "notes", "anythingelse", "note"],
    "received": ["received", "createdat", "created", "submitted", "submittedat", "datesubmitted", "submissiondate",
                 "timestamp", "inquirydate", "datecreated", "leaddate"],
    "stage": ["stage", "status", "leadstatus", "projectstatus", "pipelinestage"],
    "package": ["package", "collection", "packagename", "product"],
    "price": ["price", "total", "packageprice", "invoicetotal", "amount", "bookingvalue", "projectvalue"],
    "paid": ["paid", "amountpaid", "totalpaid", "retainer", "deposit", "retainerpaid", "depositpaid"],
}
SKIP_COLUMNS = ("formname", "botfield", "ip", "useragent", "referrer", "id", "page", "siteurl")
STAGE_WORDS = [("lost", ("lost", "dead", "declined", "archived", "notbooked", "closedlost", "unqualified", "spam")),
               ("reviewed", ("reviewed",)),
               ("delivered", ("delivered", "completed", "complete", "closed", "archive")),
               ("shot", ("shot", "editing", "inediting", "postproduction")),
               ("booked", ("booked", "won", "confirmed", "client", "retainerpaid", "signed", "active")),
               ("proposal", ("proposal", "proposalsent", "quotesent", "contractsent", "quoted")),
               ("call", ("call", "consult", "consultation", "meeting", "callscheduled")),
               ("replied", ("replied", "contacted", "followup", "responded", "inprogress")),
               ("inquiry", ("inquiry", "enquiry", "lead", "new", "open", "newlead"))]


def squash(text):
    return re.sub(r"[^a-z0-9]", "", str(text).lower())


def cmd_import(root, file):
    settings = settings_of(root)
    if not os.path.isfile(file):
        fail("no file at %s" % file)
    with open(file, newline="", encoding="utf-8-sig") as f:
        sample = f.read(4096)
        f.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        rows = list(csv.DictReader(f, dialect=dialect))
    if not rows:
        fail("that file has no rows under its header line.")
    columns = {}
    for col in rows[0].keys():
        key = squash(col)
        for field, names in ALIASES.items():
            if key in names and field not in columns:
                columns[field] = col
    if not ({"name", "first", "email"} & set(columns)):
        fail("could not find a name or email column. The columns are: %s" % ", ".join(str(c) for c in rows[0].keys()))
    used = set(columns.values())
    extra = [c for c in rows[0].keys() if c not in used and squash(c) not in SKIP_COLUMNS]
    everyone = load_all(root)
    emails = {c.get("email") for c in everyone if c.get("email")}
    pairs = {(str(c.get("name", "")).lower(), c.get("date", "")) for c in everyone}
    added = skipped = 0
    odd_dates, counts = [], {}
    for row in rows:
        get = lambda field: str(row.get(columns.get(field, ""), "") or "").strip()
        name = get("name") or " ".join(x for x in (get("first"), get("last")) if x)
        email = get("email").lower()
        if not name and not email:
            skipped += 1
            continue
        name = name or email.split("@")[0]
        partner = get("partner")
        if not partner:
            two = re.split(r"\s+(?:&|\+|and)\s+", name, maxsplit=1, flags=re.I)
            if len(two) == 2 and two[0] and two[1]:
                name, partner = two[0].strip(), two[1].strip()
        date = parse_date(get("date")) or ""
        if get("date") and not date:
            odd_dates.append("%s: '%s'" % (name, get("date")))
        if (email and email in emails) or (name.lower(), date) in pairs:
            skipped += 1
            continue
        stage = "inquiry"
        word = squash(get("stage"))
        if word:
            stage = next((st for st, words in STAGE_WORDS if word in words), "inquiry")
        received = parse_date(get("received")) or TODAY.isoformat()
        c = blank(new_id(root, name, partner))
        c.update({"stage": stage, "ball": "you" if stage == "inquiry" else "them", "ball_since": received,
                  "last_contact": "" if stage == "inquiry" else received,
                  "stage_dates": {stage: "" if stage in ("delivered", "reviewed") else received}})
        apply_fields(c, {"name": name, "partner": partner, "email": email, "phone": get("phone"),
                         "type": get("type") or "wedding", "venue": get("venue"), "city": get("city"),
                         "guests": get("guests"), "budget": get("budget"), "source": get("source"),
                         "message": get("message")})
        c["date"], c["received"] = date, received
        if get("package"):
            c["money"]["package"] = get("package")
        if re.search(r"\d", get("price")):
            c["money"]["price"] = number(get("price"))
        if re.search(r"\d", get("paid")) and number(get("paid")) > 0:
            c["money"]["payments"].append({"date": received, "amount": number(get("paid")), "note": "from the import"})
        if stage == "booked" and as_date(date):
            c["money"]["balance_due"] = (as_date(date) - datetime.timedelta(days=settings["balance_due_days_before"])).isoformat()
        rest = ["%s: %s" % (col, str(row.get(col) or "").strip()) for col in extra if str(row.get(col) or "").strip()]
        if get("stage") and squash(get("stage")) not in sum((list(w) for _, w in STAGE_WORDS), []):
            rest.append("Status in the old system: " + get("stage"))
        if rest:
            c["notes"].append({"date": TODAY.isoformat(), "text": "From the import. " + "; ".join(rest)[:600]})
        log(c, "Imported from " + os.path.basename(file))
        save(root, c)
        emails.add(email)
        pairs.add((name.lower(), date))
        counts[stage] = counts.get(stage, 0) + 1
        added += 1
    say("Imported %d, skipped %d already here or empty." % (added, skipped))
    say("Columns read: " + ", ".join("%s <- %s" % (k, v) for k, v in columns.items()))
    if extra:
        say("Kept as a note on each client: " + ", ".join(extra))
    if counts:
        say("By stage: " + ", ".join("%s %d" % (st, counts[st]) for st in STAGES if st in counts))
    if odd_dates:
        say("Dates that could not be read (left empty): " + "; ".join(odd_dates[:12]))


EXPORT_COLUMNS = ["id", "stage", "name", "partner", "email", "phone", "type", "date", "venue", "city", "guests",
                  "budget", "source", "received", "waiting_on", "last_contact", "call", "package", "price", "paid",
                  "balance", "balance_due", "notes", "message"]


def cmd_export(root, file=None):
    settings_of(root)
    file = file or os.path.join(root, "clients-export.csv")
    everyone = load_all(root)
    with open(file, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(EXPORT_COLUMNS)
        for c in everyone:
            m = c.get("money") or {}
            got = sum(p.get("amount", 0) for p in m.get("payments", []))
            flat = dict(c, waiting_on=c.get("ball", ""), package=m.get("package", ""), price=m.get("price") or "",
                        paid=got or "", balance=balance(c) if m.get("price") else "", balance_due=m.get("balance_due", ""),
                        notes=" | ".join("%s %s" % (n["date"], n["text"]) for n in c.get("notes", [])))
            w.writerow([flat.get(k, "") for k in EXPORT_COLUMNS])
    say("Wrote %d clients to %s" % (len(everyone), os.path.abspath(file)))
    say("That file holds private client details. Keep it off shared drives and out of any website folder.")


# ---------------------------------------------------------------- dashboard

CSS = """
:root{--ink:#1d2022;--soft:#565b5f;--muted:#8a8f93;--line:#dcdfe1;--paper:#fff;--bg:#f5f4f1;--warm:#8a4b2d;--good:#3f6b4c}
*{box-sizing:border-box;margin:0;padding:0}
body{background:var(--bg);color:var(--ink);font:15px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;padding:36px 28px 60px}
.wrap{max-width:1500px;margin:0 auto}
header{display:flex;justify-content:space-between;align-items:baseline;gap:20px;flex-wrap:wrap;border-bottom:1px solid var(--ink);padding-bottom:16px}
h1{font:400 34px/1.1 Georgia,"Times New Roman",serif;letter-spacing:-.01em}
h2{font:400 24px/1.2 Georgia,"Times New Roman",serif;margin:44px 0 14px}
.when{color:var(--soft);font-size:13px;letter-spacing:.08em;text-transform:uppercase}
.sums{display:grid;grid-template-columns:repeat(5,1fr);gap:14px;margin-top:22px}
.sum{background:var(--paper);border:1px solid var(--line);padding:16px 18px}
.sum b{display:block;font:400 30px/1.1 Georgia,"Times New Roman",serif}
.sum span{display:block;margin-top:6px;color:var(--soft);font-size:12px;letter-spacing:.1em;text-transform:uppercase}
.due{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:14px}
.box{background:var(--paper);border:1px solid var(--line);padding:16px 18px}
.box h3{font-size:12px;letter-spacing:.14em;text-transform:uppercase;color:var(--soft);margin-bottom:8px}
.box.you{border-top:3px solid var(--warm)}
.box li{list-style:none;padding:8px 0;border-top:1px solid var(--line);font-size:14.5px}
.box li:first-of-type{border-top:0}
.quiet{color:var(--soft)}
.pipe{display:grid;grid-template-columns:repeat(8,minmax(170px,1fr));gap:12px;overflow-x:auto;padding-bottom:8px}
.col h3{display:flex;justify-content:space-between;font-size:12px;letter-spacing:.14em;text-transform:uppercase;color:var(--soft);border-bottom:1px solid var(--ink);padding-bottom:8px;margin-bottom:10px}
.card{background:var(--paper);border:1px solid var(--line);padding:12px 13px;margin-bottom:9px}
.card.you{border-left:3px solid var(--warm)}
.card b{display:block;font:400 17px/1.25 Georgia,"Times New Roman",serif}
.card span{display:block;color:var(--soft);font-size:13px;margin-top:3px}
.card em{display:block;font-style:normal;font-size:12px;margin-top:7px;color:var(--warm)}
.card em.ok{color:var(--good)}
.none{color:var(--muted);font-size:13px}
.scroll{overflow-x:auto}
table{width:100%;min-width:640px;border-collapse:collapse;background:var(--paper);border:1px solid var(--line)}
th,td{text-align:left;padding:10px 14px;border-top:1px solid var(--line);font-size:14.5px;vertical-align:top}
th{border-top:0;font-size:12px;letter-spacing:.12em;text-transform:uppercase;color:var(--soft);font-weight:600}
td.r,th.r{text-align:right;font-variant-numeric:tabular-nums}
tr.month td{background:var(--bg);font-size:12px;letter-spacing:.14em;text-transform:uppercase;color:var(--soft)}
footer{margin-top:44px;color:var(--soft);font-size:13px;border-top:1px solid var(--line);padding-top:16px}
@media(max-width:900px){body{padding:24px 16px 48px}.sums{grid-template-columns:repeat(2,1fr)}h1{font-size:28px}.pipe{grid-template-columns:repeat(8,78vw)}}
"""


def esc(v):
    return html.escape(str(v if v is not None else ""))


def cmd_dashboard(root):
    s = settings_of(root)
    everyone = load_all(root)
    items = due_items(root, s)
    year = TODAY.year
    booked = [c for c in everyone if c.get("stage") in ("booked", "shot", "delivered", "reviewed")]
    this_year = [c for c in booked if (c.get("date") or "").startswith(str(year))]
    value = sum((c.get("money") or {}).get("price") or 0 for c in this_year)
    owed = sum(balance(c) for c in booked if (c.get("money") or {}).get("price") and balance(c) > 0)
    open_now = [c for c in everyone if c.get("stage") in OPEN]
    on_you = len(items["Waiting on you"])
    sums = [(str(on_you), "waiting on you"), (str(len(open_now)), "open inquiries"),
            (str(len(this_year)), "booked for %d" % year), (cash(s, value), "booked value, %d" % year),
            (cash(s, owed), "still to collect")]
    h = ['<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
         '<meta name="robots" content="noindex,nofollow"><title>%s clients</title><style>%s</style></head><body><div class="wrap">'
         % (esc(s["studio_name"] or "Studio"), CSS),
         '<header><h1>%s</h1><p class="when">Clients, %s</p></header>' % (esc(s["studio_name"] or "Your studio"), esc(nice(TODAY.isoformat()))),
         '<div class="sums">' + "".join('<div class="sum"><b>%s</b><span>%s</span></div>' % (esc(a), esc(b)) for a, b in sums) + '</div>',
         '<h2>Today</h2>']
    if not any(items.values()):
        h.append('<p class="quiet">Nobody is waiting on you and nothing is due.</p>')
    else:
        h.append('<div class="due">')
        for section, rows in items.items():
            if rows:
                h.append('<div class="box%s"><h3>%s</h3><ul>%s</ul></div>' % (
                    " you" if section == "Waiting on you" else "", esc(section),
                    "".join("<li>%s</li>" % esc(text) for _, text in rows)))
        h.append('</div>')
    h.append('<h2>Pipeline</h2><div class="pipe">')
    flagged = {c["id"] for rows in (items["Waiting on you"], items["Follow up"]) for c, _ in rows}
    for st in STAGES[:-1]:
        group = sorted((c for c in everyone if c.get("stage") == st), key=lambda c: c.get("date") or "9999")
        h.append('<div class="col"><h3><span>%s</span><span>%d</span></h3>' % (esc(st), len(group)))
        if not group:
            h.append('<p class="none">Nobody here.</p>')
        for c in group:
            where = ", ".join(x for x in (c.get("venue"), c.get("city")) if x)
            if c["id"] in flagged:
                tag = '<em>%s</em>' % ("Your turn" if c.get("ball") == "you" else "Follow up")
            elif st in OPEN:
                tag = '<em class="ok">Waiting on them</em>'
            else:
                tag = ""
            h.append('<div class="card%s"><b>%s</b><span>%s</span>%s%s</div>' % (
                " you" if c["id"] in flagged else "", esc(label(c)), esc(nice(c["date"]) if c.get("date") else "No date yet"),
                "<span>%s</span>" % esc(where) if where else "", tag))
        h.append('</div>')
    h.append('</div>')
    ahead_rows = sorted((c for c in booked if as_date(c.get("date")) and as_date(c["date"]).year >= year), key=lambda c: c["date"])
    h.append('<h2>Booked dates</h2>')
    if not ahead_rows:
        h.append('<p class="quiet">No booked dates saved for %d or later.</p>' % year)
    else:
        h.append('<div class="scroll"><table><tr><th>Date</th><th>Client</th><th>Where</th><th>Package</th><th class="r">Price</th><th class="r">Balance</th></tr>')
        month = None
        for c in ahead_rows:
            d = as_date(c["date"])
            if (d.year, d.month) != month:
                month = (d.year, d.month)
                h.append('<tr class="month"><td colspan="6">%s %d</td></tr>' % (MONTHS[d.month - 1].capitalize(), d.year))
            m = c.get("money") or {}
            left = balance(c)
            h.append('<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td class="r">%s</td><td class="r">%s</td></tr>' % (
                esc(nice(c["date"])), esc(label(c)), esc(", ".join(x for x in (c.get("venue"), c.get("city")) if x)),
                esc(m.get("package") or ""), esc(cash(s, m["price"]) if m.get("price") else ""),
                esc(("Paid" if left <= 0 else cash(s, left)) if m.get("price") else "")))
        h.append('</table></div>')
    years = sorted({as_date(c["date"]).year for c in ahead_rows})
    if years:
        h.append('<h2>By year</h2><div class="scroll"><table><tr><th>Year</th><th class="r">Booked</th><th class="r">Booked value</th>'
                 '<th class="r">Received</th><th class="r">Still to collect</th></tr>')
        for y in years:
            group = [c for c in ahead_rows if as_date(c["date"]).year == y]
            total = sum((c.get("money") or {}).get("price") or 0 for c in group)
            got = sum(p.get("amount", 0) for c in group for p in (c.get("money") or {}).get("payments", []))
            left = sum(balance(c) for c in group if (c.get("money") or {}).get("price") and balance(c) > 0)
            h.append('<tr><td>%d</td><td class="r">%d</td><td class="r">%s</td><td class="r">%s</td><td class="r">%s</td></tr>'
                     % (y, len(group), esc(cash(s, total)), esc(cash(s, got)), esc(cash(s, left))))
        h.append('</table></div>')
    lost = len([c for c in everyone if c.get("stage") == "lost"])
    h.append('<footer>Private. This page is a file on your computer and is not online. %d client%s in total, %d marked lost. '
             'To refresh it, ask Claude to show you the dashboard.</footer></div></body></html>'
             % (len(everyone), "" if len(everyone) == 1 else "s", lost))
    write_text(paths(root)["dashboard"], "\n".join(h))
    say("Wrote %s" % os.path.abspath(paths(root)["dashboard"]))
    say("%d clients. %d waiting on you." % (len(everyone), on_you))


def cmd_status(root):
    p = paths(root)
    if not os.path.isfile(p["settings"]):
        say("No client tracker in %s yet." % os.path.abspath(root))
        if is_site_folder(root):
            say("This is a website folder. Make the tracker in a separate folder beside it, for example ../studio-clients.")
        else:
            say("Start with: crm.py init <folder> \"<studio name>\"")
        return
    s = settings_of(root)
    everyone = load_all(root)
    say("%s: %d clients in %s" % (s["studio_name"] or "Client tracker", len(everyone), os.path.abspath(root)))
    counts = {}
    for c in everyone:
        counts[c.get("stage")] = counts.get(c.get("stage"), 0) + 1
    if counts:
        say("By stage: " + ", ".join("%s %d" % (st, counts[st]) for st in STAGES if st in counts))
    say("Sign-off: %s" % (s["sign_off"] or "not set"))
    say("Packages: " + ("; ".join("%s from %s" % (x["name"], cash(s, x["price"])) for x in s["packages"]) or "none saved"))
    say("Reply within %d day(s). Follow up after %s days of quiet. Flagged to close out after %d days with no answer."
        % (s["reply_within_days"], " and ".join(str(d) for d in s["follow_up_days"]), s["cold_after_days"]))
    say("Balance due %d days before the date. Review ask %d days after delivery."
        % (s["balance_due_days_before"], s["review_after_days"]))


# ---------------------------------------------------------------- entry

class Parser(argparse.ArgumentParser):
    def error(self, message):
        fail("that command was not understood (%s). Run crm.py help to see every command." % message.split(" (choose")[0])


def field_args(p):
    for k in FIELDS:
        p.add_argument("--" + k)


def main(argv):
    global TODAY
    if len(argv) < 2 or argv[1] in ("-h", "--help", "help"):
        say(__doc__)
        sys.exit(0 if len(argv) > 1 else 1)
    top = Parser(prog="crm.py", add_help=False)
    top.add_argument("--today", help=argparse.SUPPRESS)
    sub = top.add_subparsers(dest="cmd")
    p = sub.add_parser("init"); p.add_argument("folder"); p.add_argument("studio", nargs="?")
    p = sub.add_parser("set"); p.add_argument("folder"); p.add_argument("pairs", nargs="*")
    p = sub.add_parser("package"); p.add_argument("folder"); p.add_argument("name"); p.add_argument("price")
    p = sub.add_parser("add"); p.add_argument("folder"); field_args(p)
    p = sub.add_parser("update"); p.add_argument("folder"); p.add_argument("client"); field_args(p)
    for name in ("sent", "heard"):
        p = sub.add_parser(name); p.add_argument("folder"); p.add_argument("client"); p.add_argument("what", nargs="?")
    p = sub.add_parser("stage"); p.add_argument("folder"); p.add_argument("client"); p.add_argument("stage")
    p.add_argument("--call"); p.add_argument("--reason")
    p = sub.add_parser("note"); p.add_argument("folder"); p.add_argument("client"); p.add_argument("text")
    p = sub.add_parser("money"); p.add_argument("folder"); p.add_argument("client")
    p.add_argument("--package"); p.add_argument("--price"); p.add_argument("--paid"); p.add_argument("--note"); p.add_argument("--due")
    for name in ("due", "dashboard", "status"):
        p = sub.add_parser(name); p.add_argument("folder")
    for name in ("show", "remove"):
        p = sub.add_parser(name); p.add_argument("folder"); p.add_argument("client")
    p = sub.add_parser("find"); p.add_argument("folder"); p.add_argument("text")
    p = sub.add_parser("list"); p.add_argument("folder"); p.add_argument("stage", nargs="?")
    p = sub.add_parser("import"); p.add_argument("folder"); p.add_argument("file")
    p = sub.add_parser("export"); p.add_argument("folder"); p.add_argument("file", nargs="?")
    a = top.parse_args(argv[1:])
    if a.today:
        TODAY = as_date(parse_date(a.today)) or TODAY
    given = {k: getattr(a, k, None) for k in FIELDS}
    c = a.cmd
    if c == "init":
        return cmd_init(a.folder, a.studio)
    if c == "set":
        return cmd_set(a.folder, a.pairs)
    if c == "package":
        return cmd_package(a.folder, a.name, a.price)
    if c == "add":
        return cmd_add(a.folder, given)
    if c == "update":
        return cmd_update(a.folder, a.client, given)
    if c == "sent":
        return cmd_sent(a.folder, a.client, a.what)
    if c == "heard":
        return cmd_heard(a.folder, a.client, a.what)
    if c == "stage":
        return cmd_stage(a.folder, a.client, a.stage, a.call, a.reason)
    if c == "note":
        return cmd_note(a.folder, a.client, a.text)
    if c == "money":
        return cmd_money(a.folder, a.client, a.package, a.price, a.paid, a.note, a.due)
    if c == "due":
        return cmd_due(a.folder)
    if c == "show":
        return cmd_show(a.folder, a.client)
    if c == "remove":
        return cmd_remove(a.folder, a.client)
    if c == "find":
        return cmd_find(a.folder, a.text)
    if c == "list":
        return cmd_list(a.folder, a.stage)
    if c == "import":
        return cmd_import(a.folder, a.file)
    if c == "export":
        return cmd_export(a.folder, a.file)
    if c == "dashboard":
        return cmd_dashboard(a.folder)
    if c == "status":
        return cmd_status(a.folder)
    say(__doc__)
    sys.exit(1)


if __name__ == "__main__":
    main(sys.argv)
