# What this skill does not do

Say these plainly when they come up, and say what to do about each. A photographer who expects a live booking system will stop trusting this the first time two couples ask for the same slot.

- **Two couples can ask for the same time.** The page is a plain file. A time disappears from it only after a call is confirmed here and the site is published again. Until then anyone can still pick it. What to do: confirm requests the day they arrive, publish again once that day (one publish covers every change made since the last one), and keep the wording on the page ("this sends a request"). When a second request comes for a taken time, `confirm` refuses it and prints the nearest open times; send the "other times" note from `messages.md`. For a studio that gets several requests a day this is the wrong tool; see the last section.
- **Times vanish only after a republish.** The script rewrites the page file on the computer at once. The copy online does not change until the site is put online again. `status` says whether the page changed since it was last published. Run `published` each time they publish so that stays true.
- **Publishing is not free to repeat on every host.** Publishing has a budget on some hosts. On Netlify accounts opened since September 4, 2025, the free plan gives 300 credits a month, each publish of the live site uses 15, and when the credits run out every site on the account is paused until the next month. That is at most 20 publishes a month before any visitors are counted. Older accounts are on the earlier free plan and do not have this. So publish once for several changes, not after each one. For this page that means: confirm the day's requests together and publish once, and never publish after each single change. A studio confirming a call or two a week is well inside the budget. If they are unsure which plan they are on, ask them to open the billing page of their host account and say whether it shows credits.
- **It does not sync with any calendar.** It cannot see their calendar and nothing is added to it for them. A shoot, a dentist or a holiday must be blocked here by telling you. What to do: keep the call hours to windows they really hold free, block days as they fill, and open the "for you" calendar file after each confirmation so the call lands in their own calendar.
- **It knows wedding days only from the client tracker.** If a Client Tracker lives in the same folder, days with a booked wedding are kept free of calls. Engagement sessions, travel and anything not in the tracker are not known.
- **No reminders.** Nothing emails or texts anyone before a call. The calendar file the couple gets is what puts the call in their calendar, and the photographer's own copy carries an alert before the call. If they want a nudge the day before, draft it (`messages.md`) for them to send.
- **No payments or deposits.** The page takes no money and asks for no card. If they charge for a session, that happens wherever they already take payments.
- **No automatic video links.** The page never shows the link and none is created per call. They save one standing link in the settings and it goes into the confirmation and the calendar file. If their video tool makes a new link per meeting, they paste it into the draft themselves.
- **Nothing is sent for them.** No confirmation, no calendar invitation, no change notice. Each is a draft or a file they send from their own email.
- **Moved and canceled calls do not update anyone's calendar.** A moved call gets fresh calendar files; opening one updates the event in most calendar apps, and if two events show, the old one is deleted by hand. A canceled call is removed by hand on both sides. Say so in the note.
- **One person, one calendar.** There are no team members, no second shooter's hours, no round robin. One set of hours, one kind of call.
- **The page carries about six months of times.** After that it shows none until it is written again. `status` gives the date. Writing it again takes one command and a publish.
- **Requests arrive wherever the form sends them.** On a site with a form inbox, the host must be set to email new submissions to the photographer, and one test request from the live page proves it. If requests go quiet, check that first.
- **It does not back itself up.** The booking folder is ordinary files. Include it in whatever backs up their photos.

## Time zones

- The studio's time zone is saved once, by its region and city name. Call hours are in that zone. Clock changes are handled: 10:00 stays 10:00 studio time through the change, and a start time that the clock skips on the change night is not offered.
- A visitor sees times in the zone their own device is set to, and the page says which zone that is. If their device is set wrongly, the times they see are wrong; the request still carries the exact time, so the confirmation message is what settles it. That is why every confirmation states the time with its zone.
- With JavaScript turned off, the page lists the open times in the studio's zone and says so.
- On Windows, Python may have no list of time zones. If the script says so, run `py -m pip install tzdata` once.

## Privacy, in plain words

The booking folder is ordinary files in a folder they choose, never inside a website folder; the script refuses to make it there and refuses to write a page into it. The script makes no network connections. The page that goes online holds the open times, the studio's time zone, the call length and, if they set one, the studio's email address. It never holds who booked, or which times were taken by whom: a taken time is simply missing. What a couple types into the form goes to the photographer through the site's form inbox or the couple's own email, not through this skill. Requests pasted into a conversation are handled by Claude like anything else they type.

## The standalone page

For a site this skill cannot edit, the page is a folder with two files that works on any host:

- **Requests by email (the default).** Pressing the button opens the visitor's email app with the request written out, addressed to the photographer. Nothing arrives until the visitor presses send there, and it does nothing on a device with no email app set up. It needs no account anywhere. The photographer's address is visible in the page.
- **Requests through a form inbox.** If they put the folder on a host that collects form submissions for plain pages, make the page with `--send netlify`. If they already have a form address from a form service, use `--send url --action https://...`. Then requests arrive like any other form message.
- It has plain styling and their studio name. It does not copy their site's header, fonts or menu. `--home https://their-site` makes the studio name link back to their site.
- They link to it from their site with a button or a menu item, made in their site's own editor.

## No Python on this computer

The script needs Python 3.9 or newer. On a Mac, running `python3` once offers to install it. On Windows, install it from python.org and tick "Add to PATH". Without Python this skill cannot keep the times true, so do not write a booking page by hand.

## When it is the wrong tool

Be honest if they describe a studio this does not fit: several requests a day, instant confirmation with no one looking, calendar sync, automatic reminders, deposits at booking, several people's calendars, or a photographer who will not open Claude when a request comes in. A hosted scheduling system does those things and this does not.
