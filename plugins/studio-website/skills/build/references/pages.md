# Phase 6: the pages

Home first. Approved. Then the rest follow the same rules.

## What every page needs

- Their words from `my-copy.md`, tightened where they repeat, written against `voice_notes`. Show every line you change, old and new.
- Their photos from `site/images/`, each with the `alt` from `.studio/photos.json`.
- A unique `<title>` and `<meta name="description">` that names what they shoot and where. About 60 characters for the title, 150 for the description.
- One `<h1>`.
- No `[brackets]` left, unless you are still waiting on an answer. Keep a short list of what you are waiting on and ask at the end of the page, not mid-way.

Keep the section structure and class names. Change the layout only if they ask.

## Headlines

Headlines are set in capitals with one short connector word in lowercase italics ("with a", "to", "by", "the"). In the page that word is wrapped in `<em>`: `<h2 class="display d-lg">Weddings <em>by</em> venue</h2>`. Write every headline in their words, then pick the one connector that reads naturally in italics. A headline with no connector is fine; never force one. The small italic line above a headline (`.kicker`) is two to five words.

## Photo shapes the layout expects

| Spot | Shape |
|---|---|
| Hero on home, about and pricing; the dark band behind the services list; the where-we-work band; the wide photo on the about page | wide horizontal |
| Wedding cards on the home and portfolio pages, journal cards, film frames | horizontal 3:2 (films 16:9) |
| The row of three on the home page, the "meet" portrait, the guide photo, about portraits, the experience gallery, the photo in the full-screen menu | vertical 2:3 (they are cropped a little; keep faces away from the edges) |

Pick by shape first, then by strength. Do not put two photos from the same moment next to each other.

## Home (`index.html`)

Section by section:
1. **Hero.** Their strongest horizontal, edge to edge, with the top bar sitting over it in white. More than one `<img>` inside `.hero-slides` crossfades; a short muted film loop can replace it (the comment in the page shows how). The studio name sits across the middle in large capitals and shrinks to fit the screen; if it lands on a face, choose another photo or adjust `object-position`. Look at it at phone width too.
2. **The studio.** A small italic line, a headline in their words, a row of three vertical photos (the middle one larger), a short paragraph to the couple they want, and a button to the portfolio.
3. **Statement.** One line and one short paragraph on what their work is known for.
4. **Meet.** A short intro in first person on the left, a tall photo of them on the right, and a link to the about page.
5. **Featured in.** One row of publications and awards, real features only. Ask for the logo files (`site/images/press/`); a name in text is fine where they have no logo. Fewer than three real features? Remove the section.
6. **What they offer.** Large lines over a dark photo (Weddings, Engagements, Elopements to start), each with a few words at the right and a link. Match the lines to what they really shoot.
7. **Kind words.** One real review on the color band, word for word, with the couple's permission. Nothing real yet? Remove the section.
8. **Where they work.** A wide photo, one line, and the venues or places they want to be found for. Real places they have worked. Link each name to its story once the story exists.
9. **Featured weddings.** Three wedding cards and a short note with a button. Each card links to a story built in the next phase; until those exist, link them to the portfolio.
10. **Free guide signup.** Keep it only if they have, or want to make, a guide (a PDF in `site/guides/`). Otherwise remove the section, delete `site/guide-thank-you.html`, and say they can add it later.
11. **Journal.** The three latest stories.
12. **Closing band.** One line and a button to the contact page.

Removing a section is normal. A short page of real things beats a long page of placeholders.

Show the home page at laptop and phone size. Ask what feels off. Fix, then get a clear yes before moving on.

## About, Portfolio, Experience, Pricing, Journal, Contact

Each page's sections carry a comment saying what goes there and whether it can be deleted. Read the comments, keep what they have real material for, remove the rest.

- **About** (`about.html`). A full-screen photo with the page title, their story in one paragraph, up to five short true lines about what they stand for, a wide photo, then a portrait beside their name and a few lines. No invented history. The teammate section is for studios that have a team (copy it per person, alternating the photo side); a solo photographer deletes it.
- **Portfolio** (`portfolio.html`). Wedding cards two to a row, each with a wide cover photo, linking to its story once it exists. Then a review, a list of venues they know (real ones, linked to stories or guides; delete it until they have a few), and a films block that goes if they do not shoot films.
- **Experience** (`experience.html`). A six-photo gallery, how working with them goes in four steps from first message to delivery, one more thing they offer (the engagement session to start), and the questions couples actually ask them; ask for three or four.
- **Pricing** (`pricing.html`). A full-screen photo with the title, three collection cards with the middle one dark, add-ons, booking questions, a review about value and the closing band. It follows `pricing_display` in the profile:
  - `full`: every `[Price]` filled in with the figure they gave you.
  - `starting at`: keep "From [Price]" on each collection and delete the add-ons section.
  - `on request`: delete `pricing.html`, and remove the Pricing link from the top bar, the menu and the footer on every page, including the pages in `weddings/`. Say on the contact page how pricing is sent.
  Never write a price, a number of hours or an inclusion they did not give you. Ask how many collections they have: delete or copy a card to match (two and four both work).
- **Journal** (`journal.html`). Every story as a card in one grid, newest first: real weddings, venue guides, engagements. The small italic line on each card says which. Add a card each time a story is added; delete the cards they have nothing for.
- **Contact** (`contact.html`). The one inquiry form on the site; every other page ends in a band with a button that leads here. The form asks for both names, email, phone, wedding date, guest count, venue (or "still looking"), how they found the photographer, and a message. **No budget question**: it reads like a gate before they have talked. Keep the hidden `form-name` field and the honeypot exactly as they are; the form only sends once the site is on Netlify, which is normal. Above the form sit three short facts (how pricing is sent, where they are based, where they travel). Fill in `thank-you.html` with how soon they really reply.

## Header and footer

The header is the thin top bar (menu button, a row of page links, Contact) plus the full-screen menu it opens, all inside `<header class="site-header">`. On phones the row of links gives way to the studio name. The full-screen menu holds one vertical photo and one or two lines about the studio: fill both in once, then copy the header to every page.

The footer holds the studio name, a short line, the page links, email and Instagram, and a row of venues or places. If they kept the credit (see setup in SKILL.md), the last line is `<p class="footer-credit">`; leave it exactly as it is. If they said no, it is already gone: do not add it back.

Both are repeated in every file, including `weddings/` and the thank-you and 404 pages. When one changes, change them all and keep them identical (the only differences allowed are `aria-current="page"` on the current link and the `../` in front of links inside `weddings/`). The check in phase 8 catches drift.

## Share image

Make `site/images/og-image.jpg` from a strong horizontal (1200 x 630): this is the picture that shows when the site is texted or posted.

```bash
python3 SKILL_DIR/scripts/photos.py share . site/images/hero/<file>.jpg
```

Record the phase and save an undo point after the home page, and again after the rest.
