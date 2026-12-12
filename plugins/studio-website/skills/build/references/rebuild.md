# Rebuilding the site they already have

The default when a photographer has a site they like. The goal: the same site, on files they own. Same pages, same order of sections, same words, same photos, same colors and type, at the same addresses. A couple who knew the old site should not notice the change, except that it loads faster.

This file replaces `words.md`, `brand.md` and `pages.md` for a rebuild. `profile.md`, `photos.md`, `check.md` and `launch.md` apply as written.

## Before anything: three questions

1. **"Is this your own site?"** Rebuild only the photographer's own studio site. If they point at someone else's site and ask for a copy of it, say no plainly and offer the fresh layout instead (`init` without `--rebuild`).
2. **"Did you design it yourself or have it made for you, or is it a template you bought?"** If it is a bought template, tell them once, in one sentence: template licenses often cover one site on the platform they were sold for, so it is worth checking theirs before moving the design. It is their decision. If they would rather not, offer the fresh layout.
3. **"Anything about it you'd change while we're here?"** Write the answer down and leave it until the rebuild matches. First the same, then better.

## What carries over and what does not

- **Carries over:** their words, their photos, their logo, their colors, the structure of every page, the menu, the page addresses.
- **Written fresh, always:** every line of HTML and CSS. The saved code in `.studio/capture/` is for reading measurements from. Never paste platform markup, class names, scripts or stylesheets into the new site.
- **Does not carry over:** anything that belongs to the platform or the template maker rather than the photographer. Stock or demo photos that came with a template, icon sets, the platform's bundled fonts, widgets (booking, chat, pop-ups, Instagram feeds). List each one you find and ask what to do: replace, rebuild simply, or drop.
- **Fonts:** see "Type" below. Never download a font file from the old site.

## Phase 1, setup

```bash
python3 SKILL_DIR/scripts/studio.py init . --rebuild
```

This sets up a plain starter in `site/` (a header, a footer, a working inquiry form, one brand file) instead of the page template. Start the preview. Tell them: it looks empty because their site has not been brought across yet.

## Phase 3, words: read the current site

```bash
python3 SKILL_DIR/scripts/capture.py site . https://their-site.com
```

It reads the main pages (the menu first, twelve at most) and saves, per page, the words (`text.md`), the photo list and the code, plus `.studio/capture/summary.md`: platform, menu, page titles and descriptions, headings in order, form questions, fonts, colors, and how many blog posts it found. Read the summary. Read a page's `text.md` when you build that page, not before.

- A page it missed: `capture.py site . https://their-site.com --only /that-page`
- **Pages that came back almost empty** are drawn in the browser (common on Showit and Wix). Open them in a browser tool if you have one and read the text there. If you have none, ask them to paste each page's text and send a full-page screenshot.
- If the site refuses to be read at all, do the same by hand. Never work from search snippets.

Then make `my-copy.md` from the `text.md` files, one heading per page, **word for word**. Tell them briefly what you found: the pages, anything thin, any facts that disagree between pages. Ask about disagreements; do not pick one. Write three to five lines of `voice_notes` into the profile.

## See it before you build it

You need to see each page at laptop width (about 1440px) and phone width (about 390px).

- **With a browser tool:** open the live page, take a full-page screenshot at each width and save them to `.studio/capture/<page>/`. Then read the real values from the page rather than guessing: for the headline, a paragraph, the menu, a button and a caption, the font family, size, weight, letter spacing, line height and color; for each band, its background, its padding and the width of its content.
- **Without one:** ask them for a full-page screenshot of each page on their laptop and one on their phone, saved into `.studio/capture/<page>/`. Work from those and from `summary.md`.

Look at each screenshot once. Write what you measured into `.studio/capture/<page>/notes.md` so you never need to look again.

## Phase 4, brand: set it from what is there

Fill in `site/css/brand.css` from the measurements: backgrounds, text colors, line color, button color, the fonts, the paragraph size, the content width. The lists in `summary.md` are candidates only; platform code names many colors it never shows.

