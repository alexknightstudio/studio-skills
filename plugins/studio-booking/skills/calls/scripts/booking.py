#!/usr/bin/env python3
"""Booking page for the Studio Booking skill. Standard library only. It makes no network connections
and it never sends email. Who booked (names, emails, notes) stays in one private folder on this
computer. Only open times go into the page that is published.

  booking.py init <folder> ["Studio name"]       make the private booking folder (never inside a website folder)
  booking.py set <folder> <key> <value> [...]    change a setting: studio_name, email, timezone (like
                                                 America/New_York), call_minutes, buffer_minutes, step_minutes,
                                                 days_ahead, notice_hours, max_per_day, where (phone or video),
                                                 video_link, sign_off, reply_promise, date_label, headline, kicker,
                                                 intro, menu_label, remind_minutes, skip_wedding_days (yes or no)
  booking.py hours <folder> <days> <times|off>   weekly call hours, for example:  hours . mon-thu 10:00-12:00 14:00-17:00
                                                 or:  hours . fri off
  booking.py block <folder> <date> [<to date>] [HH:MM-HH:MM] ["why"]
                                                 no calls that day, those days, or in that part of one day
  booking.py unblock <folder> <date>             remove every block that covers that date
  booking.py open <folder> [--days N]            the open times, in the studio's time
  booking.py page <folder> --site <website folder> [--name book-a-call] [--force]
                                                 write book-a-call.html and call-requested.html into a website,
                                                 wearing its header, footer and brand
  booking.py page <folder> --standalone <new folder> [--send mailto|netlify|url] [--action URL] [--home URL]
                                                 write a self-contained page for a site this skill cannot edit
  booking.py page <folder>                       write the same page again
  booking.py link <folder> on|off                add or remove a "Book a call" link in the website's menus
  booking.py confirm <folder> --name "..." --email "..." --time "..." [--partner --phone --date --note
                                                 --their-tz --force]   confirm a request: the time comes off the
                                                 page, and two calendar files are written
  booking.py move <folder> <call> --time "..." [--force]    reschedule a confirmed call
  booking.py cancel <folder> <call> ["why"]      cancel a call; the time opens again
  booking.py list <folder> [--all]               upcoming calls
  booking.py show <folder> <call>                everything on one call
  booking.py published <folder>                  note that the site went online again just now
  booking.py status <folder>                     settings, hours, the page, and whether it needs publishing

--time takes the request as it arrived (it holds a time like 2027-03-02T20:00Z), or the studio's own
time as "2027-03-02 15:00" or "2027-03-02 3:00 pm". Dates are YYYY-MM-DD.
<call> is the call's id, or any part of a name or email that matches exactly one upcoming call.
"""
import argparse
import datetime
import html
import json
import os
import re
import sys

try:
    import zoneinfo
except ImportError:      # Python older than 3.9
    zoneinfo = None

UTC = datetime.timezone.utc
NOW = datetime.datetime.now(UTC).replace(second=0, microsecond=0)
DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]
STOCK_DAYS = 180          # the page carries this many days of times, so it keeps working between publishes
MARK = 'name="generator" content="studio-booking page"'
DEFAULTS = {
    "studio_name": "",
    "email": "",
    "timezone": "",
    "call_minutes": 30,
    "buffer_minutes": 15,
    "step_minutes": 30,
    "days_ahead": 21,
    "notice_hours": 24,
    "max_per_day": 0,
    "where": "",
    "video_link": "",
    "sign_off": "",
    "reply_promise": "",
    "date_label": "Wedding date",
    "headline": "Book a call",
    "kicker": "Let's talk",
    "intro": "",
    "menu_label": "Book a call",
    "remind_minutes": 15,
    "skip_wedding_days": True,
    "hours": {},
    "blocks": [],
    "page": {},
}
NUMBERS = {"call_minutes": (5, 240), "buffer_minutes": (0, 240), "step_minutes": (5, 240), "days_ahead": (1, 120),
           "notice_hours": (0, 336), "max_per_day": (0, 40), "remind_minutes": (0, 1440)}
TEXTS = ("studio_name", "email", "video_link", "sign_off", "reply_promise", "date_label", "headline", "kicker",
         "intro", "menu_label")


def say(*a):
    print(*a)


def fail(msg):
    print("Stopped: " + msg)
    sys.exit(1)


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")


def esc(v):
    return html.escape(str(v if v is not None else ""), quote=True)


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


def read_text(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def write_text(path, text, newline=None):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8", newline=newline) as f:
        f.write(text)


# ---------------------------------------------------------------- the private folder

def paths(root):
    return {"settings": os.path.join(root, ".studio", "booking.json"), "calls": os.path.join(root, "calls")}


def is_site_folder(root):
    """True when this folder, or one above it, is a website project. Who booked never goes there."""
    here = os.path.abspath(root)
    if os.path.isdir(os.path.join(here, "site")):
        return True
    for level in range(5):
        if os.path.isfile(os.path.join(here, ".studio", "state.json")):
            return True
        if level < 2 and os.path.isfile(os.path.join(here, "index.html")):
            return True
        up = os.path.dirname(here)
        if up == here:
            break
        here = up
    return False


def inside(child, parent):
    child, parent = os.path.realpath(child), os.path.realpath(parent)
    return child == parent or child.startswith(parent.rstrip(os.sep) + os.sep)


def settings_of(root):
    s = read_json(paths(root)["settings"])
    if s is None:
        fail("no booking folder here yet. Run: booking.py init <folder>")
    out = json.loads(json.dumps(DEFAULTS))
    out.update(s)
    return out


def save_settings(root, s):
    write_json(paths(root)["settings"], s)


def zone_of(s):
    if not s.get("timezone"):
        fail("no time zone saved yet. Set it first, for example: booking.py set <folder> timezone America/New_York")
    return load_zone(s["timezone"])


def load_zone(name):
    if zoneinfo is None:
        fail("this needs Python 3.9 or newer (yours is %d.%d)." % sys.version_info[:2])
    try:
        return zoneinfo.ZoneInfo(name)
    except Exception:
        hint = ""
        try:
            zoneinfo.ZoneInfo("Europe/London")
        except Exception:
            hint = (" This computer has no time zone list. On Windows, install Python's own one once with:"
                    "  py -m pip install tzdata")
        fail("'%s' is not a time zone name I can use. Use the Region/City form, like America/New_York, "
             "America/Chicago, America/Los_Angeles or Europe/London.%s" % (name, hint))


def computer_zone():
    try:
        link = os.path.realpath("/etc/localtime")
        if "zoneinfo/" in link:
            return link.split("zoneinfo/", 1)[1]
    except OSError:
        pass
    return ""


def city_of(tzname):
    return tzname.split("/")[-1].replace("_", " ")


# ---------------------------------------------------------------- dates and times

def parse_date(text):
    m = re.match(r"^\s*(\d{4})-(\d{1,2})-(\d{1,2})\s*$", str(text or ""))
    if not m:
        return None
    try:
        return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def parse_clock(text):
    """'15:00', '3pm', '3:30 pm' -> minutes after midnight, or None."""
    m = re.match(r"^\s*(\d{1,2})(?::(\d{2}))?\s*([ap]\.?m\.?)?\s*$", str(text or ""), re.I)
    if not m:
        return None
    hour, minute, half = int(m.group(1)), int(m.group(2) or 0), (m.group(3) or "").lower().replace(".", "")
    if half:
        if not 1 <= hour <= 12:
            return None
        hour = hour % 12 + (12 if half == "pm" else 0)
    if hour > 24 or minute > 59 or (hour == 24 and minute):
        return None
    return hour * 60 + minute


def clock(minutes):
    hour, minute = divmod(minutes, 60)
    return "%d:%02d %s" % (hour % 12 or 12, minute, "am" if hour % 24 < 12 else "pm")


def to_utc(day, minutes, zone):
    """A wall-clock time in the studio's zone -> UTC. None when the clock skips that time (daylight saving)."""
    naive = datetime.datetime(day.year, day.month, day.day) + datetime.timedelta(minutes=minutes)
    local = naive.replace(tzinfo=zone)
    back = local.astimezone(UTC).astimezone(zone).replace(tzinfo=None)
    if back != naive:
        return None
    return local.astimezone(UTC)


def iso(dt):
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%MZ")


def from_iso(text):
    return datetime.datetime.strptime(text, "%Y-%m-%dT%H:%MZ").replace(tzinfo=UTC)


def nice_day(d):
    return "%s, %s %d, %d" % (DAY_NAMES[d.weekday()][:3], MONTHS[d.month - 1][:3], d.day, d.year)


def long_day(d):
    return "%s, %s %d" % (DAY_NAMES[d.weekday()], MONTHS[d.month - 1], d.day)


def nice_time(dt, zone, with_zone=True):
    """UTC -> 'Tue, Mar 2, 2027, 3:00 PM EST' in the given zone (the same shape a browser writes)."""
    local = dt.astimezone(zone)
    text = "%s, %d:%02d %s" % (nice_day(local.date()), local.hour % 12 or 12, local.minute, "AM" if local.hour < 12 else "PM")
    if with_zone:
        text += " " + (local.tzname() or "")
    return text.strip()


def parse_when(text, zone):
    """The --time value: a request as it arrived (holds 2027-03-02T20:00Z), or the studio's own time."""
    text = str(text or "")
    m = re.search(r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2})(?::\d{2})?Z", text)
    if m:
        return from_iso(m.group(1) + "Z")
    m = re.match(r"^\s*(\d{4}-\d{1,2}-\d{1,2})[ T]+(.+?)\s*$", text)
    day = parse_date(m.group(1)) if m else None
    minutes = parse_clock(m.group(2)) if m else None
    if day is None or minutes is None:
        fail("could not read the time '%s'. Use the studio's time as \"YYYY-MM-DD HH:MM\", or paste the time "
             "from the request (it holds something like 2027-03-02T20:00Z)." % text)
    when = to_utc(day, minutes, zone)
    if when is None:
        fail("%s at %s does not exist in %s: the clocks change then. Pick another time." % (nice_day(day), clock(minutes), zone.key))
    return when


# ---------------------------------------------------------------- calls

