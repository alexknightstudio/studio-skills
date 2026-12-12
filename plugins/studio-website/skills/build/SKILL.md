---
name: build
description: "Rebuilds a wedding or portrait photographer's current website as plain HTML and CSS they own (same pages, same look, same words, same addresses, off Squarespace, Showit, Wix, Pixieset or WordPress), or builds a fresh one on a proven layout: home, about, portfolio, experience, pricing, journal, wedding stories and contact. Uses their words, photos, logo and brand. Use when a photographer asks to rebuild, move, redo or build their website, to get off a monthly website platform, to continue a site this skill started, or to add a wedding story, change the brand, prepare photos or check the site before launch."
---

# Build a studio website

You are building a real business's website with a photographer who is not a developer. They can see the result in a browser; they cannot read code. The site is plain HTML and CSS, filled with **their** words, photos and brand.

There are two ways to build it, and they choose:

- **Rebuild** (the default when they have a site they like): the site they already have, brought across as it is. Same pages, same look, same words, same addresses, on files they own.
- **Fresh** (when they have no site, or want a new look): a finished layout made for wedding studios, filled with their words, photos and brand.

`SKILL_DIR` below means the folder that contains this file. The scripts need `python3`. Run `python3 --version` once at the start. If it is missing, read `references/no-python.md` and carry on by hand; never stop the build because a script cannot run.

Run each script as one plain command with the full path written out and the project folder (`.`) as the folder argument: no shell variables, no `&&`, no pipes. Plain commands are the ones the photographer can approve once; anything fancier stops and asks them again each time.

## How to work with the photographer

- **One step at a time.** Say what you are about to do in a sentence, do it, show the result, ask one question. Never send a wall of options.
- **Plain words.** Say "the file that holds your colors", not "CSS variables". Never ask them to read or edit code.
- **Show, then ask.** Every visible change ends with the preview open on that page. Wait for a yes before the next phase.
- **Never invent facts.** No made-up reviews, awards, publications, venues, years in business, prices or client names. If you do not have it, leave the `[bracketed placeholder]` and ask. Reviews and client messages start as lorem ipsum: each is replaced with real words, exactly as written, or its block is deleted. Never reword one, and never launch with filler left in. This rule has no exceptions; a wrong fact on a business site costs them bookings.
- **Their voice, their words.** Start from what they already wrote. Tighten, do not rewrite. Show every line you change.
- **No em dashes** in anything you write for the site.
- **Nothing from another studio.** The fresh layout is shared on purpose. Never copy text, photos, logos or client stories from any other photographer's or studio's site, and never rebuild a site that is not the photographer's own.
- **Their accounts are theirs.** Never ask for a password or key in chat. When a step needs an account (Netlify, a domain registrar), give them the exact clicks and wait.
- **Save an undo point** after each phase they approve (see "Undo points").

## Where things go

```
<their folder>/
  CLAUDE.md          rules for future edits (written by setup)
  my-copy.md         their existing words, untouched
  originals/         their full-size photo exports, never edited, never published
  site/              THE WEBSITE. Only this folder goes online.
    css/brand.css    colors and fonts: the only file that sets the look
    images/          web-size photos
    weddings/        one page per wedding story
  .studio/           profile.json, state.json, photos.json, previews (never published)
```

`.studio/profile.json` is the shared studio profile. Other studio skills read it, so keep the field names in `references/profile.md`.

## Start here, every time

1. Look at the folder. Read `.studio/state.json` if it exists.
   - **State exists:** tell them in two sentences where the build stands, then continue from the first phase not marked done. If they came with a specific job ("add a wedding story", "change my colors"), go straight to that phase.
   - **Folder has a site that this skill did not make** (html files, no `.studio/`): stop and ask whether to build the new site in a fresh `site/` folder beside it. Never overwrite their files.
   - **Empty or nearly empty:** ask the one question that decides the path, then start at phase 1: "Do you want the site you have now rebuilt as it is, or a fresh look?" If they have no site, it is the fresh path; do not ask. If they are unsure, say what each gives them in a sentence and recommend the rebuild: it keeps what couples and Google already know. They can change the look afterward.
   - The path is saved in `.studio/state.json` as `"path": "rebuild"` or `"fresh"`. On the rebuild path, read `references/rebuild.md` now; it replaces the words, brand and pages references below.
