# What this skill does not do

Say these plainly when they come up. A photographer who expects more than this will find out in front of a client.

- **No password and no client login.** The private link is the only thing between the photos and anyone else. There is no passphrase screen on purpose: on plain files it could only hide the page, not the photo files behind it, and calling that a lock would not be true.
- **No expiry that enforces itself.** "Available until" is a line on the page and a flag in `list`. The gallery stays online until they take it down and publish again.
- **No record of who looked.** No view counts, no download counts, no "the couple opened it" notice.
- **Nothing is sold.** No prints, no products, no price list, no cart, no payments, no tips.
- **Photos only.** No video and no slideshow with music.
- **No finding people or things in photos.** No search of any kind inside a gallery.
- **No album design** and no proofing rounds. Favorites are one list of numbers.
- **Nothing is sent by itself.** No delivery email, no reminder before the end date, no nudge to choose favorites. The skill drafts a message; they send it.
- **Favorites live in one browser.** They are kept on the phone or computer the client chose them on until the client sends them. They do not follow the client to another device, two people do not share one list, and clearing the browser's data clears them.
- **No comments, no hidden photos, no separate views.** Everyone with the link sees the same gallery.
- **No guest uploads.**
- **No "download all" made here.** Web-size photos are saved one at a time. Everything at full size comes from the photographer's own storage link, and how long that link works is up to that storage.
- **No domain setup.** The gallery sits under the address the site or folder is published at.
- **No bringing galleries over** from another system. A gallery is made from a folder of photos on this computer.
- **Not a backup.** The gallery holds small copies. If the originals are lost, the gallery cannot give them back.

## Privacy, in plain words

What protects a gallery:

- **An address nobody can guess.** The last part is 16 random characters from the computer's secure random source. Guessing it is not practical.
- **Search engines are told to stay out.** Every gallery page carries a do-not-list tag. On hosts that read a `_headers` file (Netlify and Cloudflare Pages do), the same instruction is sent with every file under `/g/`, photos included, along with an instruction to browsers not to pass the address on when a link is clicked. The script adds that rule once and removes it with the last gallery.
- **It is never linked.** Not from the menu, a post, or the sitemap. `robots.txt` is left alone on purpose: listing a gallery there would publish its address, and blocking the folder there would stop a search engine from ever reading the do-not-list tag.
- **Details are removed from the web copies.** Location, camera, lens and serial number, capture time, captions, keywords, editing software and embedded previews are taken out. The creator and copyright lines are kept if the original had them, and the color profile is kept so the photos look right. Photos are published under numbers, so the original file names are not online.

What does not protect it:

- **Anyone with the link sees everything,** and can save it. Links get forwarded, posted in group chats, left in browser history on shared computers, and synced between a person's devices.
- **A link cannot be recalled.** `relink` gives the gallery a new address after the next publish, but nothing that was already seen or saved comes back.
- **The do-not-list instruction is a request.** The well-known search engines follow it. A badly behaved crawler that somehow learned the address would not.
- **On a host that does not read `_headers`,** only the page carries the do-not-list tag; the photo files do not. They are still only reachable by someone who knows the address.
- **What is in the photo is in the photo.** Faces, house numbers, name cards, a child's school crest. Removing file details does not change the picture.

If the photos would hurt someone if they got out (boudoir, births, anything involving children that the parents want kept close, anything under a privacy agreement), a link-only page is not enough. Say so, and see "When it is the wrong tool".

What is kept on their computer: the gallery's settings, with the client's names, the original file names and where the photo folder is, in `.studio/galleries/` inside the project folder. That folder is never published. In a website project it is included in that project's saved undo points on this computer, so the project folder should not be uploaded whole to a public code-sharing site. The script makes no network connections. A favorites list sent through the host's form service is stored by that host under the photographer's account: the name the client typed, their note and the photo numbers. The names and details typed into a conversation are handled by Claude like anything else they type; that is between them and their Claude account settings.

## Size and cost

A gallery is real files on a real host, and hosts count them. Read `hosting.md` before a gallery of more than about 120 photos goes online, and whenever the script prints a size warning. The thing to protect is the photographer's website: on some free plans a busy gallery can use up the allowance the whole site depends on.

## When it is the wrong tool

Be honest if they describe a studio this does not fit:

- galleries that need a password, a login for each person, or a record of who viewed and downloaded;
- selling prints or products from the gallery;
- delivering films;
- every full wedding online at full size, year after year, with guests downloading freely;
- clients who expect reminders and a polished app without the photographer doing anything.

Tell them a hosted gallery service does those things and this does not. This skill suits a photographer who wants a simple private page on hosting they control, and who is comfortable with link-only privacy.

## If python3 or a resize tool is missing

Check first: `python3 --version`.

- **Mac, and a window asks to install "command line developer tools":** that is Apple's own installer. Tell them to click Install, wait five to ten minutes, then try again. The Mac's built-in tool does the resizing; nothing else is needed.
- **Windows:** try `py --version` and use `py` in place of `python3`. If neither exists, they can install Python from the Microsoft Store (search "Python", publisher Python Software Foundation). Ask before sending them there.
- **The script says it has nothing to resize photos with** (Windows and Linux): it needs Pillow. Ask first, then run `python3 -m pip install Pillow`.
- **HEIC files** open with the Mac's built-in tool. Elsewhere, ask them to export JPEGs.
- **They would rather not install anything:** there is no by-hand version of this worth doing. Resizing hundreds of photos and removing their details needs a tool. Tell them so, and suggest sharing a folder from the storage they already use.
