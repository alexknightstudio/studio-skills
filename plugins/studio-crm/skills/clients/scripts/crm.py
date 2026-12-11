#!/usr/bin/env python3
"""Client tracker for the Studio CRM skill. Standard library only. Everything it writes stays in one
private folder on this computer, with one exception the photographer has to ask for: publish writes a
locked page into their website folder. It makes no network connections and it never sends email.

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
  crm.py dashboard <folder>                       write dashboard.html: today, pipeline, clients, booked dates, money
  crm.py status <folder>                          settings and counts

Optional, and only when they ask to see the dashboard on their website or phone:
  crm.py passphrase [--words 6]                   print a fresh random passphrase to save in a password manager
  crm.py publish <folder> --site <website folder> [--force]
                                                  write a locked copy of the dashboard to admin/index.html in the
                                                  website folder. It opens only with the passphrase, which is asked
                                                  for at a hidden prompt, or read from the STUDIO_ADMIN_PASSPHRASE
                                                  environment variable, or from one line on standard input. It is
                                                  never a command argument and is never saved. At least 14 characters.
                                                  Leave out --site to publish to the same website folder again.
  crm.py unpublish <folder> [--site <website folder>]
                                                  remove that page and the search engine rules it added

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


def due_items(everyone, s):
    """Return {section: [(client, text)]} for today's list, from the clients it is given."""
    out = {"Waiting on you": [], "Follow up": [], "Coming up": [], "Money": [], "Tidy up": []}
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
    items = due_items(load_all(root), s)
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

CSS = r"""
:root{--ink:#1d2022;--soft:#565b5f;--line:#dcdfe1;--paper:#fff;--bg:#f5f4f1;--warm:#8a4b2d;--good:#3f6b4c}
*{box-sizing:border-box;margin:0;padding:0}
[hidden]{display:none!important}
html{-webkit-text-size-adjust:100%}
body{background:var(--bg);color:var(--ink);font:15px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
a{color:inherit}
a:focus-visible,button:focus-visible,input:focus-visible{outline:2px solid var(--ink);outline-offset:2px}
.skip{position:absolute;left:-999px;top:8px;z-index:5;background:var(--ink);color:#fff;padding:8px 14px}
.skip:focus{left:8px}
.vh{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.app{display:grid;grid-template-columns:236px minmax(0,1fr);min-height:100vh}
.side{background:var(--paper);border-right:1px solid var(--line);position:sticky;top:0;align-self:start;height:100vh;overflow-y:auto;display:flex;flex-direction:column;padding:30px 0 22px}
.brand{padding:0 24px 22px;border-bottom:1px solid var(--line)}
h1{font:400 25px/1.15 Georgia,"Times New Roman",serif;letter-spacing:-.01em}
.when{color:var(--soft);font-size:12px;letter-spacing:.08em;text-transform:uppercase;margin-top:8px}
.menu{display:none;font:inherit;font-size:12px;letter-spacing:.12em;text-transform:uppercase;background:none;border:1px solid var(--ink);color:var(--ink);padding:9px 14px;cursor:pointer}
#nav ul{list-style:none;padding:14px 0}
#nav a{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:10px 21px;border-left:3px solid transparent;text-decoration:none}
#nav a:hover{background:var(--bg)}
#nav a[aria-current]{border-left-color:var(--ink);background:var(--bg);font-weight:600}
.n{min-width:26px;padding:1px 8px;border-radius:11px;background:var(--bg);color:var(--soft);font-size:12px;font-weight:600;text-align:center;font-variant-numeric:tabular-nums}
#nav a:hover .n,#nav a[aria-current] .n{background:var(--paper)}
#nav a .n.warm{background:var(--warm);color:#fff}
.foot{margin-top:auto;padding:18px 24px 0;color:var(--soft);font-size:12.5px;line-height:1.5}
.foot button{display:block;margin-top:12px;font:inherit;font-size:12px;letter-spacing:.12em;text-transform:uppercase;background:none;border:1px solid var(--soft);color:var(--ink);padding:8px 14px;cursor:pointer}
main{min-width:0;padding:38px 40px 64px}
.view{max-width:1500px;scroll-margin-top:24px}
.view:focus{outline:none}
.view+.view{margin-top:60px}
.js .view{display:none;margin-top:0;scroll-margin-top:100vh}
.js .view.on{display:block}
h2{font:400 31px/1.15 Georgia,"Times New Roman",serif;letter-spacing:-.01em;margin-bottom:20px}
h3.part{font:400 21px/1.2 Georgia,"Times New Roman",serif;margin:38px 0 12px}
.lede{color:var(--soft);margin:-10px 0 20px}
.sums{display:grid;grid-template-columns:repeat(5,1fr);gap:14px;margin-bottom:22px}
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
.pipe{display:grid;grid-template-columns:repeat(8,minmax(150px,1fr));gap:12px;overflow-x:auto;padding-bottom:8px}
.col h3{display:flex;justify-content:space-between;font-size:12px;letter-spacing:.14em;text-transform:uppercase;color:var(--soft);border-bottom:1px solid var(--ink);padding-bottom:8px;margin-bottom:10px}
.card{background:var(--paper);border:1px solid var(--line);padding:12px 13px;margin-bottom:9px}
.card.you{border-left:3px solid var(--warm)}
.card b{display:block;font:400 17px/1.25 Georgia,"Times New Roman",serif}
.card span{display:block;color:var(--soft);font-size:13px;margin-top:3px}
.card em,td em{display:block;font-style:normal;font-size:12px;margin-top:7px;color:var(--warm)}
.card em.ok,td em.ok{color:var(--good)}
td em{margin-top:2px}
.none{color:var(--soft);font-size:13px}
.tools{display:none;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:14px}
.js .tools{display:flex}
.tools label{font-size:12px;letter-spacing:.12em;text-transform:uppercase;color:var(--soft)}
.tools input{font:inherit;padding:9px 12px;border:1px solid var(--line);border-radius:0;background:var(--paper);color:var(--ink);width:320px;max-width:100%}
.tools span{color:var(--soft);font-size:13px}
.scroll{overflow-x:auto}
table{width:100%;min-width:640px;border-collapse:collapse;background:var(--paper);border:1px solid var(--line)}
th,td{text-align:left;padding:10px 14px;border-top:1px solid var(--line);font-size:14.5px;vertical-align:top}
th{border-top:0;font-size:12px;letter-spacing:.12em;text-transform:uppercase;color:var(--soft);font-weight:600;white-space:nowrap}
th button{all:unset;cursor:pointer}
th button:focus-visible{outline:2px solid var(--ink);outline-offset:3px}
th[aria-sort] button::after{content:" \2191"}
th[aria-sort=descending] button::after{content:" \2193"}
td.r,th.r{text-align:right;font-variant-numeric:tabular-nums}
td[data-v],td.nw{white-space:nowrap}
#everyone{min-width:940px}
td small{display:block;color:var(--soft);font-size:13px}
tr.month td{background:var(--bg);font-size:12px;letter-spacing:.14em;text-transform:uppercase;color:var(--soft)}
tfoot td{font-weight:600;border-top:1px solid var(--ink)}
@media(max-width:860px){
.app{display:block}
.side{position:static;height:auto;overflow:visible;border-right:0;border-bottom:1px solid var(--line);padding:14px 16px;flex-direction:row;flex-wrap:wrap;align-items:center;gap:0 12px}
.brand{flex:1;min-width:0;padding:0;border:0}
h1{font-size:21px}
.when{margin-top:3px;font-size:11px}
.js .menu{display:block}
#nav,.foot{flex-basis:100%}
#nav ul{padding:12px 0 0}
#nav a{padding:11px 4px;border-left:0;border-top:1px solid var(--line)}
#nav a[aria-current],#nav a:hover{background:none}
.foot{margin:0;padding:12px 4px 4px}
.js #nav,.js .foot{display:none}
.js .side.open #nav,.js .side.open .foot{display:block}
main{padding:24px 16px 48px}
h2{font-size:27px}
.sums{grid-template-columns:repeat(2,1fr)}
.pipe{grid-template-columns:repeat(8,78vw)}
}
@media print{.side,.tools,.skip{display:none!important}.app{display:block}.js .view{display:block;margin-top:40px}}
"""

