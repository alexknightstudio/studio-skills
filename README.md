# Studio Skills

Free Claude skills for wedding and portrait photographers, from [Unbound Studio](https://unboundstudio.ai). Made by [Alex Knight](https://learn.alexknightstudio.com), a working wedding photographer.

Each skill is separate. Install one or all of them; none needs another.

| Skill | What it does | Status |
|---|---|---|
| **Studio Website** (`studio-website`) | Rebuilds the website you already have as plain files you own: same pages, same look, same words, same addresses, no monthly platform. Or builds a fresh one on a finished layout (home, about, portfolio, experience, pricing, journal, wedding stories, contact). | Ready to test |
| **Wedding Story** (`studio-story`) | Turns one delivered wedding into a finished blog post: photos chosen in the order of the day, sized, named and described, and a write-up titled for the venue. Works with any website. | Ready to test |
| **Client Tracker** (`studio-crm`) | A private client tracker Claude keeps on your computer: every inquiry in one place, who is waiting on a reply, follow-ups when they are due, booked dates and balances, and reply drafts in your voice. It never sends email or takes payments. | Ready to test |
| **Booking Page** (`studio-booking`) | A booking page for calls on your own website: set your call hours once, couples pick a time shown in their own time zone and send it as a request. Claude confirms it, takes the time off the page, drafts the confirmation and writes a calendar file. It never sends email, takes payments or syncs with a calendar. | Ready to test |
| **Client Gallery** (`studio-gallery`) | Delivers a shoot as a private gallery page: your finished photos at web size in the order of the day, a cover, favorites your client can send back, and a link to the full-size files on your own storage. Private by link, no logins, no store. | Ready to test |

## What you need

- [Claude Code](https://claude.com/claude-code) (after the one-time install below, the desktop app is all you need)
- A paid Claude plan
- An empty folder on your computer
- For the website: your current website address if you have one, and your photos exported from Lightroom
- For a wedding story: 40 to 80 photos from one wedding, exported from Lightroom
- For the client tracker: nothing but a folder. A list of your current clients, or an export from the system you use now, helps
- For the booking page: your call hours and time zone, and a website. It fits best on a site that lives in a folder on your computer
- For a gallery: a folder of finished photos, and a share link for the full-size files if you want one

## Install

Open the Terminal app and paste these two lines, one at a time. You only do this once.

```
claude plugin marketplace add alexknightstudio/studio-skills
```

```
claude plugin install studio-website@studio-skills
```

For the Wedding Story skill, also paste:

```
claude plugin install studio-story@studio-skills
```

For the Client Tracker, also paste:

```
claude plugin install studio-crm@studio-skills
```

For the Booking Page, also paste:

```
claude plugin install studio-booking@studio-skills
```

For the Client Gallery, also paste:

```
claude plugin install studio-gallery@studio-skills
```

Already inside Claude Code in a terminal? The same two lines work there with a slash: `/plugin marketplace add alexknightstudio/studio-skills`, then `/plugin install studio-website@studio-skills`.

The skills are then available everywhere you use Claude Code on that computer, including the Code tab of the Claude desktop app.

## Use

### Your website

Open an empty folder in Claude Code and say one of these:

> Rebuild my website. It's at janedoephoto.com.

> Build me a new photography website.

If Claude does not pick the skill up on its own, type `/studio-website:build`.

**Rebuild** brings the site you have across as it is: Claude reads your current pages, then rebuilds each one to match, with your words, photos, colors and page addresses, and shows you old next to new. **New** starts from a finished layout made for wedding studios, and fills it with your words, photos and brand. Either way you go one step at a time, you approve each page, and you can stop and pick it up another day.

Later, in the same folder:

> Add the Rivera wedding.

> Check my site before I share it.

### A wedding story

Open a folder in Claude Code (your website folder if you built it with the skill above, or any empty folder) and say:

> Blog the Rivera wedding.

If Claude does not pick it up, type `/studio-story:make`. Claude asks for the facts, tells you where to put the exported photos, picks 25 to 35 in the order of the day, and writes the post from what you tell it. On a site built with the Studio Website skill the page is added for you. On Squarespace, WordPress, Showit, Wix or Pixieset you get the photos sized and named, every photo description, and the text in order, ready to paste.

### Your clients

Open an empty folder in Claude Code, one that is not your website folder, and say:

> Set up my client tracker.

If Claude does not pick it up, type `/studio-crm:clients`. Claude asks four short questions, then keeps the tracker for you. From then on:

> Who's waiting on me?

> Add this inquiry. (then paste the email)

> Draft a follow-up to Maya.

> Show me the dashboard.

Everything is kept as plain files in that folder on your computer. Nothing is uploaded unless you ask for it, and Claude drafts replies for you to send; it never sends them itself.

Want the dashboard on your phone? Say "Put the dashboard on my site." Claude writes a locked copy to `/admin` on your own website. It is encrypted and opens only with your passphrase, it leaves out emails, phone numbers and notes, and it is a snapshot that changes when you publish it again. A lost passphrase cannot be recovered, so keep it in your password manager. The page with screenshots is at [learn.alexknightstudio.com/skills/crm](https://learn.alexknightstudio.com/skills/crm).

### Your booking page

Open your website folder in Claude Code and say:

> Set up my booking page.

If Claude does not pick it up, type `/studio-booking:calls`. Claude asks for your call days and hours, your time zone, how long a call is and whether it is by phone or video, then adds a page to your site where couples pick a time, shown in their own time zone. A pick is a request: it reaches you like a contact form message. From then on:

> Confirm this one. (then paste the request)

> Move Maya to Thursday at 11.

> Block Friday.

> Who am I talking to this week?

Claude takes each confirmed time off the page, drafts the confirmation for you to send and writes a calendar file for you and one for the couple. Who booked is kept in a private folder beside your site, never in it. A time leaves the live page only when you publish your site again, so two couples can ask for the same one; Claude catches the second and offers other times. It does not sync with your calendar, send reminders or take deposits. If your site is on a site builder, Claude makes a simple page that stands alone for you to link to. The page with screenshots is at [learn.alexknightstudio.com/skills/booking](https://learn.alexknightstudio.com/skills/booking).

### A client gallery

Open your website folder in Claude Code (or an empty folder) and say:

> Deliver the Rivera wedding.

If Claude does not pick it up, type `/studio-gallery:deliver`. Claude asks whose gallery it is and where the exported photos are, makes web-size copies in the order they were taken with location data removed, and builds one private page. You choose the cover, paste a share link for the full-size files, and send the message Claude drafts. Anyone with the link can see the gallery; there is no password. Free hosting suits a highlights gallery of about 120 photos; the full set goes through your own share link. Later:

> Here are their favorites. (then paste the list)

> Take the Rivera gallery down.

The page with screenshots is at [learn.alexknightstudio.com/skills/gallery](https://learn.alexknightstudio.com/skills/gallery).

## Built a site with this?

I would love to see it. Tag [@alexknighteducation](https://www.instagram.com/alexknighteducation) on Instagram when you post it. The skill sends nothing to anyone on its own, so this is the only way I find out.

## What the website skill does for you

Screenshots, the font suggestions and the full walkthrough are at [learn.alexknightstudio.com/skills/website](https://learn.alexknightstudio.com/skills/website). The Wedding Story skill has its own page at [learn.alexknightstudio.com/skills/wedding-story](https://learn.alexknightstudio.com/skills/wedding-story).

- **Rebuilds what you have.** Same pages, same order, same look, same addresses, so couples and Google find what they already know. Or a fresh layout if you want a new look.
- **Starts from your words.** It reads your current site and keeps your wording, rather than writing new marketing copy.
- **Never invents facts.** No made-up reviews, awards or prices. Anything it does not know stays marked until you answer.
- **Prepares your photos.** Resizes for the web, gives each a descriptive file name and a written description for Google and screen readers, and removes camera and location data. Your originals are never touched and never go online.
- **Keeps or changes the look, your call.** A rebuild takes its colors and type from your current site. A fresh build offers three color palettes and two font pairings, shown on your own site and checked for readability. Free fonts by default; if you own a licensed font, it uses yours.
- **Is straight about what is not yours to move.** Fonts, stock photos and widgets that belong to your old platform or a bought template are listed, and you decide what replaces them.
- **Saves an undo point after every step.**
- **Checks the site before launch:** leftover placeholder text, broken links, missing photo descriptions, heavy images, missing page titles, forms that would not send.
- **Keeps your Google rankings** by pointing every old page address at its new page.

## What you will look after yourself

The site is yours, and so is the upkeep. That means:

- a free Netlify account to host it, and your domain renewal each year
- publishing in batches: on Netlify accounts opened since September 2025 the free plan covers about 20 publishes a month, so save up changes and publish them together
- a backup of your site folder
- adding new wedding stories as you shoot them
- testing your inquiry form now and then

The website does not deliver galleries, send contracts or take payments, and the client tracker reminds you to follow up but sends nothing itself. If you would rather have all of that handled in one place, that is what [Unbound Studio](https://unboundstudio.ai) is for. These skills work with or without it.

## Permission and credit

Rebuild only a website that is your own. The fresh layout is shared for you to use for your own studio's website, and the fonts it starts with are free. The words, photos and logo must be your own. Please do not copy text or photos from alexknightstudio.com or from any other photographer.

Sites built with the website skill start with one small line at the bottom of each page: "Built with Unbound Studio skills", linking to [unboundstudio.ai](https://unboundstudio.ai). Claude asks you about it once during setup. Keeping it is a nice thank-you and helps other photographers find the skills; say no and it is removed from every page. Nothing else links back to us, and nothing is hidden.

## Questions and problems

Open an issue on this repository, or write to me through [learn.alexknightstudio.com](https://learn.alexknightstudio.com).