def load_calls(root):
    folder, out = paths(root)["calls"], []
    if os.path.isdir(folder):
        for name in sorted(os.listdir(folder)):
            if name.endswith(".json"):
                c = read_json(os.path.join(folder, name))
                if isinstance(c, dict) and c.get("id") and c.get("start"):
                    out.append(c)
    out.sort(key=lambda c: c["start"])
    return out


def save_call(root, c):
    write_json(os.path.join(paths(root)["calls"], c["id"] + ".json"), c)


def active(calls):
    return [c for c in calls if c.get("status") == "confirmed"]


def call_span(c):
    start = from_iso(c["start"])
    return start, start + datetime.timedelta(minutes=int(c.get("minutes") or 30))


def find_call(root, query, upcoming_only=True):
    calls = load_calls(root)
    q = str(query).strip().lower()
    exact = [c for c in calls if c["id"] == q]
    if exact:
        return exact[0]
    pool = [c for c in calls if c.get("status") == "confirmed" and (not upcoming_only or call_span(c)[1] >= NOW)]
    hits = [c for c in pool if q and (q in c["id"] or q in (c.get("name") or "").lower()
                                      or q in (c.get("partner") or "").lower() or q in (c.get("email") or "").lower())]
    if len(hits) == 1:
        return hits[0]
    if not hits:
        fail("no upcoming call matches '%s'. See them all with: booking.py list <folder>" % query)
    fail("'%s' matches more than one call: %s. Use the id." % (query, ", ".join(c["id"] for c in hits)))


def who(c):
    return c["name"] + (" and " + c["partner"] if c.get("partner") else "")


def log(c, what):
    c.setdefault("history", []).append({"date": NOW.strftime("%Y-%m-%d"), "what": what})


# ---------------------------------------------------------------- open times

def wedding_days(root, s):
    """Dates already booked in a Client Tracker kept in the same private folder. Read only."""
    days = {}
    folder = os.path.join(root, "clients")
    if not s.get("skip_wedding_days") or not os.path.isdir(folder):
        return days
    for name in os.listdir(folder):
        if not name.endswith(".json"):
            continue
        try:
            with open(os.path.join(folder, name), encoding="utf-8") as f:
                c = json.load(f)
        except (ValueError, OSError):
            continue
        if isinstance(c, dict) and c.get("stage") == "booked" and parse_date(c.get("date")):
            days[c["date"]] = True
    return days


def day_blocks(s, day):
    """(whole day blocked?, [(start minute, end minute)] blocked parts) for one date."""
    whole, parts = False, []
    for b in s.get("blocks", []):
        first, last = parse_date(b.get("from")), parse_date(b.get("to") or b.get("from"))
        if not first or not last or not first <= day <= last:
            continue
        if b.get("start") and b.get("end"):
            parts.append((parse_clock(b["start"]), parse_clock(b["end"])))
        else:
            whole = True
    return whole, parts


def slots_for(root, s, first_day, days, calls=None, ignore=None):
    """Every open start time from first_day for that many days, as UTC datetimes."""
    zone = zone_of(s)
    calls = active(load_calls(root) if calls is None else calls)
    if ignore:
        calls = [c for c in calls if c["id"] != ignore]
    length = datetime.timedelta(minutes=int(s["call_minutes"]))
    gap = datetime.timedelta(minutes=int(s["buffer_minutes"]))
    busy = [(a - gap, b + gap) for a, b in (call_span(c) for c in calls)]
    per_day = {}
    for c in calls:
        key = call_span(c)[0].astimezone(zone).date()
        per_day[key] = per_day.get(key, 0) + 1
    weddings = wedding_days(root, s)
    out, seen = [], set()
    for n in range(days):
        day = first_day + datetime.timedelta(days=n)
        windows = s.get("hours", {}).get(DAYS[day.weekday()]) or []
        if not windows or day.isoformat() in weddings:
            continue
        if s.get("max_per_day") and per_day.get(day, 0) >= int(s["max_per_day"]):
            continue
        whole, parts = day_blocks(s, day)
        if whole:
            continue
        for a, b in windows:
            start, end = parse_clock(a), parse_clock(b)
            if start is None or end is None:
                continue
            t = start
            while t + int(s["call_minutes"]) <= end:
                clear = all(not (t < pe and t + int(s["call_minutes"]) > ps) for ps, pe in parts if ps is not None and pe is not None)
                when = to_utc(day, t, zone) if clear else None
                if when is not None and when not in seen and all(not (when < be and when + length > bs) for bs, be in busy):
                    seen.add(when)
                    out.append(when)
                t += int(s["step_minutes"])
    out.sort()
    return out


def today_in(zone):
    return NOW.astimezone(zone).date()


def bookable(root, s, days=None, ignore=None):
    """Open times a visitor could pick right now: after the notice period, within days_ahead."""
    zone = zone_of(s)
    days = int(days or s["days_ahead"])
    earliest = NOW + datetime.timedelta(hours=float(s["notice_hours"]))
    latest = NOW + datetime.timedelta(days=days)
    return [t for t in slots_for(root, s, today_in(zone), days + 2, ignore=ignore) if earliest <= t <= latest]


def why_not_open(root, s, when, ignore=None):
    """A plain reason a time cannot be booked, or '' when it is open."""
    zone = zone_of(s)
    local = when.astimezone(zone)
    day, minute = local.date(), local.hour * 60 + local.minute
    if when < NOW:
        return "that time has already passed"
    length = datetime.timedelta(minutes=int(s["call_minutes"]))
    gap = datetime.timedelta(minutes=int(s["buffer_minutes"]))
    for c in active(load_calls(root)):
        if c["id"] == ignore:
            continue
        a, b = call_span(c)
        if when < b and when + length > a:
            return "it is taken (%s, %s)" % (who(c), nice_time(a, zone))
        if when < b + gap and when + length > a - gap:
            return "it is inside the %d minute gap around %s at %s" % (s["buffer_minutes"], who(c), nice_time(a, zone))
    if day.isoformat() in wedding_days(root, s):
        return "a wedding is booked that day in the client tracker"
    whole, parts = day_blocks(s, day)
    if whole:
        return "%s is blocked" % nice_day(day)
    for ps, pe in parts:
        if ps is not None and pe is not None and minute < pe and minute + int(s["call_minutes"]) > ps:
            return "%s to %s is blocked that day" % (clock(ps), clock(pe))
    windows = s.get("hours", {}).get(DAYS[day.weekday()]) or []
    if not any(parse_clock(a) <= minute and minute + int(s["call_minutes"]) <= parse_clock(b) for a, b in windows):
        return "it is outside the call hours for %ss" % DAY_NAMES[day.weekday()]
    if s.get("max_per_day"):
        count = sum(1 for c in active(load_calls(root)) if c["id"] != ignore and call_span(c)[0].astimezone(zone).date() == day)
        if count >= int(s["max_per_day"]):
            return "%s already has %d call(s), the most you allow in a day" % (nice_day(day), count)
    if when not in slots_for(root, s, day, 1, ignore=ignore):
        return "it is not one of the start times on the page"
    return ""


# ---------------------------------------------------------------- setup commands

OWNER_README = """This folder holds your call bookings. It is private.

  calls/      one file per confirmed call, and the calendar files that go with it.
  .studio/    your call hours and settings.

It was made by the Studio Booking skill for Claude. Names and emails in here stay on this computer.
Only your open times go into the page on your website. Never copy this folder into a website folder
or upload it with your site, and include it in whatever backs up your photos.
"""


def cmd_init(root, studio=None):
    if is_site_folder(root):
        fail("this is a website folder, or sits inside one. Who booked a call must never be kept with a site that "
             "gets published. Use a separate folder beside the website folder, for example ../studio-calls "
             "(or your client tracker folder, if you keep one), and run init there.")
    p = paths(root)
    fresh = not os.path.isfile(p["settings"])
    s = json.loads(json.dumps(DEFAULTS))
    s.update(read_json(p["settings"], {}) or {})
    if studio:
        s["studio_name"] = studio
    os.makedirs(p["calls"], exist_ok=True)
    save_settings(root, s)
    ignore = os.path.join(root, ".gitignore")
    if not os.path.exists(ignore):
        write_text(ignore, "# Private client data. Nothing in this folder should ever be committed or uploaded.\n*\n")
    readme = os.path.join(root, "README.txt")
    if not os.path.exists(readme):
        write_text(readme, OWNER_README)
    say("%s the booking folder in %s" % ("Made" if fresh else "Kept", os.path.abspath(root)))
    say("Confirmed calls go in calls/, settings in .studio/booking.json. This folder is private and stays on this computer.")
    if os.path.isdir(os.path.join(root, "clients")):
        say("A client tracker lives here too. Days with a booked wedding in it are kept free of calls.")
    if not s["timezone"]:
        guess = computer_zone()
        say("No time zone saved yet.%s Set it with: booking.py set <folder> timezone <Region/City>"
            % (" This computer is set to %s; ask before using it." % guess if guess else ""))
    if not s["hours"]:
        say("No call hours saved yet. Add them with: booking.py hours <folder> mon-thu 10:00-12:00 14:00-17:00")


def cmd_set(root, pairs):
    s = settings_of(root)
    if not pairs or len(pairs) % 2:
        fail("give settings as pairs: set <folder> <key> <value> [<key> <value> ...]")
    for key, value in zip(pairs[::2], pairs[1::2]):
        key, value = key.strip().lower(), str(value).strip()
        if key == "timezone":
            load_zone(value)
            s[key] = value
        elif key in NUMBERS:
            low, high = NUMBERS[key]
            if not re.match(r"^\d+$", value) or not low <= int(value) <= high:
                fail("%s needs a whole number from %d to %d." % (key, low, high))
            s[key] = int(value)
        elif key == "where":
            if value.lower() not in ("phone", "video"):
                fail("where is phone or video.")
            s[key] = value.lower()
        elif key == "skip_wedding_days":
            if value.lower() not in ("yes", "no", "true", "false", "on", "off"):
                fail("skip_wedding_days is yes or no.")
            s[key] = value.lower() in ("yes", "true", "on")
        elif key in TEXTS:
            if key == "email" and value and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", value):
                fail("'%s' does not look like an email address." % value)
            if key == "video_link" and value and not re.match(r"^https://\S+$", value):
                fail("the video link should start with https://")
            s[key] = value
        else:
            fail("'%s' is not a setting. Run booking.py help to see them." % key)
        say("%s: %s" % (key, s[key] if s[key] != "" else "(empty)"))
    if int(s["step_minutes"]) > int(s["call_minutes"]) + int(s["buffer_minutes"]) + 240:
        fail("step_minutes is far larger than the call. Check the numbers.")
    save_settings(root, s)
    refresh_page(root, s)