**Type.** For each font on the current site:

| Where it comes from (see `summary.md`) | What to do |
|---|---|
| Google Fonts | Use it. Free. |
| Adobe Fonts (`use.typekit.net`) | They need their own Adobe plan and their own web project. Ask for the embed link from their Adobe Fonts account. |
| The site itself, and they bought the font | Ask for the font files and where they bought them; check the license covers web use. Put the files in `site/fonts/`. |
| The platform's built-in fonts, or they do not know | They are licensed to the platform, not to the photographer. Offer the closest free match, shown side by side on their own headline, or the store page to buy it. |

Read `references/brand.md` for the font licensing rules and the logo steps. Skip its palette and pairing choices: in a rebuild the look is already chosen.

Show them the home page headline and one paragraph in the preview next to the old site. Ask: "Does this read as your site?"

## Phase 5, photos

Follow `references/photos.md`: fresh exports are better than anything pulled from the old site. So they are not blocked while they export, bring one page's photos across as stand-ins:

```bash
python3 SKILL_DIR/scripts/capture.py images . home
```

Use the stand-ins in place while building. List every stand-in still in use at the check, and swap each for a fresh export before launch if the old one is under 1600px wide.

## Phase 6, pages: one band at a time

Home page first, approved, then the rest in menu order.

For each page:

1. Read its `text.md`, its `notes.md` and its headings in `summary.md`. List the bands from top to bottom in one line each ("full-width photo with the name over it; two-column intro; three featured weddings; reviews; inquiry form").
2. Build the header and footer once, on the home page, to match the old ones. Copy them to every page. If they kept the footer credit, keep the `<p class="footer-credit">` line as the last thing inside the footer on every page; if they said no, leave it out.
3. Build each band in order: a `<section>` in the page and a block in `site/css/site.css` under a comment naming it. Their words exactly, from `text.md`. Their photos in the same places.
4. Compare. Open the new page beside the old screenshot at laptop width, then phone width. Fix what differs: order, spacing, sizes, alignment. Two rounds is usually enough. Small differences in spacing are fine; a missing section or a changed word is not.
5. Carry over the page's `<title>` and search description as they were, unless empty or duplicated; then write one and say so.
6. **Keep the address.** `/about` on the old site is `site/about.html` on the new one. Note every address that has to change; they become redirects at launch.
7. Show them the page next to the old one. Ask one question: "What looks off?" Save an undo point when they approve.

Things that need a decision, not a copy:

- **Sliders and animations.** Rebuild a slideshow as a simple crossfade or a static photo. Say what you simplified.
- **Embedded video.** Keep the same Vimeo or YouTube embed.
- **The inquiry form.** Same questions as the old form (they are listed in `summary.md`), built on the form in `site/contact.html`. Keep its two hidden lines exactly.
- **Pop-ups, chat, booking widgets, Instagram feeds.** Ask. Most are better as a plain link.
- **Password-protected or client pages.** Not part of the public site. Ask where those should live.

## Phase 7, stories: blog posts

`summary.md` says how many posts the old site has. Do not rebuild them all by default.

1. Rebuild the blog index page and **one** post, as the pattern. Get it approved.
2. Ask which posts to bring over: the ones that bring them inquiries, their favorite weddings, the venues they want to be found for. Ten is a good first batch. Read each with `capture.py site . <site> --only /blog/that-post` and build it on the approved pattern.
3. Every post left behind gets a redirect to the blog index at launch, so no old link breaks. Tell them that plainly, and that more can be brought over any time.

## Phase 8 and 9

`references/check.md`, then `references/launch.md`. In a rebuild, the redirect list matters most: every old address either still exists or points somewhere sensible.

## When they want changes

Once the rebuild matches and is approved, take the list from question 3 and make those changes one at a time, each shown and approved. If what they want is a different layout altogether, that is the fresh path: a new folder and `init` without `--rebuild`.