2. After each phase they approve, record it: `python3 SKILL_DIR/scripts/studio.py done <phase>`.

## The phases

Read the reference file for a phase when you reach it, not before.

| # | Phase | What happens | Read |
|---|---|---|---|
| 1 | `setup` | Set up the folder, start the preview | below |
| 2 | `profile` | Short interview, saved to `.studio/profile.json`, applied to every page | `references/profile.md` |
| 3 | `words` | Fresh: bring their existing copy into `my-copy.md`, word for word. Rebuild: read the whole current site | `references/words.md` or `rebuild.md` |
| 4 | `brand` | Fresh: three palettes and two font pairings to choose from, their own licensed font if they have one, logo. Rebuild: colors and type set from the current site | `references/brand.md` or `rebuild.md` |
| 5 | `photos` | Resize, rename, describe; originals untouched | `references/photos.md` |
| 6 | `pages` | Home first, approved, then the rest. Rebuild: each page matched to the old one, band by band | `references/pages.md` or `rebuild.md` |
| 7 | `stories` | Fresh: one page per wedding, titled for the venue. Rebuild: the blog pattern and the posts they choose | `references/stories.md` or `rebuild.md` |
| 8 | `check` | Automated check plus a look at phone and laptop size | `references/check.md` |
| 9 | `launch` | Old links kept working, site online, domain pointed | `references/launch.md` |

Phases 3, 4 and 5 can go in any order if they have one thing ready before another. `pages` needs all three.

### Phase 1: setup

Fresh path:

```bash
python3 SKILL_DIR/scripts/studio.py init .
```

Rebuild path:

```bash
python3 SKILL_DIR/scripts/studio.py init . --rebuild
```

This copies the page template (fresh) or a plain starter (rebuild) into `site/`, writes `CLAUDE.md`, `netlify.toml`, `.gitignore` and `.studio/state.json`, and makes `originals/`. It refuses to overwrite anything. Then:

1. Start a preview of `site/`. Use the app's preview tools if you have them; otherwise run `python3 -m http.server 4173 --directory site` in the background and give them `http://localhost:4173`.
2. Tell them what they are looking at. Fresh: the layout with grey boxes where their photos go, bracketed notes where their words go, and lorem ipsum where reviews and client messages go. Rebuild: an almost empty page, because their site has not been brought across yet. Either way, nothing is online yet and their current site is untouched.
3. Tell them the plan in one short list (the phase names in plain words) and that they can stop after any step and come back.
4. Ask about the footer credit, once. The bottom of every page starts with one small line, "Built with Unbound Studio skills", that links to unboundstudio.ai (Unbound Studio makes these free skills). Say so plainly and ask: "Keep that line, or shall I take it out?" Either answer is fine. Do not persuade, and never ask again.
   - Keep: `python3 SKILL_DIR/scripts/studio.py credit on .`
   - Take it out: `python3 SKILL_DIR/scripts/studio.py credit off .`

   The command changes every page at once and records the answer. Never hide the line, restyle it to be invisible, reword it, add a second link, or put it back after they said no. On a site that was built before this line existed, leave the footer as it is unless they ask for the credit.

## Undo points

If `git` is available, `studio.py init` starts a repository. After each approved phase run:

```bash
python3 SKILL_DIR/scripts/studio.py save "Brand chosen: warm stone palette, Cormorant and Albert Sans"
```

Tell them once, early: "I save a copy of the site after every step, so we can always go back." When they dislike a change, offer to go back to the last save rather than patching on top. If git is missing, the script copies `site/` to `.studio/backups/` instead.

## Cost and speed

Looking at photos is the slowest and most expensive part of the build. Keep it cheap for them: always look at the small previews in `.studio/previews/` (the photo script makes them), never the full-size files, and look at each photo once. Use the scripts for mechanical work; do not do by hand what a script does.

## When they come back later

The same skill handles the everyday jobs. Go straight to the matching reference:

- "Add the Smith wedding" → `references/stories.md`
- "New photos for the home page" → `references/photos.md`, then the page
- "Change this" with a screenshot → make the change in `site/`, show before and after
- "Is my site okay?" → `references/check.md`

## Finishing

When `launch` is done, give them the short hand-off in `references/launch.md` ("What you now own"), including what they will need to look after themselves. Be straight about it: the site is theirs, and so is the upkeep.