# Runs once the page is on screen. Without it the page still works: every view shows, one under the other.
SCRIPT = r"""
function start(){
  var d=document,side=d.querySelector('.side'),menu=d.querySelector('.menu');
  var views=[].slice.call(d.querySelectorAll('.view')),links=[].slice.call(d.querySelectorAll('#nav a'));
  d.documentElement.className+=' js';
  function shut(){side.className='side';menu.setAttribute('aria-expanded','false');}
  function show(moved){
    var id=location.hash.slice(1),known=false;
    views.forEach(function(v){if(v.id===id)known=true;});
    if(!known)id=views[0].id;
    views.forEach(function(v){v.className=v.id===id?'view on':'view';});
    links.forEach(function(a){
      if(a.getAttribute('href')==='#'+id)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');
    });
    shut();
    window.scrollTo(0,0);
    if(moved)d.getElementById(id).focus({preventScroll:true});
  }
  window.addEventListener('hashchange',function(){show(true);});
  links.forEach(function(a){a.addEventListener('click',function(){if(a.getAttribute('href')===location.hash)show(true);});});
  menu.addEventListener('click',function(){
    if(side.className==='side'){side.className='side open';menu.setAttribute('aria-expanded','true');}else shut();
  });
  d.addEventListener('keydown',function(e){if(e.key==='Escape'&&side.className!=='side'){shut();menu.focus();}});
  show(false);
  var lock=d.querySelector('[data-lock]');
  if(lock)lock.addEventListener('click',function(){location.reload();});
  var table=d.getElementById('everyone');
  if(!table)return;
  var body=table.tBodies[0],rows=[].slice.call(body.rows),q=d.getElementById('q'),shown=d.getElementById('shown');
  var heads=[].slice.call(table.tHead.rows[0].cells);
  function count(n){
    shown.textContent=n===rows.length?rows.length+(rows.length===1?' client':' clients'):n+' of '+rows.length+' shown';
  }
  q.addEventListener('input',function(){
    var t=q.value.replace(/^\s+|\s+$/g,'').toLowerCase(),n=0;
    rows.forEach(function(r){var hit=!t||r.textContent.toLowerCase().indexOf(t)>-1;r.hidden=!hit;if(hit)n++;});
    count(n);
  });
  function val(r,i){var c=r.cells[i],v=c.getAttribute('data-v');return v===null?c.textContent.toLowerCase():v;}
  heads.forEach(function(th,i){
    var b=d.createElement('button');
    b.type='button';b.textContent=th.textContent;b.title='Sort by '+th.textContent.toLowerCase();
    th.textContent='';th.appendChild(b);
    b.addEventListener('click',function(){
      var up=th.getAttribute('aria-sort')!=='ascending',num=th.hasAttribute('data-num');
      heads.forEach(function(h){h.removeAttribute('aria-sort');});
      th.setAttribute('aria-sort',up?'ascending':'descending');
      rows.sort(function(a,z){
        var x=val(a,i),y=val(z,i),c;
        if(x===''||y==='')return x===y?0:(x===''?1:-1);
        c=num?parseFloat(x)-parseFloat(y):(x<y?-1:(x>y?1:0));
        return up?c:-c;
      });
      rows.forEach(function(r){body.appendChild(r);});
    });
  });
  count(rows.length);
}
"""