def read_days(text):
    out = []
    for part in str(text).lower().replace(" ", "").split(","):
        if part in ("weekdays", "everyday", "daily", "weekends"):
            out += {"weekdays": DAYS[:5], "weekends": DAYS[5:]}.get(part, DAYS)
            continue
        ends = [e[:3] for e in part.split("-")]
        if not all(e in DAYS for e in ends) or len(ends) > 2:
            fail("could not read the days '%s'. Use mon, tue, wed, thu, fri, sat, sun, a range like mon-thu, "
                 "or a list like mon,wed,fri." % text)
        if len(ends) == 1:
            out.append(ends[0])
        else:
            a, b = DAYS.index(ends[0]), DAYS.index(ends[1])
            out += DAYS[a:b + 1] if a <= b else DAYS[a:] + DAYS[:b + 1]
    return out


def read_range(text):
    m = re.match(r"^\s*(.+?)\s*(?:-|to)\s*(.+?)\s*$", str(text))
    a, b = (parse_clock(m.group(1)), parse_clock(m.group(2))) if m else (None, None)
    if a is None or b is None or b <= a:
        fail("could not read the hours '%s'. Use start-end on a 24 hour clock, like 10:00-12:00." % text)
    return a, b


def hhmm(minutes):
    return "%02d:%02d" % divmod(minutes, 60)


def cmd_hours(root, days, ranges):
    s = settings_of(root)
    which = read_days(days)
    if not ranges:
        fail("say the hours, like 10:00-12:00 14:00-17:00, or off.")
    if len(ranges) == 1 and ranges[0].lower() in ("off", "none", "closed"):
        windows = []
    else:
        spans = sorted(read_range(r) for r in ranges)
        for (a1, b1), (a2, b2) in zip(spans, spans[1:]):
            if a2 < b1:
                fail("two of those hour ranges overlap.")
        short = [sp for sp in spans if sp[1] - sp[0] < int(s["call_minutes"])]
        if short:
            fail("%s-%s is shorter than one %d minute call." % (hhmm(short[0][0]), hhmm(short[0][1]), s["call_minutes"]))
        windows = [[hhmm(a), hhmm(b)] for a, b in spans]
    for d in which:
        s["hours"][d] = windows
    save_settings(root, s)
    say_hours(s)
    refresh_page(root, s)


def say_hours(s):
    if not any(s["hours"].get(d) for d in DAYS):
        say("Call hours: none saved yet.")
        return
    say("Call hours (%s time):" % (city_of(s["timezone"]) if s.get("timezone") else "studio"))
    for d, name in zip(DAYS, DAY_NAMES):
        w = s["hours"].get(d) or []
        say("  %-10s %s" % (name, ", ".join("%s to %s" % (clock(parse_clock(a)), clock(parse_clock(b))) for a, b in w) if w else "no calls"))


def cmd_block(root, args):
    s = settings_of(root)
    dates, part, why = [], None, ""
    for a in args:
        if parse_date(a):
            dates.append(parse_date(a))
        elif re.match(r"^\s*\d{1,2}(:\d{2})?\s*([ap]m)?\s*(-|to)\s*\d", a, re.I):
            part = read_range(a)
        elif a.lower() != "to":
            why = (why + " " + a).strip()
    if not dates or len(dates) > 2:
        fail("say the date as YYYY-MM-DD, or two dates for a stretch of days.")
    first, last = dates[0], dates[-1]
    if last < first:
        fail("the second date is before the first.")
    if part and first != last:
        fail("a part-day block is for one date. Block whole days for a stretch.")
    b = {"from": first.isoformat(), "to": last.isoformat(), "why": why}
    if part:
        b["start"], b["end"] = hhmm(part[0]), hhmm(part[1])
    s["blocks"] = [x for x in s["blocks"] if x != b] + [b]
    s["blocks"].sort(key=lambda x: (x["from"], x.get("start", "")))
    save_settings(root, s)
    say("Blocked: %s%s%s%s." % (nice_day(first), " to " + nice_day(last) if last != first else "",
                               ", %s to %s" % (clock(part[0]), clock(part[1])) if part else "", " (%s)" % why if why else ""))
    zone = zone_of(s) if s.get("timezone") else None
    if zone:
        hit = [c for c in active(load_calls(root)) if first <= call_span(c)[0].astimezone(zone).date() <= last and call_span(c)[1] >= NOW]
        if part:
            hit = [c for c in hit if why_not_blocked_part(c, zone, part)]
        for c in hit:
            say("Already confirmed in that time: %s, %s (id: %s). Blocking does not move it; use move or cancel."
                % (who(c), nice_time(call_span(c)[0], zone), c["id"]))
    refresh_page(root, s)


def why_not_blocked_part(c, zone, part):
    local = call_span(c)[0].astimezone(zone)
    minute = local.hour * 60 + local.minute
    return minute < part[1] and minute + int(c.get("minutes") or 30) > part[0]


def cmd_unblock(root, date):
    s = settings_of(root)
    day = parse_date(date)
    if not day:
        fail("say the date as YYYY-MM-DD.")
    keep = [b for b in s["blocks"] if not (parse_date(b["from"]) <= day <= parse_date(b.get("to") or b["from"]))]
    gone = len(s["blocks"]) - len(keep)
    s["blocks"] = keep
    save_settings(root, s)
    say("Removed %d block(s) covering %s." % (gone, nice_day(day)) if gone else "Nothing was blocked on %s." % nice_day(day))
    if gone:
        refresh_page(root, s)


def cmd_open(root, days=None):
    s = settings_of(root)
    zone = zone_of(s)
    times = bookable(root, s, days)
    span = int(days or s["days_ahead"])
    if not times:
        say("No open times in the next %d days. Check the call hours, the blocks and the notice period (status shows them)." % span)
        return
    say("Open times, next %d days, in %s time (%d minute calls%s):"
        % (span, city_of(s["timezone"]), s["call_minutes"], ", at least %s notice" % notice_text(s) if int(s["notice_hours"]) else ""))
    by_day = {}
    for t in times:
        local = t.astimezone(zone)
        by_day.setdefault(local.date(), []).append(clock(local.hour * 60 + local.minute))
    for day in sorted(by_day):
        say("  %s: %s" % (nice_day(day), ", ".join(by_day[day])))
    say("%d open times on %d days." % (len(times), len(by_day)))


