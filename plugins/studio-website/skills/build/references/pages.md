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
| Hero, call-to-action band | wide horizontal |
| Collage main image | horizontal 3:2 |
| Collage sides, story cards, offering images, the "meet" portrait | vertical 2:3 |
| Footer Instagram row | square crop (any photo; it is cropped for you) |

Pick by shape first, then by strength. Do not put two photos from the same moment next to each other.

## Home (`index.html`)

Section by section:
1. **Hero.** Their strongest horizontal. The studio name sits across the middle and shrinks to fit the screen; if it lands on a face, choose another photo or adjust `object-position`. Look at it at phone width too.
2. **Statement.** A headline in their words plus a three-photo collage and the short version of why couples hire them.
3. **Meet.** A photo of them and a short intro in first person.
4. **Kind words.** Up to three real reviews with first names. **"As featured in"**: real features only. No reviews or no features? Remove that block entirely.
5. **Offerings.** What they shoot, each with a pair of photos.
6. **Call to action.**
7. **Free guide signup.** Keep it only if they have, or want to make, a guide (a PDF in `site/guides/`). Otherwise remove the section, delete `site/guide-thank-you.html`, and say they can add it later.
8. **Wedding stories.** Cards linking to the stories built in the next phase. Until those exist, link to the portfolio.

Show the home page at laptop and phone size. Ask what feels off. Fix, then get a clear yes before moving on.

## About, Portfolio, Collections, Contact

- **About.** Their story from their own words. A real photo of them. No invented history.
- **Portfolio.** Gallery cards. Each links to a wedding story once it exists.
- **Collections.** Follow `pricing_display` in the profile: real prices, "starting at", or an invitation to ask. Never write a price they did not give you. The questions section uses questions couples actually ask them; ask for three or four.
- **Contact.** The form asks for both names, email, phone, wedding date, venue (or "still looking"), guest count, how they found the photographer, and a message. **No budget question**: it reads like a gate before they have talked. Keep the hidden `form-name` field and the honeypot exactly as they are; the form only sends once the site is on Netlify, which is normal. Fill in `thank-you.html` with how soon they really reply.

## Header and footer

They are repeated in every file, including `weddings/` and the thank-you and 404 pages. When one changes, change them all and keep them identical. The check in phase 8 catches drift.

## Share image

Make `site/images/og-image.jpg` from a strong horizontal (1200 x 630): this is the picture that shows when the site is texted or posted.

```bash
python3 SKILL_DIR/scripts/photos.py share . site/images/hero/<file>.jpg
```

Record the phase and save an undo point after the home page, and again after the rest.
