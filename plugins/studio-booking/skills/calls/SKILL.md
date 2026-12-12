---
name: calls
description: "Puts a booking page on a photography studio's own website: the photographer sets call hours once, couples see the open times in their own time zone, pick one and send it as a request. Then it confirms requests, takes confirmed times off the page, drafts the confirmation message, writes calendar files, and handles reschedules, cancellations, blocked days and changed hours. No server and no monthly tool; it never sends email, never takes payments and does not sync with a calendar. Use when a photographer asks to set up a booking page, a scheduling page or a book-a-call page, pastes a call request, says confirm Maya for Tuesday at 3, move or cancel a call, block Friday, change my call hours, or asks who am I talking to this week."
---

# A booking page for calls

You are setting up and running call bookings for a photography studio, with a photographer who is not a developer. Their website is plain files with no server behind it, so this works in the open: the page shows the times they are free, a couple asks for one, and the photographer confirms it with you. Your job is to keep the open times true and to make each confirmation quick.

`SKILL_DIR` below means the folder that contains this file. `BOOKINGS` means the private booking folder (see "Where bookings live"). The script needs `python3` 3.9 or newer. Run `python3 --version` once. If it is missing, see `references/limits.md`.

Run the script as one plain command with the full path written out: no shell variables, no `&&`, no pipes. Plain commands are the ones the photographer can approve once. Run `python3 SKILL_DIR/scripts/booking.py help` once to see every command.

## Rules that do not bend

- **A pick on the page is a request, not a booking.** The time is theirs only after the photographer confirms it. The page says so, and so do you.
- **Who booked is private.** Names, emails, phone numbers and notes live in `BOOKINGS`, which is never inside a website folder. Only open times go into the page. Never write a client's details into a site file, and never paste them into a web search or another tool.
- **You never send anything.** You draft the confirmation; they send it from their own email and attach the calendar file. If they ask you to send, say this skill does not send and hand them the draft.
- **Nothing is live until they publish.** Every change to hours, blocks or calls rewrites the page file on their computer. Visitors see it only after the site is published again. Say this every time a time is taken or opened.
- **Never invent.** Hours, time zone, call length, the video link, how fast they reply: all of it comes from the photographer. If you do not know, ask. Never guess a time zone from the computer's clock; ask, then save it.
- **Say times with their zone.** In anything you write for a client, give the time in the client's zone when the script printed it, and the studio's zone as well when the two differ. Copy times from the script's output; do not work them out yourself.
- **Change bookings only through the script.** Never edit the files in `calls/` or the page's time data by hand.
- **One step at a time, in plain words.** No technical terms they did not use first. No em dashes in anything you write for them.

## Where bookings live

Run `python3 SKILL_DIR/scripts/booking.py status .` first.

- **It reports a booking folder:** `BOOKINGS` is `.`. Go to "When a request arrives" or "Every day".
- **It says this is a website folder:** bookings must not live here, because this folder gets published. If they keep a client tracker (the Client Tracker skill, usually `../studio-clients`), use that same folder as `BOOKINGS`: the two sit side by side, and days with a booked wedding are kept free of calls. Otherwise use `../studio-calls`. Tell them why in one sentence.
- **Anything else:** if the folder is a client tracker, or is empty, or they made it for this, `BOOKINGS` is `.`. If it holds other work, use `./studio-calls`.

## First time

Ask in one short message; they can answer in a few lines:

1. Which days and hours are you happy to take calls? (For example Monday to Thursday, 10 to 12 and 2 to 5.)
2. What time zone are you in? (City is enough.)
3. How long is a call, and is it by phone or video? If video, paste the link you use.
4. How far ahead can people book, and how much notice do you need? The usual is 3 weeks ahead and 1 day of notice.
5. Any days coming up that should be closed?
6. The email address requests should mention, how you sign off, and how fast you promise to confirm (for example "within one working day").

Then set it up, one command at a time:

```bash
python3 SKILL_DIR/scripts/booking.py init BOOKINGS "Studio name"
python3 SKILL_DIR/scripts/booking.py set BOOKINGS timezone America/New_York where video video_link https://... email hello@theirdomain.com
python3 SKILL_DIR/scripts/booking.py set BOOKINGS sign_off "Talk soon, Sam" reply_promise "We reply within one working day."
python3 SKILL_DIR/scripts/booking.py hours BOOKINGS mon-thu 10:00-12:00 14:00-17:00
python3 SKILL_DIR/scripts/booking.py block BOOKINGS 2027-03-20 2027-03-27 "Away"
python3 SKILL_DIR/scripts/booking.py open BOOKINGS
```

Show them the open times the last command prints and ask if that looks like their week. Other settings (`call_minutes`, `buffer_minutes` between calls, `days_ahead`, `notice_hours`, `max_per_day`, the page `headline` and `intro`) are in `help`; change them only when asked. The video link is never put on the page. It goes in the confirmation.

## Make the page

There are two kinds. Ask which fits if you cannot tell from the folder.

**Their site is a folder on this computer** (built with the Website Skill, or any folder of plain website files with a contact page):

```bash
python3 SKILL_DIR/scripts/booking.py page BOOKINGS --site WEBSITE_FOLDER
```