def notice_text(s):
    h = int(s["notice_hours"])
    if h == 0:
        return "no"
    if h % 24 == 0:
        return "%d day%s" % (h // 24, "" if h == 24 else "s")
    return "%d hour%s" % (h, "" if h == 1 else "s")


# ---------------------------------------------------------------- the page

PAGE_CSS = """
.bk { max-width: 780px; margin: 0 auto; text-align: left; }
.bk-left { margin-left: 0; margin-right: 0; }
.bk-wrap .bk-lede { margin: 0 0 28px; max-width: 780px; }
.bk-tz { margin: 0 0 26px; font-size: 0.86em; color: var(--color-ink-soft, #555); }
.bk fieldset { border: 0; padding: 0; margin: 0 0 34px; min-width: 0; }
.bk legend { padding: 0; margin: 0 0 16px; font-family: var(--font-label, inherit); font-size: 12px; font-weight: 500; letter-spacing: 0.16em; text-transform: uppercase; color: var(--color-ink, #222); }
.bk-days { display: flex; flex-wrap: wrap; gap: 8px; margin: 0 0 20px; }
.bk-form .bk-daybtn { appearance: none; -webkit-appearance: none; width: auto; height: auto; min-width: 78px; margin: 0; padding: 10px 12px 11px; border: 1px solid var(--color-line, #d8d8d8); border-radius: var(--radius, 0); background: transparent; color: var(--color-ink, #222); font: inherit; font-size: 15px; line-height: 1.25; letter-spacing: 0; text-transform: none; text-align: center; cursor: pointer; }
.bk-form .bk-daybtn small { display: block; font-size: 11px; letter-spacing: 0.12em; text-transform: uppercase; color: var(--color-ink-soft, #555); }
.bk-form .bk-daybtn:hover { border-color: var(--color-ink, #222); opacity: 1; }
.bk-form .bk-daybtn[aria-pressed="true"] { background: var(--color-ink, #222); border-color: var(--color-ink, #222); color: var(--color-paper, #fff); }
.bk-form .bk-daybtn[aria-pressed="true"] small { color: inherit; }
.bk-dayname { margin: 0 0 12px; font-size: 1em; }
.bk-slots { display: grid; grid-template-columns: repeat(auto-fill, minmax(116px, 1fr)); gap: 8px; margin: 0; }
.bk-form .bk-slot { position: relative; display: block; margin: 0; }
.bk-form .bk-slot input { position: absolute; top: 0; left: 0; width: 100%; height: 100%; margin: 0; padding: 0; border: 0; opacity: 0; cursor: pointer; }
.bk-form .bk-slot span { display: block; margin: 0; padding: 13px 8px; border: 1px solid var(--color-line, #d8d8d8); border-radius: var(--radius, 0); font-family: inherit; font-size: 15px; font-weight: 400; letter-spacing: 0; text-transform: none; text-align: center; color: var(--color-ink, #222); }
.bk-form .bk-slot:hover span { border-color: var(--color-ink, #222); }
.bk-form .bk-slot input:checked + span { background: var(--color-ink, #222); border-color: var(--color-ink, #222); color: var(--color-paper, #fff); }
.bk-form .bk-slot input:focus-visible + span { outline: 2px solid var(--color-ink, #222); outline-offset: 2px; }
.bk-form .bk-daybtn:focus-visible { outline: 2px solid var(--color-ink, #222); outline-offset: 2px; }
.bk-day { border-top: 1px solid var(--color-line, #d8d8d8); padding: 12px 0; }
.bk-day summary { cursor: pointer; font-size: 1em; }
.bk-day .bk-slots { margin-top: 14px; }
.bk-picked { margin: 18px 0 0; min-height: 1.6em; font-size: 0.95em; }
.bk-none { margin: 0; padding: 22px; border: 1px solid var(--color-line, #d8d8d8); }
.bk-note { margin: 0 0 20px; font-size: 0.86em; line-height: 1.6; color: var(--color-ink-soft, #555); }
.bk-facts { margin: 0 0 26px; padding: 0; list-style: none; font-size: 0.95em; color: var(--color-ink-soft, #555); }
.bk-facts li { margin: 0 0 4px; }
.bk-section { padding: clamp(40px, 7vw, 96px) 24px; }
.bk-section > * { max-width: 780px; margin-left: auto; margin-right: auto; }
:where(.bk-form) .hp { position: absolute; left: -9999px; }
:where(.bk-form) .row { display: grid; grid-template-columns: 1fr 1fr; gap: 0 16px; }
:where(.bk-form) label { display: block; margin-bottom: 16px; }
:where(.bk-form) label > span { display: block; margin-bottom: 6px; font-size: 12px; letter-spacing: 0.12em; text-transform: uppercase; }
:where(.bk-form) :where(input, textarea) { box-sizing: border-box; width: 100%; padding: 13px 14px; border: 1px solid var(--color-line, #d8d8d8); border-radius: var(--radius, 0); background: var(--color-paper, #fff); color: inherit; font: inherit; }
:where(.bk-form) textarea { min-height: 120px; resize: vertical; }
:where(.bk-form) button[type="submit"] { padding: 15px 28px; border: 1px solid var(--color-ink, #222); border-radius: var(--radius, 0); background: var(--color-ink, #222); color: var(--color-paper, #fff); font: inherit; font-size: 13px; letter-spacing: 0.16em; text-transform: uppercase; cursor: pointer; }
@media (max-width: 640px) { :where(.bk-form) .row { grid-template-columns: 1fr; } .bk-slots { grid-template-columns: repeat(auto-fill, minmax(96px, 1fr)); } }
"""

ALONE_CSS = """
:root { --color-ink: #1f1f1f; --color-ink-soft: #595959; --color-paper: #ffffff; --color-line: #d9d9d9; --radius: 0px; }
*, *::before, *::after { box-sizing: border-box; }
body { margin: 0; background: var(--color-paper); color: var(--color-ink); font: 400 17px/1.65 -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; }
a { color: inherit; }
.bk-top, .bk-foot { max-width: 828px; margin: 0 auto; padding: 26px 24px; }
.bk-top a { font-size: 19px; letter-spacing: 0.04em; text-decoration: none; }
.bk-foot { padding-top: 10px; padding-bottom: 44px; font-size: 14px; color: var(--color-ink-soft); }
h1 { margin: 0 0 14px; font: 400 clamp(32px, 6vw, 50px)/1.12 Georgia, "Times New Roman", serif; }
.bk-lede { margin: 0 0 30px; color: var(--color-ink-soft); }
.bk-section { padding-top: 24px; }
"""

PAGE_JS = r"""
(function () {
  var holder = document.getElementById('bk-data');
  var box = document.querySelector('[data-bk-times]');
  if (!holder || !box || !window.Intl || !Intl.DateTimeFormat) return;
  var d;
  try { d = JSON.parse(holder.textContent); } catch (e) { return; }
  var form = box.closest('form');
  var note = document.querySelector('[data-bk-tz]');
  var their = form.querySelector('input[name="their-time"]');
  var picked = form.querySelector('[data-bk-picked]');
  var vtz = '';
  try { vtz = Intl.DateTimeFormat().resolvedOptions().timeZone || ''; } catch (e) {}
  if (!vtz) return;
  function city(z) { return z.split('/').pop().replace(/_/g, ' '); }
  function fmt(zone, opts) {
    opts.timeZone = zone;
    try { return new Intl.DateTimeFormat('en-US', opts); } catch (e) { return null; }
  }
  var fKey = fmt(vtz, { year: 'numeric', month: '2-digit', day: '2-digit' });
  var fWeek = fmt(vtz, { weekday: 'short' });
  var fMonth = fmt(vtz, { month: 'short', day: 'numeric' });
  var fLong = fmt(vtz, { weekday: 'long', month: 'long', day: 'numeric' });
  var fTime = fmt(vtz, { hour: 'numeric', minute: '2-digit' });
  var fTheirs = fmt(vtz, { weekday: 'short', month: 'short', day: 'numeric', year: 'numeric', hour: 'numeric', minute: '2-digit', timeZoneName: 'short' });
  var fStudio = fmt(d.tz, { weekday: 'short', month: 'short', day: 'numeric', year: 'numeric', hour: 'numeric', minute: '2-digit', timeZoneName: 'short' });
  if (!fKey || !fStudio) return;
  var now = Date.now(), from = now + d.notice * 3600000, to = now + d.ahead * 86400000;
  var days = [], byDay = {};
  for (var i = 0; i < d.slots.length; i++) {
    var t = d.slots[i] * 60000;
    if (t < from || t > to) continue;
    var key = fKey.format(new Date(t));
    if (!byDay[key]) { byDay[key] = []; days.push(key); }
    byDay[key].push(t);
  }
  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }
  function isoOf(t) { return new Date(t).toISOString().slice(0, 16) + 'Z'; }
  box.textContent = '';
  if (note) {
    note.textContent = vtz === d.tz
      ? 'Times are shown in ' + city(d.tz) + ' time.'
      : 'Times are shown in your time zone (' + city(vtz) + '). The studio is on ' + city(d.tz) + ' time.';
  }
  if (!days.length) {
    var none = el('p', 'bk-none');
    none.textContent = 'There are no open times in the next ' + d.ahead + ' days. ';
    if (d.email) {
      var a = el('a', '', 'Email ' + d.email);
      a.href = 'mailto:' + d.email;
      none.appendChild(a);
      none.appendChild(document.createTextNode(' and we will find one.'));
    } else if (d.contact) {
      var c = el('a', '', 'Write to us');
      c.href = d.contact;
      none.appendChild(c);
      none.appendChild(document.createTextNode(' and we will find one.'));
    }
    box.appendChild(none);
    var rest = form.querySelectorAll('[data-bk-rest]');
    for (var r = 0; r < rest.length; r++) rest[r].hidden = true;
    return;
  }
  var strip = el('div', 'bk-days');
  strip.setAttribute('role', 'group');
  strip.setAttribute('aria-label', 'Days with open times');
  var dayName = el('p', 'bk-dayname');
  dayName.setAttribute('aria-live', 'polite');
  var grid = el('div', 'bk-slots');
  var buttons = [];
  function show(key) {
    for (var b = 0; b < buttons.length; b++) buttons[b].setAttribute('aria-pressed', buttons[b].getAttribute('data-key') === key ? 'true' : 'false');
    var list = byDay[key];
    dayName.textContent = fLong.format(new Date(list[0])) + ': ' + list.length + (list.length === 1 ? ' open time' : ' open times');
    grid.textContent = '';
    for (var s = 0; s < list.length; s++) {
      var lab = el('label', 'bk-slot');
      var inp = document.createElement('input');
      inp.type = 'radio';
      inp.name = 'time';
      inp.required = true;
      inp.value = fStudio.format(new Date(list[s])) + ' [' + isoOf(list[s]) + ']';
      inp.setAttribute('data-t', String(list[s]));
      lab.appendChild(inp);
      lab.appendChild(el('span', '', fTime.format(new Date(list[s]))));
      grid.appendChild(lab);
    }
    if (their) their.value = '';
    if (picked) picked.textContent = '';
  }
  for (var k = 0; k < days.length; k++) {
    var first = new Date(byDay[days[k]][0]);
    var btn = el('button', 'bk-daybtn');
    btn.type = 'button';
    btn.setAttribute('data-key', days[k]);
    btn.appendChild(el('small', '', fWeek.format(first)));
    btn.appendChild(document.createTextNode(fMonth.format(first)));
    btn.setAttribute('aria-label', fLong.format(first));
    btn.addEventListener('click', function () { show(this.getAttribute('data-key')); });
    buttons.push(btn);
    strip.appendChild(btn);
  }
  box.appendChild(strip);
  box.appendChild(dayName);
  box.appendChild(grid);
  show(days[0]);
  grid.addEventListener('change', function (e) {
    var t = Number(e.target.getAttribute('data-t'));
    if (!t) return;
    var mine = fTheirs.format(new Date(t));
    if (their) their.value = mine + ' (' + vtz + ')';
    if (picked) picked.textContent = 'You picked ' + mine + '.';
  });
  if (d.send === 'mailto' && d.email) {
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var lines = [], fields = form.querySelectorAll('input[name], textarea[name]');
      for (var f = 0; f < fields.length; f++) {
        var x = fields[f];
        if (x.name === 'bot-field' || x.name === 'form-name' || !x.value) continue;
        if (x.type === 'radio' && !x.checked) continue;
        lines.push(x.name + ': ' + x.value);
      }
      var chosen = form.querySelector('input[name="time"]:checked');
      var subject = 'Call request' + (chosen ? ': ' + chosen.value.replace(/\s*\[.*$/, '') : '');
      window.location.href = 'mailto:' + d.email + '?subject=' + encodeURIComponent(subject) + '&body=' + encodeURIComponent(lines.join('\n'));
      if (picked) picked.textContent = 'Your email app should open with the request written out. Send it to finish.';
    });
  }
})();
"""


def studio_name(s, site=None):
    if s.get("studio_name"):
        return s["studio_name"]
    if site:
        prof = read_json(os.path.join(os.path.dirname(os.path.abspath(site)), ".studio", "profile.json"), {}) or {}
        if prof.get("studio_name"):
            return prof["studio_name"]
    return ""


def call_kind(s):
    return "%d minute %s" % (s["call_minutes"], "video call" if s["where"] == "video" else "phone call")


def default_intro(s):
    return ("Pick a time for a %s. This sends a request, and the time is yours once we confirm it by email." % call_kind(s))


def static_times(root, s):
    """The no-script version: open times in the studio's own time, one day per fold-out."""
    zone = zone_of(s)
    times = bookable(root, s)
    if not times:
        # the hidden, switched-off field keeps "time" in the form for hosts that read field names when the site goes up
        return '<p class="bk-none">There are no open times right now.%s</p>\n<input type="radio" name="time" value="" disabled hidden />' % (
            ' <a href="mailto:%s">Email %s</a> and we will find one.' % (esc(s["email"]), esc(s["email"])) if s.get("email") else "")
    by_day = {}
    for t in times:
        by_day.setdefault(t.astimezone(zone).date(), []).append(t)
    o = []
    for n, day in enumerate(sorted(by_day)):
        o.append('        <details class="bk-day"%s>' % (" open" if n == 0 else ""))
        o.append('          <summary>%s: %d open time%s</summary>' % (long_day(day), len(by_day[day]), "" if len(by_day[day]) == 1 else "s"))
        o.append('          <div class="bk-slots">')
        for t in by_day[day]:
            local = t.astimezone(zone)
            o.append('            <label class="bk-slot"><input type="radio" name="time" value="%s [%s]" required /><span>%s</span></label>'
                     % (esc(nice_time(t, zone)), iso(t), clock(local.hour * 60 + local.minute).upper()))
        o.append("          </div>")
        o.append("        </details>")
    return "\n".join(o)


def page_data(root, s, send, contact):
    zone = zone_of(s)
    stock = slots_for(root, s, today_in(zone), STOCK_DAYS)
    data = {"v": 1, "tz": s["timezone"], "len": int(s["call_minutes"]), "ahead": int(s["days_ahead"]),
            "notice": int(s["notice_hours"]), "send": send, "built": NOW.strftime("%Y-%m-%d"),
            "slots": [int(t.timestamp() // 60) for t in stock if t >= NOW]}
    if s.get("email"):
        data["email"] = s["email"]
    if contact:
        data["contact"] = contact
    return json.dumps(data, separators=(",", ":")).replace("</", "<\\/")


def booking_block(root, s, send, action, contact, thanks, left=False):
    zone = zone_of(s)
    if send == "netlify":
        form_open = '<form class="form bk-form" name="call-request" method="POST" action="%s" data-netlify="true" netlify-honeypot="bot-field">' % esc(thanks)
    elif send == "url":
        form_open = '<form class="form bk-form" name="call-request" method="POST" action="%s">' % esc(action)
    else:
        form_open = '<form class="form bk-form" name="call-request" method="POST" action="mailto:%s" enctype="text/plain">' % esc(s["email"])
    phone_needed = s["where"] == "phone"
    facts = ["We send the video link when we confirm the time." if s["where"] == "video" else "We call the number you give below."]
    o = ['    <div class="bk%s" data-booking>' % (" bk-left" if left else ""),
         '      <ul class="bk-facts">'] + ["        <li>%s</li>" % esc(f) for f in facts] + ["      </ul>",
         '      <p class="bk-tz" data-bk-tz>Times are shown in %s time (%s).</p>' % (esc(city_of(s["timezone"])), esc(NOW.astimezone(zone).tzname() or s["timezone"])),
         "      " + form_open,
         '        <input type="hidden" name="form-name" value="call-request" />',
         '        <p class="hp" aria-hidden="true"><label>Leave this empty: <input name="bot-field" tabindex="-1" autocomplete="off" /></label></p>',
         '        <input type="hidden" name="their-time" value="" />',
         "        <fieldset>",
         "          <legend>1. Pick a time</legend>",
         '          <div data-bk-times>',
         static_times(root, s),
         "          </div>",
         '          <p class="bk-picked" data-bk-picked aria-live="polite"></p>',
         "        </fieldset>",
         "        <fieldset data-bk-rest>",
         "          <legend>2. Your details</legend>",
         '          <div class="row">',
         '            <label><span>Your name *</span><input type="text" name="name" required autocomplete="name" /></label>',
         '            <label><span>Partner\'s name</span><input type="text" name="partner" /></label>',
         "          </div>",
         '          <div class="row">',
         '            <label><span>Email *</span><input type="email" name="email" required autocomplete="email" /></label>',
         '            <label><span>Phone%s</span><input type="tel" name="phone" autocomplete="tel"%s /></label>' % (" *" if phone_needed else "", " required" if phone_needed else ""),
         "          </div>",
         '          <label><span>%s</span><input type="date" name="date" /></label>' % esc(s["date_label"] or "Wedding date"),
         '          <label><span>Anything we should know before we talk</span><textarea name="message"></textarea></label>',
         "        </fieldset>",
         '        <div data-bk-rest>',
         '          <p class="bk-note">This sends a request, not a confirmed booking. %s If the time has just been taken, we will offer you another.</p>'
         % esc(s["reply_promise"] or "We will email you to confirm it."),
         '          <button type="submit">Request this time</button>',
         "        </div>",
         "      </form>",
         "    </div>"]
    if send == "mailto":
        o.insert(-1, '      <noscript><p class="bk-note">Or email <a href="mailto:%s">%s</a> with a time from the list above.</p></noscript>' % (esc(s["email"]), esc(s["email"])))
    o.append('    <script type="application/json" id="bk-data">%s</script>' % page_data(root, s, send, contact))
    o.append("    <script>%s</script>" % PAGE_JS)
    return "\n".join(o)


def headline_html(s):
    if (s["headline"] or "").strip().lower() == "book a call":
        return "Book <em>a</em> call"
    return esc(s["headline"])


def main_for(kind, layout, root, s, send, action, contact, thanks, home):
    """The inside of <main>. layout: 'fresh' (the Website Skill layout), 'band' (its rebuild starter) or 'plain'."""
    if kind == "book":
        title_html, lede = headline_html(s), esc(s["intro"] or default_intro(s))
        body = booking_block(root, s, send, action, contact, thanks, left=(layout == "band"))
    else:
        title_html = "Request <em>received</em>"
        lede = esc("Thank you. This is a request, not a confirmed time yet. %s If the time is no longer free on our side, "
                   "we will offer you another." % (s["reply_promise"] or "We will email you to confirm it."))
        body = '    <p><a class="btn" href="%s">Back to the home page</a></p>' % esc(home) if home else ""
    if layout == "fresh":
        o = ['  <section class="page-head">', '    <div class="inner">']
        if s.get("kicker") and kind == "book":
            o.append('      <p class="kicker">%s</p>' % esc(s["kicker"]))
        o += ['      <h1 class="display d-xl">%s</h1>' % title_html, '      <p class="lede">%s</p>' % lede, "    </div>", "  </section>",
              '  <section class="section-tight">', '    <div class="inner"%s>' % (' style="text-align:center"' if kind != "book" else ""), body, "    </div>", "  </section>"]
    else:
        plain_title = re.sub(r"</?em>", "", title_html)
        wrap = layout == "band"      # that layout centers each child of a band, so everything shares one child
        o = ['  <section class="%s">' % ("band" if wrap else "bk-section"), '    <div class="bk-wrap">' if wrap else "",
             "    <h1>%s</h1>" % plain_title, '    <p class="bk-lede">%s</p>' % lede, body, "    </div>" if wrap else "", "  </section>"]
    return "\n".join(x for x in o if x)


def retitle(head, title, description, file_name, noindex=False):
    """Give a copied <head> this page's own title, description and address."""
    head = re.sub(r"<script\b[^>]*application/ld\+json[^>]*>.*?</script>\s*", "", head, flags=re.S | re.I)
    head = re.sub(r"\s*<meta\s+name=\"(?:robots|generator)\"[^>]*>", "", head, flags=re.I)
    head = re.sub(r"<style data-bk>.*?</style>\s*", "", head, flags=re.S)
    head = re.sub(r"<title>.*?</title>", lambda m: "<title>%s</title>" % esc(title), head, count=1, flags=re.S | re.I)
    for prop in ('name="description"', 'property="og:description"', 'name="twitter:description"'):
        head = re.sub(r'(<meta\s+%s\s+content=")[^"]*(")' % re.escape(prop), lambda m: m.group(1) + esc(description) + m.group(2), head, flags=re.I)
    for prop in ('property="og:title"', 'name="twitter:title"'):
        head = re.sub(r'(<meta\s+%s\s+content=")[^"]*(")' % re.escape(prop), lambda m: m.group(1) + esc(title) + m.group(2), head, flags=re.I)

    def address(m):
        base = m.group(2).rsplit("/", 1)[0] if "/" in m.group(2).split("//", 1)[-1] else m.group(2)
        return m.group(1) + base.rstrip("/") + "/" + file_name + m.group(3)
    head = re.sub(r'(<link\s+rel="canonical"\s+href=")([^"]*)(")', address, head, flags=re.I)
    head = re.sub(r'(<meta\s+property="og:url"\s+content=")([^"]*)(")', address, head, flags=re.I)
    extra = '<meta %s />\n%s<style data-bk>%s</style>\n' % (MARK, '<meta name="robots" content="noindex" />\n' if noindex else "", PAGE_CSS)
    return re.sub(r"</head>", lambda m: extra + "</head>", head, count=1, flags=re.I)


def site_folder(path):
    here = os.path.abspath(path)
    if os.path.isdir(os.path.join(here, "site")) and os.path.isfile(os.path.join(here, "site", "index.html")):
        here = os.path.join(here, "site")
    if not os.path.isfile(os.path.join(here, "index.html")):
        fail("%s does not look like a website folder: there is no index.html in it. Give the folder that gets published." % here)
    return here


def shell_page(site, ours):
    """A page of the site to take the header, footer and brand from."""
    names = ["contact.html", "about.html", "index.html"] + sorted(f for f in os.listdir(site) if f.endswith(".html"))
    for name in names:
        path = os.path.join(site, name)
        if name in ours or name == "404.html" or not os.path.isfile(path):
            continue
        text = read_text(path)
        if MARK in text:
            continue
        if re.search(r"<main\b[^>]*>.*</main>", text, re.S | re.I) and re.search(r"</head>", text, re.I):
            return name, text
    fail("no page in %s has a <main> section to take the header and footer from." % site)


def ours_to_write(path, force, alone=False):
    if os.path.exists(path) and MARK not in read_text(path) and not force:
        fail("%s already exists and was not made by this skill. Nothing was changed. %s, or add --force to replace it."
             % (path, "Choose an empty folder for the page" if alone else "Choose another page name with --name"))


def build_site_pages(root, s, page):
    site = page["folder"]
    if not os.path.isdir(site):
        fail("the website folder %s is no longer there. Say where it is: booking.py page <folder> --site <website folder>" % site)
    book, thanks = page["file"], page["thanks"]
    source, shell = shell_page(site, (book, thanks))
    layout = "fresh" if 'class="page-head"' in shell else ("band" if re.search(r'class="band\b', shell) else "plain")
    name = studio_name(s, site)
    old_title = re.search(r"<title>(.*?)</title>", shell, re.S | re.I)
    tail = html.unescape(old_title.group(1)).split("|", 1)[1].strip() if old_title and "|" in old_title.group(1) else name
    contact = "contact.html" if os.path.isfile(os.path.join(site, "contact.html")) else ""
    home = "index.html"
    made = []
    for kind, file_name in (("book", book), ("thanks", thanks)):
        title = ("%s | %s" % (s["headline"] or "Book a call", tail)).strip(" |") if kind == "book" else ("Request received | %s" % (name or tail)).strip(" |")
        desc = ("Pick a time for a %s%s. Times are shown in your own time zone." % (call_kind(s), " with " + name if name else "")
                if kind == "book" else "Your call request was sent%s. It is a request, not a confirmed time yet. We will email you to confirm it." % (" to " + name if name else ""))
        head_end = re.search(r"</head>", shell, re.I).end()
        head = retitle(shell[:head_end], title, desc, file_name, noindex=(kind != "book"))
        rest = re.sub(r'\s+aria-current="page"', "", shell[head_end:])
        m = re.search(r"(<main\b[^>]*>).*</main>", rest, re.S | re.I)
        body = rest[:m.start()] + m.group(1) + "\n" + main_for(kind, layout, root, s, "netlify", "", contact, thanks, home) + "\n</main>" + rest[m.end():]
        path = os.path.join(site, file_name)
        write_text(path, head + body)
        made.append(file_name)
    return source, layout, made


def build_alone_pages(root, s, page):
    folder = page["folder"]
    os.makedirs(folder, exist_ok=True)
    name = studio_name(s) or "Book a call"
    made = []
    for kind, file_name in (("book", "index.html"), ("thanks", page["thanks"])):
        title = "%s | %s" % (s["headline"] or "Book a call", name) if kind == "book" else "Request received | %s" % name
        desc = "Pick a time for a %s with %s." % (call_kind(s), name) if kind == "book" else "Your call request was sent."
        foot = "&copy; %s%s" % (esc(name), ' &middot; <a href="mailto:%s">%s</a>' % (esc(s["email"]), esc(s["email"])) if s.get("email") else "")
        o = ["<!DOCTYPE html>", '<html lang="en">', "<head>", '<meta charset="UTF-8" />',
             '<meta name="viewport" content="width=device-width, initial-scale=1.0" />', "<title>%s</title>" % esc(title),
             '<meta name="description" content="%s" />' % esc(desc), "<meta %s />" % MARK]
        if kind != "book":
            o.append('<meta name="robots" content="noindex" />')
        o += ["<style data-bk>%s%s</style>" % (ALONE_CSS, PAGE_CSS), "</head>", "<body>",
              '<header class="bk-top"><a href="%s">%s</a></header>' % (esc(page.get("home") or "index.html"), esc(name)),
              "<main>", main_for(kind, "plain", root, s, page["send"], page.get("action", ""), "", page["thanks"], page.get("home") or "index.html"),
              "</main>", '<footer class="bk-foot"><p>%s</p></footer>' % foot, "</body>", "</html>", ""]
        write_text(os.path.join(folder, file_name), "\n".join(o))
        made.append(file_name)
    return made


def ready_for_page(s):
    missing = []
    if not s.get("timezone"):
        missing.append("the time zone (set <folder> timezone Region/City)")
    if not any(s["hours"].get(d) for d in DAYS):
        missing.append("the call hours (hours <folder> mon-thu 10:00-12:00)")
    if s.get("where") not in ("phone", "video"):
        missing.append("whether calls are by phone or video (set <folder> where phone)")
    if missing:
        fail("the page needs a few things first: " + "; ".join(missing) + ". Ask the photographer; do not guess.")


def write_pages(root, s):
    page = s["page"]
    target = os.path.join(page["folder"], page["file"])
    before = read_text(target) if os.path.isfile(target) else ""
    if page["mode"] == "site":
        source, layout, made = build_site_pages(root, s, page)
    else:
        source, layout, made = "", "", build_alone_pages(root, s, page)
    page["built"] = NOW.strftime("%Y-%m-%d %H:%M")
    if read_text(target) != before or not page.get("published"):
        page["changed"] = True
    save_settings(root, s)
    return source, layout, made


def refresh_page(root, s):
    """After any change to times: write the page again if there is one."""
    if not s.get("page", {}).get("folder"):
        return
    if not os.path.isdir(s["page"]["folder"]):
        say("The page was not rewritten: %s is no longer there. Run page again with the right folder." % s["page"]["folder"])
        return
    write_pages(root, s)
    say("Page rewritten: %s. The change is not online until the %s is published again."
        % (os.path.join(s["page"]["folder"], s["page"]["file"]), "site" if s["page"]["mode"] == "site" else "folder"))


def cmd_page(root, site=None, standalone=None, send=None, action=None, name=None, home=None, force=False):
    s = settings_of(root)
    ready_for_page(s)
    page = dict(s.get("page") or {})
    if site and standalone:
        fail("choose one: --site for a website this skill can edit, or --standalone for a page on its own.")
    if site:
        folder = site_folder(site)
        project = os.path.dirname(folder) if os.path.isfile(os.path.join(os.path.dirname(folder), ".studio", "state.json")) else folder
        if inside(root, project) or inside(project, root) or inside(root, folder) or inside(folder, root):
            fail("the booking folder and the website folder overlap. The booking folder holds names and emails and "
                 "must stay outside the website folder. Nothing was written.")
        file_name = (slug(name) if name else (page.get("file", "")[:-5] if page.get("mode") == "site" else "") or "book-a-call") + ".html"
        page = {"mode": "site", "folder": folder, "file": file_name, "thanks": "call-requested.html", "send": "netlify",
                "published": page.get("published", "") if page.get("folder") == folder else ""}
        for f in (file_name, page["thanks"]):
            ours_to_write(os.path.join(folder, f), force)
    elif standalone:
        folder = os.path.abspath(standalone)
        if inside(root, folder) or inside(folder, root):
            fail("the booking folder and the page folder overlap. The page folder gets published; the booking folder "
                 "holds names and emails. Put the page in its own folder beside it, for example ../booking-page.")
        if os.path.isdir(os.path.join(folder, ".studio")) or os.path.isdir(os.path.join(folder, "site")):
            fail("%s is a website project. Use --site for a website built with the Studio Website skill." % folder)
        send = (send or (page.get("send") if page.get("mode") == "standalone" else "") or "mailto").lower()
        if send not in ("mailto", "netlify", "url"):
            fail("--send is mailto, netlify or url.")
        if send == "url" and not re.match(r"^https://\S+$", action or page.get("action") or ""):
            fail("--send url needs --action with the https address your form service gave you.")
        if send == "mailto" and not s.get("email"):
            fail("requests by email need your address first: booking.py set <folder> email you@yourdomain.com")
        page = {"mode": "standalone", "folder": folder, "file": "index.html", "thanks": "requested.html", "send": send,
                "action": action or page.get("action", ""), "home": home or page.get("home", ""),
                "published": page.get("published", "") if page.get("folder") == folder else ""}
        for f in ("index.html", page["thanks"]):
            ours_to_write(os.path.join(folder, f), force, alone=True)
    elif not page.get("folder"):
        fail("say where the page goes: --site <website folder>, or --standalone <new folder> for a site this skill cannot edit.")
    s["page"] = page
    source, layout, made = write_pages(root, s)
    count = len(bookable(root, s))
    say("Wrote %s in %s." % (" and ".join(made), page["folder"]))
    if page["mode"] == "site":
        say("It wears the header, footer and brand of %s (%s)." % (source, {"fresh": "the Website Skill layout", "band": "the rebuild starter", "plain": "this site's own layout"}[layout]))
        say("Requests arrive through the site's form inbox (form name: call-request), like the inquiry form.")
        if os.path.isfile(os.path.join(page["folder"], "sitemap.xml")) and page["file"] not in read_text(os.path.join(page["folder"], "sitemap.xml")):
            say("sitemap.xml does not list %s yet. Add it there." % page["file"])
        say("It is not in the menu. Ask before adding it: booking.py link <folder> on")
    else:
        say({"mailto": "Requests open the visitor's email app with the request written out to %s." % s["email"],
             "netlify": "Requests arrive in the form inbox of the host (form name: call-request). This works when the folder is published on Netlify.",
             "url": "Requests post to %s." % page.get("action", "")}[page["send"]])
        say("This page stands alone: it does not wear the site's header, menu or fonts. Publish the folder, then link to it.")
    say("%d open time%s showing now, for the next %d days." % (count, "" if count == 1 else "s", s["days_ahead"]))
    say("Nothing is online until it is published.")


def nav_links(site, page, turn_on, label):
    """Add or remove the page's link in every menu that links to the contact page. Returns (changed, pages without a menu to edit)."""
    target = page["file"]
    changed, missed = 0, []
    for folder, dirs, files in os.walk(site):
        dirs[:] = [d for d in dirs if d != "admin"]
        for name in sorted(files):
            if not name.endswith((".html", ".htm")):
                continue
            path = os.path.join(folder, name)
            text = read_text(path)
            hits = [0]

            def edit_nav(m):
                nav = m.group(0)
                nav = re.sub(r'[ \t]*<a\b[^>]*href="(?:\.\./)*%s"[^>]*data-bk-link[^>]*>.*?</a>[ \t]*\r?\n?' % re.escape(target), "", nav, flags=re.S)
                if not turn_on:
                    return nav
                link = re.search(r'([ \t]*)<a\b([^>]*?)href="((?:\.\./)*)contact\.html"([^>]*)>.*?</a>[ \t]*\r?\n?', nav, re.S)
                if not link:
                    return nav
                attrs = re.sub(r'\s+aria-current="[^"]*"', "", (link.group(2) + link.group(4)))
                cls = re.search(r'class="[^"]*"', attrs)
                new = '%s<a %shref="%s%s" data-bk-link>%s</a>\n' % (link.group(1), cls.group(0) + " " if cls else "", link.group(3), target, esc(label))
                hits[0] += 1
                tail = "" if link.group(0).endswith("\n") else "\n"
                return nav[:link.end()] + tail + new + nav[link.end():]
            new_text = re.sub(r"<nav\b[^>]*>.*?</nav>", edit_nav, text, flags=re.S | re.I)
            if new_text != text:
                write_text(path, new_text)
                changed += 1
            elif turn_on and not hits[0] and "data-bk-link" not in text and "<nav" in text:
                missed.append(os.path.relpath(path, site))
    return changed, missed


def cmd_link(root, choice):
    s = settings_of(root)
    page = s.get("page") or {}
    if choice not in ("on", "off"):
        fail("say on or off:  link <folder> on")
    if page.get("mode") != "site":
        fail("there is no page inside a website yet. Menus can only be changed on a site this skill can edit.")
    already = choice == "on" and "data-bk-link" in read_text(shell_page(page["folder"], (page["file"], page["thanks"]))[1] and os.path.join(page["folder"], shell_page(page["folder"], (page["file"], page["thanks"]))[0]))
    changed, missed = nav_links(page["folder"], page, choice == "on", s["menu_label"] or "Book a call")
    page["link"] = choice
    s["page"] = page
    write_pages(root, s)
    if choice == "on":
        if changed == 0 and already:
            say("The link \"%s\" was already in the menus; nothing needed changing." % s["menu_label"])
        else:
            say("Menu link \"%s\": added on %d page(s), next to the contact link in the menu and the footer." % (s["menu_label"], changed))
        if changed == 0 and already:
            pass
        elif changed == 0:
            say("No menu here has a link to contact.html, so nothing was changed. Add the link by hand, the same on every page.")
        elif missed:
            say("No contact link to sit beside on: %s. Check those by hand." % ", ".join(missed[:6]))
    else:
        say("Menu link removed from %d page(s)." % changed)
    say("Menus changed on the pages in %s. Not online until the site is published again." % page["folder"])


# ---------------------------------------------------------------- calendar files

def ics_text(value):
    return str(value).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\r\n", "\\n").replace("\n", "\\n")


def ics_fold(line):
    raw, out = line.encode("utf-8"), []
    while len(raw) > 75:
        cut = 75 if not out else 74
        while cut > 0 and (raw[cut] & 0xC0) == 0x80:
            cut -= 1
        out.append(raw[:cut])
        raw = raw[cut:]
    out.append(raw)
    return "\r\n ".join(p.decode("utf-8") for p in out)


def ics_file(c, s, for_client):
    start, end = call_span(c)
    stamp = lambda d: d.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")
    studio = s.get("studio_name") or "the studio"
    video = c.get("where") == "video"
    if for_client:
        summary = "Call with %s" % studio
        notes = ["%d minute %s call with %s." % (c["minutes"], "video" if video else "phone", studio)]
        notes.append("Video link: %s" % c["video_link"] if video and c.get("video_link") else ("We will send the video link." if video else "We will call you%s." % (" at " + c["phone"] if c.get("phone") else "")))
        if s.get("email"):
            notes.append("Need to change it? Write to %s." % s["email"])
    else:
        summary = "Call: %s" % who(c)
        notes = ["%d minute %s call." % (c["minutes"], "video" if video else "phone")]
        for label, key in (("Email", "email"), ("Phone", "phone"), (s.get("date_label") or "Wedding date", "date"), ("Their time zone", "their_tz"), ("Note", "note")):
            if c.get(key):
                notes.append("%s: %s" % (label, c[key]))
        if video and c.get("video_link"):
            notes.append("Video link: %s" % c["video_link"])
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Studio Skills//Booking Page//EN", "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
             "BEGIN:VEVENT", "UID:%s" % c["uid"], "DTSTAMP:%s" % stamp(NOW), "DTSTART:%s" % stamp(start), "DTEND:%s" % stamp(end),
             "SEQUENCE:%d" % int(c.get("seq") or 0), "STATUS:CONFIRMED", "TRANSP:OPAQUE",
             "SUMMARY:%s" % ics_text(summary), "DESCRIPTION:%s" % ics_text("\n".join(notes))]
    if video and c.get("video_link"):
        lines += ["LOCATION:%s" % ics_text(c["video_link"]), "URL:%s" % c["video_link"]]
    else:
        lines.append("LOCATION:%s" % ("Video call" if video else "Phone call"))
    if not for_client and int(s.get("remind_minutes") or 0) > 0:
        lines += ["BEGIN:VALARM", "ACTION:DISPLAY", "DESCRIPTION:%s" % ics_text(summary), "TRIGGER:-PT%dM" % int(s["remind_minutes"]), "END:VALARM"]
    lines += ["END:VEVENT", "END:VCALENDAR"]
    return "\r\n".join(ics_fold(l) for l in lines) + "\r\n"


def write_ics(root, c, s):
    folder = paths(root)["calls"]
    mine, theirs = os.path.join(folder, c["id"] + "-for-you.ics"), os.path.join(folder, c["id"] + "-for-client.ics")
    write_text(mine, ics_file(c, s, False), newline="")
    write_text(theirs, ics_file(c, s, True), newline="")
    return mine, theirs


def remove_ics(root, c):
    for tail in ("-for-you.ics", "-for-client.ics"):
        path = os.path.join(paths(root)["calls"], c["id"] + tail)
        if os.path.exists(path):
            os.remove(path)


# ---------------------------------------------------------------- requests

def their_zone(text):
    """A zone name from --their-tz, or from the 'their-time' line of a request: '... (America/Los_Angeles)'."""
    m = re.search(r"([A-Za-z]+(?:/[A-Za-z0-9_+\-]+)+)", str(text or ""))
    if not m or zoneinfo is None:
        return ""
    try:
        zoneinfo.ZoneInfo(m.group(1))
        return m.group(1)
    except Exception:
        return ""


def say_times(c, s):
    zone = zone_of(s)
    start = call_span(c)[0]
    say("  Studio time: %s (%s)." % (nice_time(start, zone), city_of(s["timezone"])))
    if c.get("their_tz") and c["their_tz"] != s["timezone"]:
        say("  Their time:  %s (%s)." % (nice_time(start, load_zone(c["their_tz"])), city_of(c["their_tz"])))
    else:
        say("  Their time zone: %s." % ("the same as the studio" if c.get("their_tz") else "not known; say the time with the studio's zone in the message"))


def tracker_lines(c, s, what):
    zone = zone_of(s)
    local = call_span(c)[0].astimezone(zone)
    stamp = "%s %02d:%02d" % (local.date().isoformat(), local.hour, local.minute)
    key = c.get("email") or c["name"]
    say("Client tracker (only if they keep one; run these with the Client Tracker skill's own script):")
    if what == "cancel":
        say("  note <tracker> \"%s\" \"Call on %s canceled\"" % (key, nice_day(local.date())))
        return
    if what == "confirm":
        say("  find <tracker> \"%s\"     if nobody matches, add them first:" % key)
        add = ["add <tracker> --name \"%s\"" % c["name"]]
        for flag, k in (("--partner", "partner"), ("--email", "email"), ("--phone", "phone"), ("--date", "date")):
            if c.get(k):
                add.append('%s "%s"' % (flag, c[k]))
        add.append('--source "Booking page"')
        say("  " + " ".join(add))
    say("  stage <tracker> \"%s\" call --call \"%s\"" % (key, stamp))


def cmd_confirm(root, a):
    s = settings_of(root)
    zone = zone_of(s)
    if not (a.name or "").strip() or not (a.email or "").strip():
        fail("a confirmed call needs --name and --email.")
    if s.get("where") not in ("phone", "video"):
        fail("say first whether calls are by phone or video: booking.py set <folder> where phone")
    when = parse_when(a.time, zone)
    reason = why_not_open(root, s, when)
    if reason and not a.force:
        say("Not confirmed: %s is not open, because %s." % (nice_time(when, zone), reason))
        near = sorted(sorted(bookable(root, s), key=lambda t: abs((t - when).total_seconds()))[:6])
        if near:
            say("Open times near it: " + "; ".join(nice_time(t, zone, False) for t in near) + ".")
        say("Offer one of those, or add --force if the photographer wants this time anyway.")
        sys.exit(1)
    wedding = ""
    if a.date:
        wedding = parse_date(a.date)
        if not wedding:
            fail("could not read the date '%s'. Use YYYY-MM-DD." % a.date)
        wedding = wedding.isoformat()
    local = when.astimezone(zone)
    base = "%s-%s" % (local.date().isoformat(), slug(a.name) or "call")
    cid, n = base, 2
    while os.path.exists(os.path.join(paths(root)["calls"], cid + ".json")):
        cid, n = "%s-%d" % (base, n), n + 1
    c = {"id": cid, "uid": "%s-%s@studio-booking" % (cid, NOW.strftime("%Y%m%d%H%M")), "seq": 0, "status": "confirmed",
         "name": a.name.strip(), "partner": (a.partner or "").strip(), "email": a.email.strip().lower(),
         "phone": (a.phone or "").strip(), "date": wedding, "note": (a.note or "").strip(),
         "their_tz": their_zone(a.their_tz), "start": iso(when), "minutes": int(s["call_minutes"]),
         "where": s["where"], "video_link": s.get("video_link", "") if s["where"] == "video" else "", "history": []}
    log(c, "Confirmed" + (" (outside the open times: %s)" % reason if reason else ""))
    save_call(root, c)
    mine, theirs = write_ics(root, c, s)
    say("Confirmed: %s, %d minute %s call (id: %s)." % (who(c), c["minutes"], c["where"], c["id"]))
    say_times(c, s)
    if reason:
        say("  Note: this was outside the open times (%s)." % reason)
    if c["where"] == "video" and not c["video_link"]:
        say("  No video link is saved. Ask for it before drafting the confirmation, or save one: set <folder> video_link https://...")
    if c["where"] == "phone" and not c["phone"]:
        say("  No phone number came with the request. Ask them for it in the confirmation.")
    say("Calendar files: %s (open it to put the call in your own calendar)" % mine)
    say("                %s (attach it to the confirmation)" % theirs)
    refresh_page(root, s)
    tracker_lines(c, s, "confirm")
    say("Next: draft the confirmation for them to send (references/messages.md). Nothing has been sent.")


def cmd_move(root, query, time, force=False):
    s = settings_of(root)
    zone = zone_of(s)
    c = find_call(root, query)
    when = parse_when(time, zone)
    reason = why_not_open(root, s, when, ignore=c["id"])
    if reason and not force:
        say("Not moved: %s is not open, because %s." % (nice_time(when, zone), reason))
        near = bookable(root, s, ignore=c["id"])[:6]
        if near:
            say("Open times: " + "; ".join(nice_time(t, zone, False) for t in near) + ".")
        sys.exit(1)
    old = call_span(c)[0]
    c["start"], c["seq"] = iso(when), int(c.get("seq") or 0) + 1
    log(c, "Moved from %s" % nice_time(old, zone))
    save_call(root, c)
    mine, theirs = write_ics(root, c, s)
    say("Moved: %s, from %s." % (who(c), nice_time(old, zone)))
    say_times(c, s)
    say("New calendar files: %s and %s. Opening one updates the event in most calendar apps; if two show, delete the old one." % (mine, theirs))
    refresh_page(root, s)
    tracker_lines(c, s, "move")
    say("Next: draft the note about the new time for them to send. Nothing has been sent.")


def cmd_cancel(root, query, why=""):
    s = settings_of(root)
    zone = zone_of(s)
    c = find_call(root, query)
    c["status"] = "canceled"
    log(c, "Canceled" + (": " + why if why else ""))
    save_call(root, c)
    remove_ics(root, c)
    say("Canceled: %s, %s. That time is open again." % (who(c), nice_time(call_span(c)[0], zone)))
    say("Their calendars are not changed by this: remove the event from your own calendar, and ask the client to remove theirs.")
    refresh_page(root, s)
    tracker_lines(c, s, "cancel")
    say("Next: draft the short note for them to send. Nothing has been sent.")


def cmd_list(root, everything=False):
    s = settings_of(root)
    zone = zone_of(s)
    calls = load_calls(root)
    shown = calls if everything else [c for c in active(calls) if call_span(c)[1] >= NOW]
    if not shown:
        say("No %scalls." % ("" if everything else "upcoming "))
        return
    for c in shown:
        start = call_span(c)[0]
        days = (start.astimezone(zone).date() - today_in(zone)).days
        when = "today" if days == 0 else ("tomorrow" if days == 1 else ("in %d days" % days if days > 0 else "%d days ago" % -days))
        say("%s  %s  %s, %s%s  [%s]" % (nice_time(start, zone), when, who(c), c.get("where", ""),
                                       "" if c.get("status") == "confirmed" else ", " + c.get("status", ""), c["id"]))
    say("%d call%s." % (len(shown), "" if len(shown) == 1 else "s"))


def cmd_show(root, query):
    s = settings_of(root)
    c = find_call(root, query, upcoming_only=False)
    say("%s (id: %s): %s" % (who(c), c["id"], c.get("status")))
    say_times(c, s)
    for label, key in (("Email", "email"), ("Phone", "phone"), (s.get("date_label") or "Wedding date", "date"), ("Note", "note"), ("Video link", "video_link")):
        if c.get(key):
            say("  %s: %s" % (label, c[key]))
    for h in c.get("history", []):
        say("  %s  %s" % (h["date"], h["what"]))


def cmd_published(root):
    s = settings_of(root)
    if not s.get("page", {}).get("folder"):
        fail("there is no page yet.")
    s["page"]["published"] = NOW.strftime("%Y-%m-%d %H:%M")
    s["page"]["changed"] = False
    save_settings(root, s)
    say("Noted: the page went online %s UTC. Times taken since then come off at the next publish." % s["page"]["published"])


def cmd_status(root):
    p = paths(root)
    if not os.path.isfile(p["settings"]):
        say("No booking folder in %s yet." % os.path.abspath(root))
        if is_site_folder(root):
            say("This is a website folder. Keep bookings in a separate folder beside it, for example ../studio-calls, "
                "or in the client tracker folder if there is one.")
        else:
            say("Start with: booking.py init <folder> \"<studio name>\"")
        return
    s = settings_of(root)
    say("%s: booking folder in %s" % (s["studio_name"] or "Bookings", os.path.abspath(root)))
    guess = computer_zone()
    say("Time zone: %s" % (s["timezone"] or "not set%s" % (" (this computer is set to %s; ask before using it)" % guess if guess else "")))
    say("Calls: %d minutes, by %s, %d minutes kept free around each, start times every %d minutes%s."
        % (s["call_minutes"], s["where"] or "phone or video (not set)", s["buffer_minutes"], s["step_minutes"],
           ", at most %d a day" % s["max_per_day"] if s["max_per_day"] else ""))
    say("Shown on the page: the next %d days, %s." % (s["days_ahead"], "with at least %s notice" % notice_text(s) if int(s["notice_hours"]) else "with no notice period"))
    if s["where"] == "video":
        say("Video link: %s" % (s["video_link"] or "not saved (it goes in the confirmation, never on the page)"))
    say("Email on the page: %s. Sign-off: %s. Reply promise: %s."
        % (s["email"] or "not set", s["sign_off"] or "not set", s["reply_promise"] or "not set"))
    say_hours(s)
    zone = zone_of(s) if s.get("timezone") else None
    if zone:
        coming = [b for b in s["blocks"] if parse_date(b.get("to") or b["from"]) >= today_in(zone)]
        for b in coming[:12]:
            say("Blocked: %s%s%s%s" % (b["from"], " to " + b["to"] if b.get("to") and b["to"] != b["from"] else "",
                                       " %s-%s" % (b["start"], b["end"]) if b.get("start") else "", " (%s)" % b["why"] if b.get("why") else ""))
        if s.get("skip_wedding_days") and os.path.isdir(os.path.join(root, "clients")):
            say("Wedding days booked in the client tracker here are kept free: %d upcoming."
                % sum(1 for d in wedding_days(root, s) if parse_date(d) >= today_in(zone)))
        upcoming = [c for c in active(load_calls(root)) if call_span(c)[1] >= NOW]
        say("Upcoming calls: %d.%s" % (len(upcoming), " Next: %s, %s." % (who(upcoming[0]), nice_time(call_span(upcoming[0])[0], zone)) if upcoming else ""))
        if any(s["hours"].get(d) for d in DAYS):
            say("Open times a visitor could pick right now: %d." % len(bookable(root, s)))
    page = s.get("page") or {}
    if not page.get("folder"):
        say("Page: not made yet.")
        return
    say("Page: %s (%s). Last written %s UTC." % (os.path.join(page["folder"], page["file"]),
                                                "inside the website" if page["mode"] == "site" else "standalone, requests by " + page.get("send", ""), page.get("built", "?")))
    if page.get("mode") == "site":
        say("Menu link: %s." % page.get("link", "off"))
    if page.get("changed"):
        say("The page has changed since it was last noted as published%s. Publish again so taken times come off."
            % (" (%s UTC)" % page["published"] if page.get("published") else ""))
    else:
        say("Published %s UTC, and nothing has changed since." % page.get("published", "?"))
    if zone:
        stock = slots_for(root, s, today_in(zone), STOCK_DAYS)
        if stock:
            say("The page carries times up to %s. Write it again before then." % nice_day(stock[-1].astimezone(zone).date()))


# ---------------------------------------------------------------- command line

def main(argv):
    global NOW
    if len(argv) < 2 or argv[1] in ("-h", "--help", "help"):
        say(__doc__)
        return
    args = list(argv[1:])
    if "--now" in args:       # for tests: pretend it is this moment (UTC), as 2027-03-01T14:00Z
        i = args.index("--now")
        NOW = from_iso(args[i + 1])
        del args[i:i + 2]
    cmd, rest = args[0], args[1:]
    if cmd == "init":
        cmd_init(rest[0] if rest else ".", rest[1] if len(rest) > 1 else None)
    elif cmd == "set":
        cmd_set(rest[0] if rest else ".", rest[1:])
    elif cmd == "hours":
        if len(rest) < 3:
            fail("use: hours <folder> <days> <start-end> [<start-end> ...]   or   hours <folder> <days> off")
        cmd_hours(rest[0], rest[1], rest[2:])
    elif cmd == "block":
        if len(rest) < 2:
            fail("use: block <folder> <date> [<to date>] [HH:MM-HH:MM] [\"why\"]")
        cmd_block(rest[0], rest[1:])
    elif cmd == "unblock":
        if len(rest) != 2:
            fail("use: unblock <folder> <date>")
        cmd_unblock(rest[0], rest[1])
    elif cmd in ("open", "page", "confirm", "move", "list"):
        p = argparse.ArgumentParser(prog="booking.py " + cmd, add_help=False)
        p.add_argument("folder", nargs="?", default=".")
        if cmd == "open":
            p.add_argument("--days", type=int)
            a = p.parse_args(rest)
            cmd_open(a.folder, a.days)
        elif cmd == "page":
            for flag in ("--site", "--standalone", "--send", "--action", "--name", "--home"):
                p.add_argument(flag)
            p.add_argument("--force", action="store_true")
            a = p.parse_args(rest)
            cmd_page(a.folder, a.site, a.standalone, a.send, a.action, a.name, a.home, a.force)
        elif cmd == "confirm":
            for flag in ("--name", "--email", "--time", "--partner", "--phone", "--date", "--note", "--their-tz"):
                p.add_argument(flag)
            p.add_argument("--force", action="store_true")
            a = p.parse_args(rest)
            if not a.time:
                fail("say which time: --time \"...\"")
            cmd_confirm(a.folder, a)
        elif cmd == "move":
            p.add_argument("call")
            p.add_argument("--time", required=True)
            p.add_argument("--force", action="store_true")
            a = p.parse_args(rest)
            cmd_move(a.folder, a.call, a.time, a.force)
        else:
            p.add_argument("--all", action="store_true")
            a = p.parse_args(rest)
            cmd_list(a.folder, a.all)
    elif cmd == "link":
        if len(rest) != 2:
            fail("use: link <folder> on|off")
        cmd_link(rest[0], rest[1].lower())
    elif cmd == "cancel":
        if len(rest) < 2:
            fail("use: cancel <folder> <call> [\"why\"]")
        cmd_cancel(rest[0], rest[1], " ".join(rest[2:]))
    elif cmd == "show":
        if len(rest) != 2:
            fail("use: show <folder> <call>")
        cmd_show(rest[0], rest[1])
    elif cmd == "published":
        cmd_published(rest[0] if rest else ".")
    elif cmd == "status":
        cmd_status(rest[0] if rest else ".")
    else:
        fail("unknown command '%s'. Run with help." % cmd)


if __name__ == "__main__":
    main(sys.argv)
