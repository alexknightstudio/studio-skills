# Phase 6: the pages

Home first. Approved. Then the rest follow the same rules.

## What every page needs

- Their words from `my-copy.md`, tightened where they repeat, written against `voice_notes`. Show every line you change, old and new.
- Their photos from `site/images/`, each with the `alt` from `.studio/photos.json`.
- A unique `<title>` and `<meta name="description">` that names what they shoot and where. About 60 characters for the title, 150 for the description.
- One `<h1>`.
- No `[brackets]` left, unless you are still waiting on an answer. Keep a short list of what you are waiting on and ask at the end of the page, not mid-way.

Keep the section structure and class names. Change the layout only if they ask.

## Photo shapes the layout expects

| Spot | Shape |
|---|---|
| Hero, call-to-action band, reviews background, page headers | wide horizontal |
| Collage main image, film frames | horizontal 3:2 or 16:9 |
| Collage sides, journal and story cards, offering images, the "meet" portrait, the guide photo | vertical 2:3 |
| The thank-you card in Kind words | a straight-on photo of the real card, any shape |
| Footer Instagram row | square crop (any photo; it is cropped for you) |

Pick by shape first, then by strength. Do not put two photos from the same moment next to each other.

## Home (`index.html`)

Section by section:
1. **Hero.** Their strongest horizontal. More than one `<img>` inside `.hero-slides` crossfades; a short muted film loop can replace it (the comment in the page shows how). The studio name sits across the middle and shrinks to fit the screen; if it lands on a face, choose another photo or adjust `object-position`. Look at it at phone width too.
2. **Statement.** A headline in their words plus a three-photo collage (the side photos only show on wide screens) and the short version of why couples hire them.
3. **Meet.** A photo of them and a short intro in first person.
4. **Press.** A wall of publication and award logos, real features only. Ask for the logo files (`site/images/press/`); a name in text is fine where they have no logo. Fewer than three real features? Remove the section.
5. **Kind words.** A photo of a real thank-you card, two real messages, and one review, each used with the couple's permission. No card? Use a third message in its place, full width. Nothing real yet? Remove the section.
6. **Offerings.** What they shoot, each line with a pair of photos that swap in on hover.
7. **Call to action.**
8. **Films.** Only if they offer films: three stills that link to, or are replaced by, the films. Otherwise remove the section.
9. **Free guide signup.** Keep it only if they have, or want to make, a guide (a PDF in `site/guides/`). Otherwise remove the section here and on the contact page, delete `site/guide-thank-you.html`, and say they can add it later.
10. **Journal.** Eight cards in two staggered columns linking to the stories built in the next phase. Until those exist, show as many as they have photos for and link them to the portfolio.

Removing a section is normal. A short page of real things beats a long page of placeholders.

Show the home page at laptop and phone size. Ask what feels off. Fix, then get a clear yes before moving on.

## About, Portfolio, Experience, Pricing, Journal, Contact

Each page's sections carry a comment saying what goes there and whether it can be deleted. Read the comments, keep what they have real material for, remove the rest.

- **About** (`about.html`). Their story from their own words. A real photo of them. No invented history. The team and cause sections are for studios that have them; a solo photographer deletes both.
- **Portfolio** (`portfolio.html`). Gallery cards with mixed horizontal and vertical covers. Each links to a wedding story once it exists. The films block goes if they do not shoot films.
- **Experience** (`experience.html`). How working with them goes, from first message to delivery. The questions section uses questions couples actually ask them; ask for three or four.
- **Pricing** (`pricing.html`). Collections, add-ons, a review about value, booking questions and the inquiry form. It follows `pricing_display` in the profile:
  - `full`: every `[Price]` filled in with the figure they gave you.
  - `starting at`: keep "From [Price]" on each collection and delete the add-ons section.
  - `on request`: delete `pricing.html`, and remove the Pricing link from the menu and the footer on every page, including the pages in `weddings/`. Say on the contact page how pricing is sent.
  Never write a price, a number of hours or an inclusion they did not give you. Ask how many collections they have: delete or copy a column to match (two and four both work).
- **Journal** (`journal.html`). Every story, in shelves: real weddings, venue guides, engagements. Delete the shelves they have nothing for, along with the matching link in the row under the title. Add a card each time a story is added.
- **Contact.** The form asks for both names, email, phone, wedding date, venue (or "still looking"), guest count, how they found the photographer, and a message. **No budget question**: it reads like a gate before they have talked. Keep the hidden `form-name` field and the honeypot exactly as they are; the form only sends once the site is on Netlify, which is normal. The same form sits at the foot of the portfolio, experience and pricing pages: keep its fields identical in all four. The page header is a wide photo, or a map if couples can visit a studio. Fill in `thank-you.html` with how soon they really reply.

## Header and footer

They are repeated in every file, including `weddings/` and the thank-you and 404 pages. When one changes, change them all and keep them identical. The check in phase 8 catches drift.

## Share image

Make `site/images/og-image.jpg` from a strong horizontal (1200 x 630): this is the picture that shows when the site is texted or posted.

```bash
python3 SKILL_DIR/scripts/photos.py share . site/images/hero/<file>.jpg
```

Record the phase and save an undo point after the home page, and again after the rest.
