# Working on this studio website

This folder holds a photographer's own website, rebuilt from the site they had before into plain files they own. It was set up with the Studio Website skill (`studio-website`). If that skill is installed, use it for bigger jobs: adding a page or a wedding story, preparing photos, checking the site before it goes live.

## Where things are

- `site/` is the website. Plain HTML and CSS, no framework, no build step. **Only this folder is published.**
- `site/css/brand.css` sets colors and fonts. `site/css/site.css` is layout, one block per section, named in comments. `site/js/site.js` runs the phone menu.
- `originals/` holds the full-size photos. Never edit, move or publish them.
- `my-copy.md` is the photographer's own wording, kept as written.
- `.studio/capture/` holds notes and pictures of the site as it was before the rebuild: what to compare against. Never published.
- `.studio/profile.json` is the studio profile (name, city, contact, voice notes, brand).

## Rules

- **Talk plainly.** The owner is a photographer, not a developer. Explain what you are doing in everyday words, show the result in the preview, and ask before large changes.
- **Never invent facts.** No made-up reviews, awards, publications, venues, prices, years in business or client names. If something is missing, leave a `[bracketed placeholder]` and ask.
- **Their words.** Start from `my-copy.md`. Change wording only when asked, and show every line you change. No em dashes.
- **Brand changes go in `site/css/brand.css` only.** Never hard-code a color or font name in `site.css` or a page.
- **Header and footer are repeated in every `.html` file.** Change them everywhere and keep them identical.
- **The footer credit is the photographer's choice.** If the footer ends with `<p class="footer-credit">`, leave it exactly as it is. If it was removed, never add it back unless they ask.
- **Nothing from other photographers, and nothing that belongs to the old platform:** no copied platform code, stock demo photos or bundled fonts.

## Photos

- Web copies live in `site/images/`: JPEG, 2400px on the long edge for full-width images and 1600px for the rest, about 80% quality, no location data.
- File names describe the photo: `first-look-rooftop-brooklyn.jpg`. Lowercase, hyphens.
- Every `<img>` needs real `alt` text that says what is in the photo.

## Search basics, on every page

- One `<h1>`, a `<title>` under 60 characters that names the city and what they photograph, and a one-sentence `<meta name="description">`.
- Keep page addresses the same as the old site where possible. Every old address that changes gets a line in `site/_redirects`.
