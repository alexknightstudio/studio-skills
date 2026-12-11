# Studio Skills

Free Claude skills for wedding and portrait photographers, from [Alex Knight](https://learn.alexknightstudio.com).

Each skill is separate. Install one or all of them; none needs another.

| Skill | What it does | Status |
|---|---|---|
| **Studio Website** (`studio-website`) | Builds your own website: home, about, portfolio, experience, pricing, journal, wedding stories and contact, with your words, photos and brand. Plain files you own, no monthly platform. | Ready to test |
| Booking | Your own scheduling page for client calls | Planned |
| Inquiries and admin | A private page listing every inquiry from your site | Planned |
| Gallery delivery | Private client galleries on your own storage | Planned |

## What you need

- [Claude Code](https://claude.com/claude-code) (after the one-time install below, the desktop app is all you need)
- A paid Claude plan
- An empty folder on your computer for the website
- Your photos exported from Lightroom, and your current website address if you have one

## Install

Open the Terminal app and paste these two lines, one at a time. You only do this once.

```
claude plugin marketplace add alexknightstudio/studio-skills
```

```
claude plugin install studio-website@studio-skills
```

Already inside Claude Code in a terminal? The same two lines work there with a slash: `/plugin marketplace add alexknightstudio/studio-skills`, then `/plugin install studio-website@studio-skills`.

The skill is then available everywhere you use Claude Code on that computer, including the Code tab of the Claude desktop app.

## Use

Open an empty folder in Claude Code and say:

> Build my photography website.

If Claude does not pick the skill up on its own, type `/studio-website:build`.

Claude sets up the site, shows it to you in a preview, and takes you through it one step at a time: your details, your words, your brand, your photos, the pages, your wedding stories, a full check, and going live. You can stop after any step and pick it up another day.

Later, in the same folder:

> Add the Rivera wedding.

> Check my site before I share it.

## Built a site with this?

I would love to see it. Tag [@alexknighteducation](https://www.instagram.com/alexknighteducation) on Instagram or send the link at [learn.alexknightstudio.com/skills](https://learn.alexknightstudio.com/skills#show). The skill sends nothing to anyone on its own, so this is the only way I find out.

## What the website skill does for you

Screenshots, the font suggestions and the full walkthrough are at [learn.alexknightstudio.com/skills/website](https://learn.alexknightstudio.com/skills/website).

- **Starts from your words.** It reads your current site and keeps your wording, rather than writing new marketing copy.
- **Never invents facts.** No made-up reviews, awards or prices. Anything it does not know stays marked until you answer.
- **Prepares your photos.** Resizes for the web, gives each a descriptive file name and a written description for Google and screen readers, and removes camera and location data. Your originals are never touched and never go online.
- **Lets you choose the look.** Three color palettes and two font pairings, shown on your own site, checked for readability. Free fonts by default; if you own a licensed font, it uses yours.
- **Saves an undo point after every step.**
- **Checks the site before launch:** leftover placeholder text, broken links, missing photo descriptions, heavy images, missing page titles, forms that would not send.
- **Keeps your Google rankings** by pointing every old page address at its new page.

## What you will look after yourself

The site is yours, and so is the upkeep. That means:

- a free Netlify account to host it, and your domain renewal each year
- a backup of your site folder
- adding new wedding stories as you shoot them
- testing your inquiry form now and then

The website does not deliver galleries, send contracts, take payments or follow up with leads. If you would rather have all of that handled in one place, that is what [Unbound Studio](https://unboundstudio.ai) is for. These skills work with or without it.

## Permission and credit

The page layout follows the one on alexknightstudio.com and is shared for you to use for your own studio's website. The fonts it starts with are free; the two paid typefaces on the original site are not included. The words, photos and logo must be your own. Please do not copy text or photos from alexknightstudio.com or from any other photographer.

## Questions and problems

Open an issue on this repository, or write to me through [learn.alexknightstudio.com](https://learn.alexknightstudio.com).
