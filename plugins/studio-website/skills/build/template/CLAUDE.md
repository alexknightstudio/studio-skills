# Working on this studio website

This folder holds a photographer's own website. It was set up with the Studio Website skill (`studio-website`). If that skill is installed, use it for bigger jobs: adding a wedding story, preparing photos, changing the brand, checking the site, launching.

## Where things are

- `site/` is the website. Plain HTML and CSS, no framework, no build step. **Only this folder is published.**
- `site/css/brand.css` sets colors and fonts. `site/css/site.css` is layout. `site/js/site.js` runs the menu, the fades and the photo crossfades.
- `originals/` holds the full-size photos. Never edit, move or publish them.
- `my-copy.md` is the photographer's own wording, kept as written.
- `.studio/profile.json` is the studio profile (name, city, contact, voice notes, brand). `.studio/photos.json` lists every photo with its file name and description.

## Rules

- **Talk plainly.** The owner is a photographer, not a developer. Explain what you are doing in everyday words, show the result in the preview, and ask before large changes.
- **Never invent facts.** No made-up reviews, awards, publications, venues, prices, years in business or client names. If something is missing, leave a `[bracketed placeholder]` and ask.
- **Their voice.** First person, warm and plain, matching `voice_notes` in the profile. Start from `my-copy.md`. No filler like "capturing timeless memories" unless they say it. No em dashes; use commas, colons or full stops.
- **Brand changes go in `site/css/brand.css` only.** Never hard-code a color or font name in `site.css` or a page.
- **Keep the layout.** Rewrite text and swap photos freely; keep the section structure and class names unless asked for a layout change.
- **Header and footer are repeated in every `.html` file**, including `site/weddings/` and the thank-you and 404 pages. Change them everywhere and keep them identical.
- **Nothing from other photographers.** Never copy text, photos or logos from another studio's website.

## Photos

- Web copies live in `site/images/` (`hero`, `home`, `about`, `portfolio`, `weddings/<couple-venue>`): JPEG, 2400px on the long edge for hero images and 1600px for the rest, about 80% quality, no location data.
- File names describe the photo: `first-look-rooftop-brooklyn.jpg`. Lowercase, hyphens.
- Every `<img>` needs real `alt` text that says what is in the photo. Only purely decorative images keep `alt=""`.
- Shapes the layout expects: hero and call-to-action backgrounds are wide; the collage main image is 3:2; collage sides, journal and story cards, offering images and portraits are 2:3 vertical; the Instagram row is cropped square.

## Search basics, on every page

- A unique `<title>` and `<meta name="description">` that say what they photograph and where.
- One `<h1>`.
- Wedding story pages: couple, venue, city and season in the first paragraph; venue and city in the title.
- A new wedding story is linked from `portfolio.html`, and from the home page if it is a favorite.

## Forms

`contact.html` (form `inquiry`) and the home page guide signup (form `guide`) are Netlify Forms. Keep `data-netlify="true"`, the hidden `form-name` input and the honeypot field. Every field needs a `name`. They only send once the site is on Netlify. Do not add a budget question.

"As featured in" is only for publications that really featured the work. Remove the block if there are none.

## Publishing

To publish a change, the owner drags the `site` folder to their Netlify project (Deploys), or pushes if the folder is connected to GitHub. Never publish for them without a clear yes.