def esc(v):
    return html.escape(str(v if v is not None else ""))


def full_names(c):
    a, b = str(c.get("name") or "").strip(), str(c.get("partner") or "").strip()
    return "%s and %s" % (a, b) if a and b else (a or label(c))


def public_copy(c, n):
    """What the published page may know about one client: names, dates, the place, the stage, the package,
    the price and what is still owed. Email, phone, the inquiry message, notes, history, budget, guest count
    and where they came from are left behind, so they are not in the page even in locked form."""
    m = c.get("money") or {}
    out = {"id": "c%d" % n, "name": str(c.get("name") or "").strip() or "No name saved",
           "partner": str(c.get("partner") or "").strip(), "follow_ups": c.get("follow_ups") or 0,
           "stage_dates": dict(c.get("stage_dates") or {})}
    for k in ("date", "venue", "city", "stage", "ball", "ball_since", "last_contact", "call"):
        out[k] = c.get(k) or ""
    out["money"] = {"package": m.get("package") or "", "price": m.get("price") or 0,
                    "balance_due": m.get("balance_due") or "",
                    "payments": [{"amount": p.get("amount", 0)} for p in m.get("payments", [])]}
    return out


def build_views(s, everyone, published=False):
    """The sidebar and the five views as one piece of HTML. The local dashboard shows it as it is; the
    published admin page carries the same thing locked. Returns the HTML and the number waiting on you."""
    items = due_items(everyone, s)
    year = TODAY.year
    studio = s["studio_name"] or "Your studio"

    def price_of(c):
        return (c.get("money") or {}).get("price") or 0

    def paid_of(c):
        return sum(p.get("amount", 0) for p in (c.get("money") or {}).get("payments", []))

    def where(c):
        return ", ".join(x for x in (c.get("venue"), c.get("city")) if x)

    booked = [c for c in everyone if c.get("stage") in ("booked", "shot", "delivered", "reviewed")]
    this_year = [c for c in booked if (c.get("date") or "").startswith(str(year))]
    owing = sorted((c for c in booked if price_of(c) and balance(c) > 0),
                   key=lambda c: ((c.get("money") or {}).get("balance_due") or "9999", c.get("date") or "9999"))
    owed = sum(balance(c) for c in owing)
    open_now = [c for c in everyone if c.get("stage") in OPEN]
    on_you = len(items["Waiting on you"])
    with_date = sorted((c for c in booked if as_date(c.get("date"))), key=lambda c: c["date"])
    dated = [c for c in with_date if as_date(c["date"]).year >= year]
    upcoming = [c for c in dated if as_date(c["date"]) >= TODAY]
    lost = len([c for c in everyone if c.get("stage") == "lost"])
    flagged = {c["id"] for rows in (items["Waiting on you"], items["Follow up"]) for c, _ in rows}

    # ---- the sidebar
    nav = [("today", "Today", on_you, "waiting on you", on_you > 0),
           ("pipeline", "Pipeline", len(open_now), "open inquiries", False),
           ("clients", "Clients", len(everyone), "clients in total", False),
           ("dates", "Booked dates", len(upcoming), "booked dates still to come", False),
           ("money", "Money", len(owing), "with a balance still to pay", False)]
    h = ['<a class="skip" href="#main">Skip to the page</a><div class="app"><header class="side">',
         '<div class="brand"><h1>%s</h1><p class="when">Clients, %s</p></div>' % (esc(studio), esc(nice(TODAY.isoformat()))),
         '<button class="menu" type="button" aria-expanded="false" aria-controls="nav">Menu</button>',
         '<nav id="nav" aria-label="Sections"><ul>']
    for key, name, n, what, warm in nav:
        h.append('<li><a href="#%s"><span>%s</span><span class="n%s">%d<span class="vh"> %s</span></span></a></li>'
                 % (key, esc(name), " warm" if warm else "", n, esc(what)))
    h.append('</ul></nav>')
    if published:
        h.append('<p class="foot">A snapshot as of %s. It does not update by itself: ask Claude to publish the admin page '
                 'again, then put your site online again.<button type="button" data-lock>Lock</button></p>'
                 % esc(nice(TODAY.isoformat())))
    else:
        h.append('<p class="foot">Private. This page is a file on your computer and is not online. '
                 'To refresh it, ask Claude to show you the dashboard.</p>')
    h.append('</header><main id="main">')

    # ---- today
    sums = [(str(on_you), "waiting on you"), (str(len(open_now)), "open inquiries"),
            (str(len(this_year)), "booked for %d" % year),
            (cash(s, sum(price_of(c) for c in this_year)), "booked value, %d" % year),
            (cash(s, owed), "still to collect")]
    h.append('<section class="view" id="today" tabindex="-1"><h2>Today</h2><div class="sums">'
             + "".join('<div class="sum"><b>%s</b><span>%s</span></div>' % (esc(a), esc(b)) for a, b in sums) + '</div>')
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
    h.append('</section>')

    # ---- pipeline
    h.append('<section class="view" id="pipeline" tabindex="-1"><h2>Pipeline</h2><div class="pipe">')
    for st in STAGES[:-1]:
        group = sorted((c for c in everyone if c.get("stage") == st), key=lambda c: c.get("date") or "9999")
        h.append('<div class="col"><h3><span>%s</span><span>%d</span></h3>' % (esc(st), len(group)))
        if not group:
            h.append('<p class="none">Nobody here.</p>')
        for c in group:
            if c["id"] in flagged:
                tag = '<em>%s</em>' % ("Your turn" if c.get("ball") == "you" else "Follow up")
            elif st in OPEN:
                tag = '<em class="ok">Waiting on them</em>'
            else:
                tag = ""
            h.append('<div class="card%s"><b>%s</b><span>%s</span>%s%s</div>' % (
                " you" if c["id"] in flagged else "", esc(label(c)), esc(nice(c["date"]) if c.get("date") else "No date yet"),
                "<span>%s</span>" % esc(where(c)) if where(c) else "", tag))
        h.append('</div>')
    h.append('</div></section>')

    # ---- clients: everyone, in one table that can be searched and sorted
    h.append('<section class="view" id="clients" tabindex="-1"><h2>Clients</h2><p class="lede">%d client%s in total, %d marked lost.</p>'
             % (len(everyone), "" if len(everyone) == 1 else "s", lost))
    if not everyone:
        h.append('<p class="quiet">Nobody in the tracker yet.</p>')
    else:
        h.append('<div class="tools"><label for="q">Search</label><input id="q" type="search" autocomplete="off" '
                 'placeholder="A name, a venue, a stage"><span id="shown" aria-live="polite"></span></div>'
                 '<div class="scroll"><table id="everyone"><thead><tr><th aria-sort="ascending">Client</th><th data-num>Stage</th>'
                 '<th>Date</th><th>Where</th><th>Package</th><th class="r" data-num>Price</th><th class="r" data-num>Balance</th>'
                 '<th>Last contact</th></tr></thead><tbody>')
        for c in sorted(everyone, key=lambda c: full_names(c).lower()):
            m = c.get("money") or {}
            st = c.get("stage") or ""
            left = balance(c)
            reach = ", ".join(x for x in (c.get("email"), c.get("phone")) if x) if not published else ""
            if c["id"] in flagged:
                turn = '<em>%s</em>' % ("Your turn" if c.get("ball") == "you" else "Follow up")
            elif st in OPEN:
                turn = '<em class="ok">Waiting on them</em>'
            else:
                turn = ""
            h.append('<tr><td>%s%s</td><td data-v="%d">%s%s</td><td data-v="%s">%s</td><td>%s</td><td>%s</td>'
                     '<td class="r" data-v="%s">%s</td><td class="r" data-v="%s">%s</td><td data-v="%s">%s</td></tr>' % (
                         esc(full_names(c)), "<small>%s</small>" % esc(reach) if reach else "",
                         STAGES.index(st) if st in STAGES else len(STAGES), esc(st), turn,
                         esc(c.get("date") or ""), esc(nice(c["date"])) if c.get("date") else "",
                         esc(where(c)), esc(m.get("package") or ""),
                         esc(m.get("price") or ""), esc(cash(s, m["price"])) if m.get("price") else "",
                         esc(max(left, 0)) if m.get("price") else "",
                         esc(("Paid" if left <= 0 else cash(s, left))) if m.get("price") else "",
                         esc(c.get("last_contact") or ""), esc(nice(c["last_contact"])) if c.get("last_contact") else ""))
        h.append('</tbody></table></div>')
    h.append('</section>')

    # ---- booked dates
    h.append('<section class="view" id="dates" tabindex="-1"><h2>Booked dates</h2>')
    if not dated:
        h.append('<p class="quiet">No booked dates saved for %d or later.</p>' % year)
    else:
        h.append('<p class="lede">%d still to come.</p>' % len(upcoming))
        h.append('<div class="scroll"><table><thead><tr><th>Date</th><th>Client</th><th>Where</th><th>Package</th>'
                 '<th class="r">Price</th><th class="r">Balance</th></tr></thead><tbody>')
        month = None
        for c in dated:
            d = as_date(c["date"])
            if (d.year, d.month) != month:
                month = (d.year, d.month)
                h.append('<tr class="month"><td colspan="6">%s %d</td></tr>' % (MONTHS[d.month - 1].capitalize(), d.year))
            m = c.get("money") or {}
            left = balance(c)
            h.append('<tr><td class="nw">%s</td><td>%s</td><td>%s</td><td>%s</td><td class="r">%s</td><td class="r">%s</td></tr>' % (
                esc(nice(c["date"])), esc(label(c)), esc(where(c)), esc(m.get("package") or ""),
                esc(cash(s, m["price"]) if m.get("price") else ""),
                esc(("Paid" if left <= 0 else cash(s, left)) if m.get("price") else "")))
        h.append('</tbody></table></div>')
    h.append('</section>')

    # ---- money
    h.append('<section class="view" id="money" tabindex="-1"><h2>Money</h2><p class="lede">A record of what you have told Claude. '
             'Nothing here sends an invoice or takes a payment.</p>')
    years = sorted({as_date(c["date"]).year for c in with_date})
    if not years:
        h.append('<p class="quiet">No booked clients with a date yet.</p>')
    else:
        h.append('<h3 class="part">By year</h3><div class="scroll"><table><thead><tr><th>Year</th><th class="r">Booked</th>'
                 '<th class="r">Booked value</th><th class="r">Received</th><th class="r">Still to collect</th></tr></thead><tbody>')
        for y in years:
            group = [c for c in with_date if as_date(c["date"]).year == y]
            left = sum(balance(c) for c in group if price_of(c) and balance(c) > 0)
            h.append('<tr><td>%d</td><td class="r">%d</td><td class="r">%s</td><td class="r">%s</td><td class="r">%s</td></tr>'
                     % (y, len(group), esc(cash(s, sum(price_of(c) for c in group))),
                        esc(cash(s, sum(paid_of(c) for c in group))), esc(cash(s, left))))
        h.append('</tbody></table></div>')
    h.append('<h3 class="part">Who owes what</h3>')
    if not owing:
        h.append('<p class="quiet">Nobody has a balance to pay.</p>')
    else:
        h.append('<div class="scroll"><table><thead><tr><th>Client</th><th>Date</th><th>Package</th><th class="r">Price</th>'
                 '<th class="r">Paid</th><th class="r">Balance</th><th>Balance due</th></tr></thead><tbody>')
        for c in owing:
            m = c.get("money") or {}
            n = days_until(m.get("balance_due"))
            if n is None:
                due = '<em>No due date saved</em>'
            elif n < 0:
                due = '%s<em>Was due %s</em>' % (esc(nice(m["balance_due"])), esc(ago(-n)))
            else:
                due = '%s<small>%s</small>' % (esc(nice(m["balance_due"])), esc(ahead(n).capitalize()))
            h.append('<tr><td>%s</td><td class="nw">%s</td><td>%s</td><td class="r">%s</td><td class="r">%s</td><td class="r">%s</td><td class="nw">%s</td></tr>' % (
                esc(label(c)), esc(nice(c["date"])) if c.get("date") else "", esc(m.get("package") or ""),
                esc(cash(s, m["price"])), esc(cash(s, paid_of(c))), esc(cash(s, balance(c))), due))
        h.append('</tbody><tfoot><tr><td colspan="5">Still to collect</td><td class="r">%s</td><td></td></tr></tfoot></table></div>'
                 % esc(cash(s, owed)))
    h.append('</section></main></div>')
    return "\n".join(h), on_you


