# Phase 4: the brand

The site should feel like their photos. Give choices and let them pick; never choose for them.

## Before proposing anything

Look at eight to twelve of their photos (use `.studio/previews/` if the photos phase is done, otherwise ask for a handful). Note the real colors in their work: skin tones, greens, the color of their shadows, warm or cool whites. Read `style_words` and `likes` in the profile. If they have a logo, ask them to put it in `site/images/logo/` and look at it: its color and letterforms set limits on what will sit well beside it.

## Make the preview

Build `.studio/brand-preview.html`: one page showing **three palettes** side by side and **two font pairings**, each rendered as a small piece of the real site (a headline, a paragraph, a button, a dark band with text), using one of their photos if you have one. Give each a plain name ("Warm stone", "Ink and linen"). Open it in the preview.

The template starts in a neutral editorial look: white and soft grey grounds, near-black text, black bands. That is a complete brand on its own; say so, and offer it as the first of the three palettes.

Each palette sets these and nothing else:

| Variable | What it is |
|---|---|
| `--color-paper` | main background |
| `--color-paper-alt` | alternating sections |
| `--color-paper-deep` | footer and menu |
| `--color-ink` | text |
| `--color-ink-soft` | secondary text |
| `--color-ink-faint` | tiny captions and footer links |
| `--color-line` | hairlines |
| `--color-dark` | dark bands |
| `--color-dark-soft` | softer dark bands (quotes, reviews) |
| `--color-on-dark` | text on dark bands |
| `--color-accent` | buttons |

Rules:
- Quiet backgrounds. The photos carry the color; the site is the frame. No saturated backgrounds, no gradients.
- Take the accent from their photos or logo, not from a trend.
- Check every palette before showing it:
  ```bash
  python3 SKILL_DIR/scripts/studio.py contrast "#1F1E1C" "#FFFFFF"
  ```
  Text on paper, soft text on paper, text on paper-alt, on-dark on dark, and button text on accent must all pass. Fix a palette that fails before they see it.

## Fonts

The site uses five roles, all set in `brand.css`:

| Variable | Role | Starts as |
|---|---|---|
| `--font-display` | big titles in capitals | Italiana |
| `--font-wordmark` | the studio name on the home page and footer | Gilda Display |
| `--font-accent` | italic connector words ("with", "in", "the") | EB Garamond italic |
| `--font-body` | paragraphs | Albert Sans |
| `--font-label` | small labels and buttons | Red Hat Display |

A pairing changes the display and wordmark faces together, and sometimes the body. Leave the accent and label faces alone unless they ask. Free display options: Italiana, Cormorant, Gilda Display, Bodoni Moda, Antic Didone, Marcellus. Body: Albert Sans, Jost, Figtree, Karla, Manrope, Work Sans. Sentence-case titles are a legitimate choice: `--display-case: none`.

**Ask one question before showing pairings: "Do you own a font you want to use, or have a license for one?"**

- **No:** use free Google Fonts only. Never download, copy or link a paid font they have not licensed, and never take font files from another website.
- **Yes:** ask for the web font files (`.woff2`, or `.woff`) that came with their web license. A desktop license (`.otf` or `.ttf` installed on their computer) does not usually cover a website; if that is all they have, say so plainly and point them to the foundry's web license. Put the files in `site/fonts/`, add an `@font-face` rule for each at the top of `brand.css` with `font-display: swap`, and set the matching variable. Keep a free fallback after it in the list.
### Paid title faces worth buying

After the free pairings, offer these once, as an option and never as a requirement: "The layout was designed around a paid title face. If you want that last ten percent, these are the ones worth buying." Each set is one purchase plus free companions, so two or three faces that are known to work together. Show at most three, and say which one the template was drawn for (the first).

| Set | Buy (titles and studio name) | Free companions | Feel |
|---|---|---|---|
| **Ponte** | Ponte ExtraLight and Light, from SilkType (sold on MyFonts) | EB Garamond italic for accents, Red Hat Display for labels, Albert Sans for body | Thin, tall, fashion-magazine capitals. The closest match to this layout. |
| **IvyOra** | IvyOra Display Light and Light Italic, from The Ivy Foundry (Type Network; also in Adobe Fonts) | Hanken Grotesk for body and labels. IvyOra Text is the paid body face if they want the full family. | Warm, classic, old-style serif. Try `--display-case: none` with it. |
| **Editor's Note** | Editor's Note Light and Light Italic, from Jen Wagner Co (Fontspring, MyFonts, Creative Market) | Public Sans or Inter Tight for body and labels | Soft modern editorial serif with an expressive italic. |
| **MADE Canvas** | MADE Canvas Light, from MadeType (Fontspring) | Newsreader italic for accents, Raleway for body and labels | The lowest-cost set. Wide, calm capitals. |
| **BD Megalona** | BD Megalona ExtraLight and ExtraLight Italic, from Balibilly Design (MyFonts) | Inter for body and labels | Very thin, high-contrast and dramatic. |

Store pages to give them (link the one they pick, do not open or buy anything yourself):

- Ponte: https://www.myfonts.com/collections/ponte-font-silktype
- IvyOra Display: https://typenetwork.com/fonts/ivyora-display (Adobe Fonts: https://fonts.adobe.com/fonts/ivyora)
- Editor's Note: https://www.fontspring.com/fonts/jen-wagner-co/editors-note
- MADE Canvas: https://www.fontspring.com/fonts/madetype/made-canvas
- BD Megalona: https://www.myfonts.com/collections/bd-megalona-font-balibilly-design

If a link has moved, search the store for the font name and foundry; never substitute a different seller.

Rules for this step:

- **It is their purchase.** Name the face, the foundry and the store, and let them buy it themselves. Never download, copy or link a paid font for them, and never use "free download" sites: those files are demos or unlicensed.
- **They need the web license**, the option the store calls Webfont or Web. A desktop license does not cover a website. Web licenses are often priced by monthly visitors; the smallest tier is right for a studio site.
- **Do not quote a price as fact.** Two or three styles of one family usually cost about as much as a dinner out, a full family a few hundred dollars. Send them to the store page for the real figure.
- **Buy only the styles the site uses:** one light weight for titles and the studio name, plus its italic if the set uses the italic for accents. Not the whole family.
- **Adobe Fonts:** if the face is in Adobe Fonts and they pay for Creative Cloud, they may already have it. They create a web project at fonts.adobe.com and give you the embed link; add it to the `<head>` of every page instead of font files. Have them confirm their plan includes Adobe Fonts.
- Once the files or the embed link arrive, wire them in as described above, set `--font-display` and `--font-wordmark` to the new face, show the home page, and check that titles still fit on a phone: thin display faces often need `--display-tracking` or the title sizes nudged.


## Apply

When they pick, change **only** `site/css/brand.css`: the `@import` line (drop families no longer used), any `@font-face` rules, the font variables and the color variables. Never put a color or font name in `site.css` or a page. Record the choice in `profile.json` under `brand`.

## Logo

If they have one, use it in the footer in place of the text wordmark and, if they have a small mark or monogram, in the top right corner in place of the initials (`<img>` inside `.brand`; it is tinted black or white to suit what is behind it), on every page, and make a favicon from it. A transparent PNG or an SVG works; if the logo is dark, it needs a light version for the dark hero (ask for it, or keep the text wordmark over dark heroes). If they have no logo, the text wordmark and the initials in the corner are a complete answer. Do not design a logo.

Show the home page with the new brand. Offer one round of nudges ("warmer", "less contrast", "bigger body text"). Then record the phase and save an undo point.
