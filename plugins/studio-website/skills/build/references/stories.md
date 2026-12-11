# Phase 7: wedding stories

A grid of favorites shows talent. A full wedding shows they can handle a whole day, and it is the page a couple searching for their venue finds. Aim for three to six stories at launch.

## For each wedding

1. **Ask for the facts**; do not infer them: the couple's first names (and that the couple is happy to be featured), venue name, city, date or month, and any vendors they want to credit (planner, florist, band or DJ, hair and makeup, dress). Ask for one or two things they remember about the day.
2. **Photos.** They go in `originals/weddings/<couple-venue>/`, then run the photo phase for that folder (`references/photos.md`).
3. **Choose 25 to 35** from the previews, in story order: getting ready, first look, portraits, ceremony, family, cocktail hour, reception, party, exit. Vary wide, medium and close. Drop near-duplicates. Tell them which you left out and why in a sentence; they can swap.
4. **Make the page.** Copy `site/weddings/sample-wedding.html` to `site/weddings/<couple>-<venue>-<city>.html` (lowercase, hyphens). Keep the `../` paths.
5. **Write it** in their voice from what they told you. First paragraph names the couple, venue, city and season. Title and `<h1>` carry the venue and city: "Maya and Jon at The Foundry, Long Island City". Search description: one sentence a couple would click.
6. **Credit vendors** with links when they gave them. Never list a vendor you were not told about.
7. **Link it.** Add a card for it on `journal.html` and on `portfolio.html` (copy an existing card and change the link, the cover photo, the names and the place) and, if it is a favorite, swap it into the three featured weddings on the home page. Once a venue has a story, point that venue's name at it wherever the name is listed: the where-we-work band on the home page, the venue list on the portfolio page and the row of places in the footer.

When the first real story exists, delete `site/weddings/sample-wedding.html` and any links to it.

## Venue names matter

Use the venue's real name exactly as the venue writes it. If they also shot at that venue for other couples, say so in a line; that is true and useful. Do not write a "best photographer at X" claim.

Record the phase and save an undo point after each story.