def cmd_dashboard(root):
    s = settings_of(root)
    everyone = load_all(root)
    body, on_you = build_views(s, everyone)
    page = ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<meta name="robots" content="noindex,nofollow"><title>%s clients</title><style>%s</style></head><body>\n%s\n'
            '<script>%sstart();</script></body></html>\n' % (esc(s["studio_name"] or "Studio"), CSS, body, SCRIPT))
    write_text(paths(root)["dashboard"], page)
    say("Wrote %s" % os.path.abspath(paths(root)["dashboard"]))
    say("%d clients. %d waiting on you." % (len(everyone), on_you))


# ---------------------------------------------------------------- the locked admin page

KDF_ROUNDS = 600000                       # PBKDF2-HMAC-SHA256 rounds; the page tells the browser the same number
LOCK_LABEL = "studio-crm admin v1"        # bound into the lock, so a page made for something else will not open
LOCK_MARK = '<meta name="generator" content="studio-crm locked page">'
PAD_TO = 65536                            # the locked data is padded up to a multiple of this many bytes
MIN_PASSPHRASE = 14
ENV_PASSPHRASE = "STUDIO_ADMIN_PASSPHRASE"
RULE_START, RULE_END = "# studio-crm admin page: start", "# studio-crm admin page: end"
HEADER_RULE = [RULE_START, "/admin/*", "  X-Robots-Tag: noindex, nofollow", "  Cache-Control: no-store", RULE_END]

