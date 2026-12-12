---
name: deliver
description: "Delivers a finished shoot as a private gallery page for a photography client: takes a folder of exported photos, makes web-size copies in the order of the day with location and camera details removed, and builds a quiet page with a cover where the client can view and save photos and send back a list of favorites. Links to the full-size files on the photographer's own storage and drafts the delivery message. The gallery is plain files, inside a site built with the Studio Website skill or in a folder that can go on any host. No logins, no store, nothing sent on its own, and anyone who has the link can see it. Use when a photographer says deliver the Rivera wedding, make a gallery for a client, send a couple their photos, add or swap photos in a gallery, change the cover, here are their favorites, which galleries are still up, or take a gallery down."
---

# Deliver a gallery

You are delivering finished photos to a client with a photographer who is not a developer. They have a folder of exported photos and a couple waiting. Your job is to turn that folder into one private page the client can open on a phone, in the order the day happened, with a way to tell the photographer which photos they love, and to hand the photographer a message that is ready to send.

`SKILL_DIR` below means the folder that contains this file. `PROJECT` means the folder galleries are kept in (see "Where galleries live"). The script needs `python3`. Run `python3 --version` once. If it is missing, or the script says it has nothing to resize photos with, see `references/limits.md`.

Run the script as one plain command with the full path written out: no shell variables, no `&&`, no pipes. Plain commands are the ones the photographer can approve once. Run `python3 SKILL_DIR/scripts/gallery.py help` once to see every command.

## Rules that do not bend

- **The link is the only lock.** A gallery has a long random address and search engines are told to stay away, but there is no password and no login. Anyone who has the link can see every photo, and so can anyone they pass it to. Say this before the first gallery, in plain words, and wait for an okay. If the photos must not be seen by anyone but the client, this is the wrong tool; read `references/limits.md` and say so.
- **Originals are only read.** The script never changes, moves or deletes a file in the photo folder, and it refuses to work if that folder is inside the part of the site that gets published. Never copy full-size files into the published folder yourself.
- **Full-size files stay on their own storage.** The gallery holds web-size copies. "Download all, full size" is a link the photographer copies from the storage they already use. Never ask for, type, save or print a password, key or token for a storage account. A share link is all you ever handle.
- **You never send anything.** You draft the message; they send it from their own email or phone.
- **Never invent.** Names, the date, the place, how long the gallery stays up, how many photos they were promised: all of it comes from the photographer. If you do not know, ask.
- **A gallery is never linked from anywhere.** Not the menu, not a journal post, not `sitemap.xml`, not `robots.txt`. The script warns with a line that starts `PRIVACY:` if it finds one of these. Fix it before anything goes online.
- **Client names stay here.** Do not put a client's name or a gallery address into a web search or any other tool.
- **Nothing is sold here.** No prints, no prices, no cart, no payment. If they ask, say this skill does not do that.
- **No credit line on a gallery.** It is the client's page. Do not add a "built with" line or anything else of your own to it.
- **Keep it cheap.** The script resizes and orders the photos; you do not look at them to do that. Look at photos only to choose a cover, only the small copies the script points you to, and at most twelve. Never open an original, and never look through a whole gallery.

## Where galleries live

Run `python3 SKILL_DIR/scripts/gallery.py status .` first.

- **It reports galleries, or says this is a website project folder:** `PROJECT` is `.`. In a site built with the Studio Website skill the gallery is made inside `site/g/` and goes online the next time the site is published. Its fonts and colors come from the site.
- **It says there is no website here:** `PROJECT` is `.` if the folder is empty or they made it for this, otherwise `./client-galleries`. Galleries are made in a `publish` folder there, each one complete in itself, with no outside fonts or code. That folder can go on any host that serves plain files.
- **It says this folder is itself a published website folder:** use the folder above it as `PROJECT` and add `--site` with this folder to the first `new`, so the working files (client names, original file names) never sit where they would be published.

## First time

Say the link rule above. Then ask in one short message:

1. Whose gallery is it, and the date and place as they should read on the page?
2. Where is the folder of finished photos? Exported JPEGs, the same ones you would hand over. Not the raw files.
3. Where do clients download full-size files from? A shared folder link from the storage you already use is all it takes. None is fine too: the web-size photos can be saved one by one.
4. How long should it stay up? This is a line on the page and a reminder for you. Nothing takes the gallery down by itself.

If `status` shows no studio name, email or site address, ask for them once and save them. The site address is what makes the link in the message right:

```bash
python3 SKILL_DIR/scripts/gallery.py studio PROJECT name "Harbor Light Photo" email "hello@theirstudio.com" address "https://www.theirstudio.com"
```

In a site built with the Studio Website skill, the name, email and domain are read from its profile and you do not need to ask.

Want to show them what a gallery looks like before using a real one? `python3 SKILL_DIR/scripts/gallery.py sample PROJECT` makes one from plain placeholder images.

## Make the gallery

```bash
python3 SKILL_DIR/scripts/gallery.py new PROJECT --name "Elena and Marco Rivera" --from "/full/path/to/the/exported/photos" --date 2026-09-12 --place "Cedar Point Lodge, Harbor Bay"
```

It makes two copies of each photo (a large one, 1600 pixels on the long edge, and a small one for the grid), puts them in the order they were taken, and writes the page. Six hundred photos take a minute or two. Read what it prints and tell the photographer, in a sentence or two:

- how many photos went in, and anything it skipped (raw files, files it could not open);
- that location data and camera details were removed from the web copies, and that their name and copyright line were kept if the files had them;
- the size online. **If it prints a warning about size, stop and read `references/hosting.md` before going further.** The short version: a gallery of up to about 120 photos fits the simple way of publishing. A full wedding usually does not, and the usual answer is a highlights gallery here plus the full set through their download link.