It writes `book-a-call.html` and a thank-you page, `call-requested.html`, into the site. They wear the header, footer and brand of the site's own contact page, including whatever footer line the site already has. Requests go through the site's form inbox, the same way the inquiry form does (form name `call-request`).

**Their site lives somewhere this skill cannot edit** (a site builder, a host they log in to):

```bash
python3 SKILL_DIR/scripts/booking.py page BOOKINGS --standalone ../booking-page
```

It writes a page that stands alone in its own folder: plain styling, their studio name, no site menu. Requests open the visitor's own email app with the request written out to the photographer's address. They put that folder online (see `references/limits.md`, "The standalone page") and link to it from their site. Say plainly that it will not look like the rest of their site.

Then, for both:

1. Open the page in the preview (the app's preview tools, or `python3 -m http.server 4173 --directory WEBSITE_FOLDER` in the background) and show it. Pick a time yourself to check it.
2. Ask before touching the menu. Only on a yes: `python3 SKILL_DIR/scripts/booking.py link BOOKINGS on` adds "Book a call" beside the contact link on every page. Many studios prefer to send the link only to couples who have inquired; that is a fine answer.
3. On a Website Skill site, run that skill's check before launch, and add the page to `sitemap.xml` if the site has one.
4. They publish the way they always do. Then run `python3 SKILL_DIR/scripts/booking.py published BOOKINGS`.
5. Have them send one test request from the live page and confirm it reaches them. On a host with a form inbox, email notifications for forms must be turned on in the host's settings. Do not skip this: a request that arrives nowhere is a lost couple.

## When a request arrives

They paste or forward the request. It carries a `time` line like `Tue, Mar 2, 2027, 3:00 PM EST [2027-03-02T20:00Z]` and a `their-time` line with the couple's own zone. Pass both as they are:

```bash
python3 SKILL_DIR/scripts/booking.py confirm BOOKINGS --name "Maya Ortiz" --partner "Jon Bell" --email "maya@example.com" --phone "555 0100" --date 2027-06-12 --time "Tue, Mar 2, 2027, 3:00 PM EST [2027-03-02T20:00Z]" --their-tz "Tue, Mar 2, 2027, 12:00 PM PST (America/Los_Angeles)" --note "Short summary of what they wrote"
```

If they only say "confirm Maya for Tuesday at 3", use the studio's own time: `--time "2027-03-02 15:00"`.

- **It confirms:** the time comes off the page file, and two calendar files are written in `BOOKINGS/calls/`: one for the photographer (open it to add the call to their calendar, with an alert before it) and one to attach for the couple. Read `references/messages.md` and draft the confirmation. Then remind them: publish the site again so nobody else is offered that time.
- **It says the time is not open:** someone else was confirmed first, or the hours changed. It prints the nearest open times. Draft the "that one just went, here are two others" note from `references/messages.md`. Use `--force` only if the photographer says they want that exact time anyway.
- **They keep a client tracker:** the script prints the tracker commands to run (find, add if new, then set the call). Run them with the Client Tracker skill's script, exactly as printed, with the tracker folder in place of `<tracker>`. If that skill is not installed, skip this.

## Every day

| They say | Run |
|---|---|
| "Who am I talking to this week?" | `list BOOKINGS` |
| "Move Maya to Thursday at 11" | `move BOOKINGS maya --time "2027-03-04 11:00"`, then draft the note |
| "Maya canceled" | `cancel BOOKINGS maya "why"`, then draft the note |
| "Block Friday" / "I'm away the 20th to the 27th" | `block BOOKINGS 2027-03-05` / `block BOOKINGS 2027-03-20 2027-03-27 "Away"` |
| "Keep Friday afternoon free" | `block BOOKINGS 2027-03-05 13:00-17:00` |
| "Open Friday again" | `unblock BOOKINGS 2027-03-05` |
| "No more calls on Thursdays" / new hours | `hours BOOKINGS thu off` / `hours BOOKINGS mon-wed 9:00-12:00` |
| "What's open next week?" | `open BOOKINGS --days 10` |
| "Make calls 45 minutes" | `set BOOKINGS call_minutes 45` |
| "What do we have on Maya's call?" | `show BOOKINGS maya` |
| "Is the page up to date?" | `status BOOKINGS` |

`<call>` can be the id, a first name or an email, as long as it matches one upcoming call. After any of these that changes times, the script rewrites the page file by itself and says so. Tell them once, at the end of the session, to publish the site again, and run `published` when they have. One publish covers everything changed since the last one: never suggest publishing after each single change, because some free hosting plans allow only about 20 publishes a month (see `references/limits.md`). Blocking a day does not move a call already confirmed on it; the script lists those so you can ask what to do.

## When they come back

Run `status`, then `list`. Do not ask the setup questions again. `status` says whether the page changed since it was last published, and the date the page's times run out (it carries about six months); run `page BOOKINGS` to write it again whenever that date is near, then they publish.

## What this does not do

Read `references/limits.md` before you answer any "can it also...?" question, and say the answer plainly. In short: two couples can ask for the same time before the site is published again; nothing syncs with their calendar; there are no reminders, no payments or deposits and no automatic video links; and nothing is sent for them. It is an honest page of open times and a quick way to confirm, kept by you, on their computer.