LOCK_CSS = r"""
.lock{max-width:400px;margin:0 auto;padding:18vh 24px 60px}
.lock h1{font-size:32px;margin-bottom:26px}
.lock label{display:block;font-size:12px;letter-spacing:.12em;text-transform:uppercase;color:var(--soft);margin-bottom:8px}
.lock input{display:block;width:100%;font:inherit;font-size:16px;padding:12px 14px;border:1px solid var(--ink);border-radius:0;background:var(--paper);color:var(--ink)}
.lock button{display:block;width:100%;margin-top:14px;font:inherit;font-size:13px;letter-spacing:.12em;text-transform:uppercase;padding:14px;border:0;background:var(--ink);color:#fff;cursor:pointer}
.lock button[disabled]{opacity:.6;cursor:default}
#err{min-height:22px;margin-top:14px;color:var(--warm);font-size:14px}
.fine{margin-top:22px;color:var(--soft);font-size:13px}
"""

# The unlock step, in the browser's own built-in cryptography: PBKDF2-HMAC-SHA256 turns the passphrase
# into a 256-bit key, and AES-256-GCM opens the box only if that key is right. The key and the passphrase
# live in this tab's memory and nowhere else: nothing is saved, and nothing is sent.
LOCK_SCRIPT = r"""
(function(){
  var d=document,form=d.getElementById('unlock'),field=d.getElementById('pass'),go=d.getElementById('go'),err=d.getElementById('err');
  function bytes(s){var b=atob(s),a=new Uint8Array(b.length),i;for(i=0;i<b.length;i++)a[i]=b.charCodeAt(i);return a;}
  function wait(on){go.disabled=on;go.textContent=on?'Unlocking':'Unlock';}
  window.addEventListener('pageshow',function(e){if(e.persisted)location.reload();});
  if(!(window.crypto&&crypto.subtle&&window.TextEncoder)){
    err.textContent='This page only unlocks on a secure address (one that starts with https) in an up to date browser.';
    go.disabled=true;return;
  }
  form.addEventListener('submit',function(e){
    e.preventDefault();
    var pass=field.value.normalize('NFKC').replace(/^\s+|\s+$/g,''),enc=new TextEncoder();
    if(!pass)return;
    err.textContent='';wait(true);
    crypto.subtle.importKey('raw',enc.encode(pass),'PBKDF2',false,['deriveKey']).then(function(base){
      return crypto.subtle.deriveKey({name:'PBKDF2',hash:'SHA-256',salt:bytes(BOX.salt),iterations:BOX.rounds},base,{name:'AES-GCM',length:256},false,['decrypt']);
    }).then(function(key){
      return crypto.subtle.decrypt({name:'AES-GCM',iv:bytes(BOX.nonce),additionalData:enc.encode(BOX.label),tagLength:128},key,bytes(BOX.data));
    }).then(function(plain){
      field.value='';
      try{
        var inside=JSON.parse(new TextDecoder().decode(plain)),app=d.getElementById('app');
        app.innerHTML=inside.html;d.title=inside.title;
        d.getElementById('lock').hidden=true;app.hidden=false;
        start();
      }catch(x){wait(false);err.textContent='The page unlocked but could not be shown. Ask Claude to publish it again.';}
    },function(){
      wait(false);err.textContent='That passphrase did not unlock this page. Check it and try again.';field.select();
    });
  });
})();
"""


