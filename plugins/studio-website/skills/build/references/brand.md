# Phase 4: the brand

The site should feel like their photos. Give choices and let them pick; never choose for them.

## Before proposing anything

Look at eight to twelve of their photos (use `.studio/previews/` if the photos phase is done, otherwise ask for a handful). Note the real colors in their work: skin tones, greens, the color of their shadows, warm or cool whites. Read `style_words` and `likes` in the profile. If they have a logo, ask them to put it in `site/images/logo/` and look at it: its color and letterforms set limits on what will sit well beside it.

## Make the preview

Build `.studio/brand-preview.html`: one page showing **three palettes** side by side and **two font pairings**, each rendered as a small piece of the real site (a headline, a paragraph, a button, a dark band with text), using one of their photos if you have one. Give each a plain name ("Warm stone", "Ink and linen"). Open it in the preview.

Each palette sets these and nothing else:

| Variable | What it is |
|---|---|
| `--color-paper` | main background |
| `--color-paper-alt` | alternating sections |
| `--color-ink` | text |
| `--color-ink-soft` | secondary text |
| `--color-line` | hairlines |
| `--color-dark` | dark bands |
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

Fonts: free Google Fonts only, unless they own a web license for another (then put the files in `site/fonts/` and load them with `@font-face`). One display face and one body face. Good display options: Cormorant, Italiana, Gilda Display, Bodoni Moda, Playfair Display, Marcellus. Body: Jost, Albert Sans, Figtree, Karla, Manrope, Work Sans. Sentence-case titles are a legitimate choice: `--display-case: none`.

## Apply

When they pick, change **only** `site/css/brand.css`: the `@import` line, the font variables and the color variables. Never put a color or font name in `site.css` or a page. Record the choice in `profile.json` under `brand`.

## Logo

If they have one, use it in the header and footer in place of the text wordmark, on every page, and make a favicon from it. A transparent PNG or an SVG works; if the logo is dark, it needs a light version for the dark hero (ask for it, or keep the text wordmark over dark heroes). If they have no logo, the text wordmark in their display font is a complete answer. Do not design a logo.

Show the home page with the new brand. Offer one round of nudges ("warmer", "less contrast", "bigger body text"). Then record the phase and save an undo point.