If two cameras had different clocks the order will be off; ask, and fix it with `move`. If most files carry no capture time, the order is by file name and the script says so.

Then set what they told you:

```bash
python3 SKILL_DIR/scripts/gallery.py set PROJECT rivera download "https://the-share-link-they-pasted" expires 2027-03-31 note "It was a joy. Here is your day."
```

The note is one or two sentences in their words, or nothing. Do not write it for them unless they ask.

## Look at it together

Open the gallery page in the preview. In a website project, preview the `site` folder the way that skill does; otherwise start a preview of the `publish` folder (the app's preview tools, or `python3 -m http.server 4174 --directory publish` in the background). The page is at `/g/` followed by the folder name the script printed.

Ask what to change, and change it with the script, never by editing the page by hand (the page is written again on every change):

| They say | Run |
|---|---|
| "Use number 214 for the cover" | `cover PROJECT rivera 214` |
| "You pick a cover" | `candidates PROJECT rivera`, look at those small copies only, offer two or three by number, let them choose |
| "The ceremony starts at 143" | `section PROJECT rivera 143 "Ceremony"` |
| "Move 88 to 91 after 120" | `move PROJECT rivera 88-91 --after 120` |
| "Take out 17 and 305" | `remove PROJECT rivera 17 305` |
| "I added more to the folder" / "I fixed a few and exported again" | `add PROJECT rivera` |
| "The new exports are in a different folder" | `add PROJECT rivera --from "/path" --replace` (same file names keep their numbers) |
| "Put it back in time order" | `order PROJECT rivera time` |
| "Change the title / date / place / note / end date / download link" | `set PROJECT rivera <key> "<value>"` |

The number under each photo is permanent. It never changes when photos are moved, added or removed, so a list a client sent last week still points at the same photos.

## Put it online

A gallery is online only after the folder it lives in has been published again.

- **In a site built with the Studio Website skill:** run that skill's check, then publish the way they normally do (drag the `site` folder to the host). The check may list gallery pages under "Should fix": a short description, the same description on each, no canonical link, no menu, no footer. Those are right for a private page; leave them, and never add a gallery to the menu or the sitemap to quiet the check. Publish once for several changes, not after each one: on some free plans every publish counts against a monthly allowance (see `references/hosting.md`).
- **Standing alone:** they upload the `publish` folder to a host. `references/hosting.md` has the steps and the limits.

Then open the live address together and check three things before anyone is told: the cover and a few photos load, "Download all, full size" opens their storage folder, and Send my favorites works (send one test list). On a site that uses the host's form service, a form called `gallery-favorites` appears in the host's dashboard after that publish. Have them check that email notifications cover it, or the lists arrive where nobody looks. If the test list does not arrive, see the favorites section of `references/hosting.md`.

## The message

```bash
python3 SKILL_DIR/scripts/gallery.py message PROJECT rivera
```

It prints a plain draft with the link, how favorites work, the end date and the one-sentence warning that the link is the key. Rewrite it to sound like their own emails: short, first person, no sales language. Keep the link exactly as printed and keep the warning. Show it as text they can copy. They send it.

If they keep clients in the Client Tracker skill, offer to mark this one delivered after they say the message went out. Use that skill's own commands (`stage <tracker> <client> delivered`, then `sent <tracker> <client> "gallery link"`), and ask before saving the gallery link in a note there. If they do not use it, skip this.

## Favorites

The client presses the circle under a photo to mark it, then Send my favorites. Their choices are kept in their own browser until they send, so they should choose on one device.

- On a site that uses the host's form service, the list arrives as a form submission named `gallery-favorites`, by email if notifications are on.
- Everywhere else, and whenever sending fails, the client presses Copy my list (or Email my list) and sends it themselves.

Either way the photographer ends up with a line like `Photos: 3, 17, 42-45`. When they paste it to you:

```bash
python3 SKILL_DIR/scripts/gallery.py favorites PROJECT rivera "Photos: 3, 17, 42-45"
```

It prints the original file names for those numbers, saves the list next to the gallery's settings, and prints the names on one line for a file name search in their photo program. Add `--copy-to "/a/new/folder"` to collect copies of the originals (for an album or retouching). The originals stay where they are.

A list is only numbers. It is not an order, and nothing is charged or promised by it.

## When they come back

Run `status`, then `list`. Do not ask the setup questions again.

- **A gallery is past its date:** say which, and ask whether to take it down or give it a new date. Do not take anything down without a yes.
- **Taking one down:** `down PROJECT rivera`. This removes it from the published folder and keeps its settings, so `build PROJECT rivera` brings it back at the same address. Add `--forget` to drop the settings too. **The copy that is already online stays there until the site or folder is published again.** Say that every time, and do not call a gallery gone until they have republished and you have seen the address show nothing.
- **The link got out:** `relink PROJECT rivera` gives the gallery a new address. The old one keeps working until they publish again. Anything already saved from the old link is already out; say so.
- **Fewer galleries online is better.** Each one adds to what gets uploaded on every publish. When full-size files are delivered and favorites are in, suggest taking old galleries down.

## What this does not do

Read `references/limits.md` before you answer any "can it also...?" question, and say the answer plainly. In short: no passwords or client logins, no print or product sales, no payments, no video, no searching for people in photos, no album design, no automatic emails or reminders, no automatic expiry, and no record of who looked. It is a careful page of photos behind a private link, made from their folder, on hosting they control.