def read_passphrase():
    """The passphrase comes from the environment, from one line on standard input, or from a hidden prompt.
    It is never taken as a command argument, never printed and never written to any file."""
    import getpass
    import unicodedata
    given = os.environ.get(ENV_PASSPHRASE)
    if given is None and sys.stdin is None:
        given = ""
    if given is None and not sys.stdin.isatty():
        try:                                                   # do not wait for ever on a pipe nobody writes to
            import select
            waiting = select.select([sys.stdin], [], [], 5)[0]
        except (ImportError, OSError, ValueError):
            waiting = True                                     # no way to peek on this system: just read
        given = sys.stdin.readline().rstrip("\r\n") if waiting else ""
    if given is None:
        given = getpass.getpass("Passphrase for the admin page (what you type stays hidden): ")
        if getpass.getpass("Type it once more: ") != given:
            fail("the two did not match. Nothing was written.")
    given = unicodedata.normalize("NFKC", given).strip()
    if not given:
        fail("no passphrase was given. Run this in a terminal to be asked for one, or set %s for this one command. "
             "Nothing was written." % ENV_PASSPHRASE)
    if len(given) < MIN_PASSPHRASE:
        fail("that passphrase is too short. It needs at least %d characters, because anyone can download the locked "
             "page and try guesses. For a good one, run: crm.py passphrase. Nothing was written." % MIN_PASSPHRASE)
    if len(set(given)) < 6:
        fail("that passphrase repeats too few characters to be safe. For a good one, run: crm.py passphrase. "
             "Nothing was written.")
    return given


