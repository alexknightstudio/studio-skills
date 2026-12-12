# Phase 8: check it like a couple would

Two passes: the automated check, then your own eyes.

## 1. The automated check

```bash
python3 SKILL_DIR/scripts/check.py .
```

It reports, page by page:
- placeholder text and template leftovers (`[brackets]`, lorem ipsum in review and message blocks, "Studio Name", `yourdomain`, placeholder images)
- links and images that point at files that do not exist
- images with missing or bracketed descriptions
- photos that are too heavy
- pages missing a title, description or main heading, and titles or descriptions that repeat
- headers or footers that differ between pages
- forms missing the fields Netlify needs
- brand colors that fail contrast
- anything inside `site/` that should not be published

If the Client Tracker skill has put its locked admin page in the site (`admin/index.html`), the check leaves that page alone and says so under Notes. It is an unlock screen with no menu, footer or search description on purpose. Do not add it to the menu or the sitemap. The same goes for private client galleries from the Client Gallery skill (under `g/`): the check counts them under Notes and leaves them alone.

Fix everything under **Must fix**. Go through **Should fix** with them; some are choices (a missing phone number is fine). Run it again until Must fix is empty.

## 2. Look at it

Open every page in the preview at phone width (375) and laptop width (1440). Look for:
- text over a busy part of a photo, or a face cut off by a crop
- anything that runs off the side of the screen on a phone
- photos that look soft or stretched
- buttons and menu links: click every one
- the menu opening and closing on a phone
- the top bar: light over the top photo on the home, about, pricing and wedding story pages, solid once you scroll past it, and readable over every hero photo they chose
- the contact form: every field usable on a phone, the date picker working

Then read the site once, top to bottom, as a couple who has never heard of this photographer. In the first screen, is it clear what they shoot and where? Is there one obvious next step on every page? Tell the photographer what you would change and let them decide.

## 3. Their turn

Ask them to open it on their own phone if they can (same wifi: give them the computer's local address and port) and to read every word once. Typos in names and venues are the errors that embarrass them later.

Record the phase and save an undo point.
