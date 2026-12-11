# Phase 2: the studio profile

A short interview, saved once, used by every page and by the other studio skills.

## Ask in three small rounds, not one long form

Offer to read their current site first ("What's your current website address? I'll pull what I can from it so you don't have to type it"). Fetch it, fill in what is stated there, and only ask for what is missing. Confirm what you found; do not guess.

**Round 1, who and where**
- Studio name, exactly as it should appear
- Their name (and partner's or team's, if they shoot together)
- City and state or country they are based in, and where else they work or travel
- What they photograph (weddings, elopements, engagements, families)

**Round 2, how to reach them**
- The email inquiries should go to
- Instagram handle (other links only if they use them)
- The domain they own, or want (fine if they don't have one yet)
- Current website address, if any

**Round 3, the feel**
- Three words for their photos (for example: documentary, warm, quiet)
- One or two photographers' or brands' websites they like the feel of, and what about it
- Prices on the site: full prices, "starting at", or on request
- Publications that have really featured them, if any (otherwise leave empty)

Never ask for years in business, number of weddings, awards or reviews as required fields. Take them if offered, in their exact words.

## Save it

Write `.studio/profile.json` with exactly these keys. Leave a value as `""` or `[]` when you do not have it; never fill a gap with a guess.

```json
{
  "studio_name": "",
  "owner_names": [""],
  "city": "",
  "region": "",
  "areas_served": [],
  "shoots": ["weddings"],
  "email": "",
  "phone": "",
  "instagram": "",
  "other_links": [],
  "domain": "",
  "current_site": "",
  "style_words": [],
  "likes": "",
  "pricing_display": "on request",
  "featured_in": [],
  "voice_notes": "",
  "brand": {"palette": "", "display_font": "", "body_font": ""}
}
```

- `region` is the state, province or country as it should read after the city: "New York", "Ontario", "Tuscany".
- `instagram` is the handle only, no @ and no URL.
- `domain` is bare: `janedoephoto.com`.
- `pricing_display` is one of `full`, `starting at`, `on request`.
- `voice_notes` and `brand` are filled in by later phases.

## Apply it

```bash
python3 SKILL_DIR/scripts/studio.py apply-profile .
```

This puts the studio name, city, region, email, Instagram handle and domain into every page (header, footer, page titles, the search-engine data). It only fills fields that have a value, and it reports what it changed and what is still a placeholder.

Open the preview on the home page and point at one thing: their name is now in the header and the browser tab. Then record the phase and save an undo point.

If a profile value changes later, edit `profile.json`, then change the pages directly (the script only replaces the template's original placeholders).