def lock_box(plain, passphrase):
    """Lock some bytes with a passphrase. Standard parts only: PBKDF2-HMAC-SHA256 for the key and AES-256-GCM
    for the lock, with a fresh random salt and nonce every time."""
    import base64
    import hashlib
    import secrets
    import gcm
    if not gcm.self_test():
        fail("the encryption check did not pass on this computer, so nothing was locked or written. "
             "Run: python3 gcm.py (it sits beside crm.py) and report what it prints.")
    salt, nonce = secrets.token_bytes(16), secrets.token_bytes(12)
    key = hashlib.pbkdf2_hmac("sha256", passphrase.encode("utf-8"), salt, KDF_ROUNDS, 32)
    data = gcm.encrypt(key, nonce, plain, LOCK_LABEL.encode("utf-8"))

    def b64(raw):
        return base64.b64encode(raw).decode("ascii")

    return {"label": LOCK_LABEL, "rounds": KDF_ROUNDS, "salt": b64(salt), "nonce": b64(nonce), "data": b64(data)}


def locked_page(s, everyone, passphrase):
    """The whole admin page: an unlock screen in plain sight and everything else locked."""
    body, _ = build_views(s, [public_copy(c, n) for n, c in enumerate(everyone, 1)], published=True)
    inside = {"title": "%s clients" % (s["studio_name"] or "Studio"), "html": body, "pad": ""}
    size = len(json.dumps(inside, ensure_ascii=False).encode("utf-8"))
    inside["pad"] = " " * (-size % PAD_TO)                     # so the file size says little about how many clients
    box = lock_box(json.dumps(inside, ensure_ascii=False).encode("utf-8"), passphrase)
    policy = "default-src 'none'; img-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">\n'
            '<meta name="robots" content="noindex, nofollow">\n' + LOCK_MARK + '\n'
            '<meta name="referrer" content="no-referrer">\n<meta http-equiv="Content-Security-Policy" content="' + policy + '">\n'
            '<link rel="icon" href="data:,">\n<title>Studio admin</title><style>' + CSS + LOCK_CSS + '</style></head><body>\n'
            '<main class="lock" id="lock"><h1>Studio admin</h1>\n'
            '<form id="unlock"><input type="text" autocomplete="username" value="Studio admin" readonly hidden><label for="pass">Passphrase</label>'
            '<input id="pass" type="password" autocomplete="current-password" autocapitalize="off" autocorrect="off" spellcheck="false" required>'
            '<button type="submit" id="go">Unlock</button><p id="err" role="alert"></p></form>\n'
            '<noscript><p class="fine">This page needs JavaScript switched on to unlock.</p></noscript>\n'
            '<p class="fine">A private page. What you type here stays in this browser: it is not sent anywhere and not remembered.</p></main>\n'
            '<div id="app" hidden></div>\n'
            '<script>var BOX=' + json.dumps(box) + ';' + SCRIPT + LOCK_SCRIPT + '</script></body></html>\n')


def site_folder(path):
    """The folder that gets published: the one with index.html in it. A website project folder is fine too;
    its site folder is used."""
    here = os.path.abspath(path)
    if not os.path.isdir(here):
        fail("there is no folder at %s." % here)
    inner = os.path.join(here, "site")
    if not os.path.isfile(os.path.join(here, "index.html")) and os.path.isfile(os.path.join(inner, "index.html")):
        here = inner
    if not os.path.isfile(os.path.join(here, "index.html")):
        fail("%s does not look like a website folder: there is no index.html in it. Give the folder that gets published." % here)
    return here


