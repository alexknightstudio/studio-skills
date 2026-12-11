# Phase 5: the photos

This is the part that used to take photographers days. Their originals are never edited and never go online.

## What to ask for

Ask them to export their favorites from Lightroom as JPEG, full quality, about 2500px or larger on the long side, into folders inside `originals/`:

| Folder | What goes in it |
|---|---|
| `originals/hero` | 5 or 6 strong horizontals |
| `originals/home` | 8 to 12 for the home page: a mix of horizontal and vertical, with at least four strong verticals and two wide scenes |
| `originals/about` | 2 or 3 photos of them |
| `originals/portfolio` | 12 to 20 favorites, including six verticals for the experience page |
| `originals/weddings/<couple-venue>` | one folder per wedding to feature, 40 to 80 photos each |

Photos pulled from their old website are usually too small. Ask for fresh exports. If a folder is thin, say what is missing and carry on with what is there.

## Prepare

```bash
python3 SKILL_DIR/scripts/photos.py prep .
```

For one folder only, for example a new wedding: `python3 SKILL_DIR/scripts/photos.py prep . --only weddings/maya-jon-the-foundry`

For every photo in `originals/` this makes a web-size copy in the matching `site/images/` folder (2400px long edge for `hero`, 1600px for the rest, JPEG, about 80% quality), a small preview in `.studio/previews/`, and a row in `.studio/photos.json` with its size and shape. It skips photos it has already done, so run it again whenever they add more. It never enlarges a photo. Read its summary and pass on, in plain words, which photos are smaller than the layout wants and how the set splits between horizontal and vertical. The layout needs horizontals for the big top image, the wedding and journal cards and the two photo bands, and verticals for the row of three on the home page and the portraits; if they sent none, say so now and ask for a few rather than cropping verticals without telling them.

## Look, name, describe

For each new photo, open its **preview** (not the original, not the web-size copy) and fill in two fields in `.studio/photos.json`:

- `name`: what is happening, then the place. Lowercase, hyphens, no dates or camera numbers: `first-look-rooftop-brooklyn`, `bride-laughing-during-toasts-hudson-valley-barn`. Use the venue and city only when you know them (the wedding folder name, or ask). Never guess a venue from how a place looks.
- `alt`: one plain sentence describing what is in the photo for someone who cannot see it: "A bride and groom laugh as guests throw petals outside a stone church." No "image of", no keyword stuffing, no names of guests.

`python3 SKILL_DIR/scripts/photos.py todo .` lists what is still missing. Work through one folder at a time and save the file after each folder. Then:

```bash
python3 SKILL_DIR/scripts/photos.py names .
```

This renames the web-size files to match and reports any duplicates or missing descriptions.

## Tell them what you saw

Give a short, useful read of the set, the way a second photographer would: which three would make the strongest hero, where the set is thin (no ceremony wides, no photo of them), any that look soft or badly cropped at web size. They decide; you suggest.

Record the phase and save an undo point.