def read_text(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def without_rule(text):
    """Take our marked lines back out of a _headers or robots.txt file. Returns (text, whether any were there)."""
    lines = text.split("\n")
    out, skipping, found, last = [], False, False, False
    for i, line in enumerate(lines):
        if line.strip() == RULE_START:
            skipping = found = True
            continue
        if skipping:
            if line.strip() == RULE_END:
                skipping = False
                last = not any(x.strip() for x in lines[i + 1:])
            continue
        out.append(line)
    if skipping:
        return text, False                                     # no end marker: someone edited it, leave it alone
    cleaned = "\n".join(out)
    if found and last:
        cleaned = cleaned.rstrip("\n") + "\n"
    return cleaned, found


def add_rules(site):
    """Ask search engines to stay away from /admin/, once, in the files this site already has."""
    done = []
    path = os.path.join(site, "_headers")
    if os.path.isfile(path):
        text = read_text(path)
        if RULE_START in text:
            done.append("_headers already tells search engines and caches to leave /admin/ alone.")
        elif re.search(r"(?m)^/admin(/\*?)?\s*$", text):
            done.append("_headers already has its own rule for /admin, so it was left as it is.")
        else:
            write_text(path, (text.rstrip("\n") + "\n\n" if text.strip() else "") + "\n".join(HEADER_RULE) + "\n")
            done.append("Added a rule to _headers: search engines are told not to list /admin/, and browsers not to keep a copy.")
    else:
        done.append("There is no _headers file in this site, so the page relies on its own do-not-list tag.")
    path = os.path.join(site, "robots.txt")
    if os.path.isfile(path):
        text = read_text(path)
        if RULE_START in text or re.search(r"(?im)^\s*Disallow:\s*/admin/?\s*$", text):
            done.append("robots.txt already keeps crawlers out of /admin/.")
        else:
            lines = text.split("\n")
            star = [i for i, line in enumerate(lines) if re.match(r"(?i)\s*User-agent:\s*\*\s*$", line)]
            if star:
                lines[star[0] + 1:star[0] + 1] = [RULE_START, "Disallow: /admin/", RULE_END]
                text = "\n".join(lines)
            else:
                text = (text.rstrip("\n") + "\n\n" if text.strip() else "") + "\n".join(
                    [RULE_START, "User-agent: *", "Disallow: /admin/", RULE_END]) + "\n"
            write_text(path, text)
            done.append("Added Disallow: /admin/ to robots.txt.")
    return done


def remove_rules(site):
    done = []
    for name in ("_headers", "robots.txt"):
        path = os.path.join(site, name)
        if os.path.isfile(path):
            cleaned, found = without_rule(read_text(path))
            if found:
                write_text(path, cleaned)
                done.append("Took the /admin/ rule back out of %s." % name)
    return done


def save_setting(root, **changes):
    """Change keys in the saved settings without touching the rest. A value of None removes the key."""
    path = paths(root)["settings"]
    s = read_json(path, {}) or {}
    for k, v in changes.items():
        if v is None:
            s.pop(k, None)
        else:
            s[k] = v
    write_json(path, s)


def cmd_publish(root, site=None, force=False):
    s = settings_of(root)
    if not (site or s.get("admin_site")):
        fail("say which website folder the admin page goes in: crm.py publish <folder> --site <website folder>")
    site = site_folder(site or s["admin_site"])
    here = os.path.abspath(root)
    try:
        overlap = os.path.commonpath([here, site]) in (here, site)
    except ValueError:
        overlap = False                                        # different drives
    if overlap:
        fail("the tracker and the website folder overlap. The tracker must stay outside the website folder; "
             "only the locked page goes in. Nothing was written.")
    folder = os.path.join(site, "admin")
    page = os.path.join(folder, "index.html")
    if os.path.exists(folder) and not os.path.isdir(folder):
        fail("%s exists and is not a folder. Nothing was written." % folder)
    if os.path.isfile(page) and LOCK_MARK not in read_text(page) and not force:
        fail("%s already exists and was not made by this tool, so it was left alone. If it is safe to replace, "
             "run the same command again with --force." % page)
    everyone = load_all(root)
    passphrase = read_passphrase()
    text = locked_page(s, everyone, passphrase)
    passphrase = None
    os.makedirs(folder, exist_ok=True)
    write_text(page, text)
    notes = add_rules(site)
    save_setting(root, admin_site=site, admin_published=TODAY.isoformat())
    say("Wrote the locked admin page: %s" % page)
    say("It is a snapshot as of %s, %d client%s. It holds names, dates, venues, stages, packages, prices and balances. "
        "Email addresses, phone numbers, messages and notes are not in it." % (nice(TODAY.isoformat()), len(everyone), "" if len(everyone) == 1 else "s"))
    for line in notes:
        say(line)
    say("It goes online the next time this site is published, at /admin/ on the site's address. It is not in the menu "
        "or the sitemap; keep it that way.")
    say("The passphrase is saved nowhere by this tool. If it is lost it cannot be recovered: publish again with a new one.")
    say("It does not update by itself. After changes, run publish again and put the site online again.")


def cmd_unpublish(root, site=None):
    s = settings_of(root)
    if not (site or s.get("admin_site")):
        fail("no admin page is recorded for this tracker. If one exists, say where: crm.py unpublish <folder> --site <website folder>")
    site = site_folder(site or s["admin_site"])
    folder = os.path.join(site, "admin")
    page = os.path.join(folder, "index.html")
    if os.path.isfile(page):
        if LOCK_MARK not in read_text(page):
            fail("%s was not made by this tool, so it was left alone." % page)
        os.remove(page)
        try:
            os.rmdir(folder)
        except OSError:
            pass                                               # other files live there; leave them
        say("Removed %s" % page)
    else:
        say("There was no admin page in %s." % site)
    for line in remove_rules(site):
        say(line)
    save_setting(root, admin_site=None, admin_published=None)
    say("The copy that is already online stays there until this site is published again. Do that now to take it down.")


def cmd_passphrase(words=6):
    import secrets
    from words import WORDS
    if not 5 <= words <= 10:
        fail("ask for between 5 and 10 words.")
    say("-".join(secrets.choice(WORDS) for _ in range(words)))
    say("")
    say("%d words picked at random. Save it in a password manager now: this tool keeps no copy, and a lost passphrase "
        "cannot be recovered (you would publish the admin page again with a new one)." % words)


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
    if s.get("admin_published"):
        say("Admin page: a locked snapshot from %s is in %s. It does not update by itself; publish again after changes."
            % (nice(s["admin_published"]), s.get("admin_site", "the website folder")))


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
    p = sub.add_parser("publish"); p.add_argument("folder"); p.add_argument("--site"); p.add_argument("--force", action="store_true")
    p = sub.add_parser("unpublish"); p.add_argument("folder"); p.add_argument("--site")
    p = sub.add_parser("passphrase"); p.add_argument("--words", type=int, default=6)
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
    if c == "publish":
        return cmd_publish(a.folder, a.site, a.force)
    if c == "unpublish":
        return cmd_unpublish(a.folder, a.site)
    if c == "passphrase":
        return cmd_passphrase(a.words)
    say(__doc__)
    sys.exit(1)


if __name__ == "__main__":
    main(sys.argv)
