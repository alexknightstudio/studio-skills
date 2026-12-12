# Where a gallery is hosted, and what it costs

A gallery is a folder of plain files. Hosting it costs nothing on the plans below, inside their limits. The limits are the reason for the defaults in this skill, so read this before a large gallery goes online.

The numbers here were read from the hosts' own pages on December 12, 2026 (listed at the end). Hosts change their plans. If a decision rests on a number, open the page and read it again, and tell the photographer the date you checked.

## What a gallery weighs

At the usual size (large copies 1600 pixels on the long edge, small copies 600), a photo comes to roughly 0.25 to 0.45 MB online, both copies together. Busy, detailed photos are at the top of that range. The script prints the real figure after every change.

| Photos | Online, about | Someone scrolls the whole page | Someone opens every photo large |
|---|---|---|---|
| 60 | 20 MB | 2.5 MB | 20 MB |
| 120 | 40 MB | 5 MB | 40 MB |
| 300 | 100 MB | 12 MB | 100 MB |
| 600 | 200 MB | 25 MB | 200 MB |

Small copies load only as the page is scrolled, so a quick look costs little. The large numbers are what matter when a couple shares the link with every guest.

## Netlify, where the Studio Website skill publishes

Three facts decide everything:

1. **Drag and drop sends the whole folder every time,** and the host's own guidance is that deploys under 50 MB work best this way, and that it needs free memory of about four times the folder size. Larger folders can stick while uploading.
2. **Accounts created from September 4, 2025 are on credits.** The free plan has 300 credits a month and stops there. Each publish to the live site costs 15 credits. Traffic costs 20 credits per GB. Requests cost 2 credits per 10,000. Form submissions cost nothing. **When the credits run out, every site on the account is paused** until the next month or an upgrade. That means the photographer's website goes offline, not just the gallery.
3. **Older accounts are on the earlier free plan:** 100 GB of traffic a month, which is far more room. Ask them to open the billing page of their host account and say whether it shows credits or GB.

What that means on a credit account, with nothing else happening that month:

- 300 credits is 20 publishes with no visitors at all. So publish once for several changes, not after each one.
- A 120-photo gallery (40 MB): one publish is 15 credits. Fifty people opening every photo is 2 GB, or 40 credits. Comfortable.
- A 600-photo gallery (200 MB): four times the drag-and-drop guidance, so it may not upload that way at all. Fifty people opening every photo is 10 GB, or 200 credits. One popular wedding could pause the website.

## The default: highlights on the site, everything through their link

Keep the published folder under about 50 MB in all: the site itself plus every gallery that is up. The script prints the total and warns past that.

- **Best:** they export a highlights folder of 80 to 120 photos, their own pick, and that becomes the gallery.
- **If they have no pick:** `new ... --spread 120` keeps 120 photos spread evenly across the day. Say plainly that this is a spread, not a choice of the best ones, and offer to swap any they name. `add` leaves the rest out until `--all` is given.
- **The full set at full size** goes through the "Download all, full size" link from the storage they already use. Put a sentence in the gallery note, for example: "The full set of 612 photographs is at the download link above."
- **Take old galleries down.** When the full-size files are delivered and the favorites are in, `down` the gallery and publish again. Every gallery left up is uploaded again on every drag and drop.

This needs no new account and no keys, which is why it is the default.

## When they want the whole wedding online

Two ways. Both are for a photographer who is comfortable following steps in a terminal once. Neither has been run by this skill on a real account, so go one step at a time and read what the host's tool prints.

### 1. The same host, with its command-line tool

The host's tool uploads only the files that changed, so the 50 MB guidance for drag and drop does not apply. The credit sums above still do: traffic is counted the same way. This is a good fit for older accounts with 100 GB a month.

It needs Node.js installed. The photographer runs these in their own terminal, in the project folder. The login opens their browser; no key or password is typed into Claude or the terminal.

```bash
npm install -g netlify-cli
```

```bash
netlify login
```

```bash
netlify link
```

```bash
netlify deploy --prod --dir site
```

`link` asks which site this folder belongs to; they choose the site they made by drag and drop. From then on, the last command is how the site is published. If any command asks for something these steps do not mention, stop and read the host's page for its command-line tool together.

### 2. A second home for galleries, on a host that does not charge for traffic on its free plan

Galleries can live apart from the website, so a busy gallery can never touch it. Cloudflare Pages publishes a folder of plain files, and its published limits for the free plan are about files, not traffic: 20,000 files per site, 25 MiB per file, and 1,000 files per upload when the folder is dragged into the dashboard (20,000 with its command-line tool). Its limits page lists no traffic allowance. Check its pricing page before relying on that.

- Make a separate project folder for galleries, for example `client-galleries` next to the website project, and use it as `PROJECT`. The script makes a `publish` folder there. Each gallery in it is complete in itself: no outside fonts, no code from anywhere else.
- Each photo is two files, and each gallery adds three more. So drag and drop holds about 490 photos across every gallery that is up. Beyond that it is the host's command-line tool (`npx wrangler pages deploy publish`, which signs in through the browser).
- They create the account and the project themselves, in the host's dashboard: a Pages project, the upload option, then drag in the `publish` folder. You never see their password.
- Set the address the host gives them, so links in messages are right: `studio PROJECT address "https://their-project.pages.dev"`.
- That host reads the `_headers` file the script writes, so the do-not-list rule applies there too.
- There is no form service there. Favorites use Copy my list and Email my list, which is the default for a folder that stands alone.

Putting their own domain on that second home is done in that host's dashboard and is outside this skill.

### Not covered: storage buckets

Object storage (a bucket with public access) can serve these files too, but every way of uploading to one needs access keys in a terminal. This skill does not handle keys, so it does not set that up. If someone technical already runs a bucket for them, the `publish` folder can be uploaded there as it is.

## Any other host

The `publish` folder works on any host that serves plain files over https. Upload it whole and keep the folder names as they are. Two things differ from host to host:

- **`_headers` is read by Netlify and Cloudflare Pages.** Elsewhere it is ignored: the page still carries its do-not-list tag, the photo files carry nothing.
- **Some hosts show a list of files for a folder that has no page of its own.** The script puts a blank page in `g/` and at the top of `publish` so gallery names are never listed.

## Favorites and the form service

Inside a site built with the Studio Website skill, Send my favorites posts the list through the host's form service, the same one the site's contact form uses. For that to work:

- form detection must be on for the site (Forms, in the host's dashboard) before the publish that carries the gallery. A site whose contact form already delivers has it on;
- after that publish, a form named `gallery-favorites` appears in the dashboard. Email notifications must cover it. If notifications were set up for the contact form only, add this one;
- the list holds the gallery name, the photo numbers, the count, and the name and note the client typed. Nothing else.

If the test list does not arrive, check those two settings, publish once more, and try again. If it still fails, turn the form route off and use the fallback, which needs nothing from the host:

```bash
python3 SKILL_DIR/scripts/gallery.py studio PROJECT forms none
```

To turn the form route on for a folder that stands alone and is hosted on Netlify: `studio PROJECT forms netlify`.

## Sources, read December 12, 2026

- Netlify, credit-based plans and what each thing costs: `https://docs.netlify.com/manage/accounts-and-billing/billing/billing-for-credit-based-plans/credit-based-pricing-plans/` and `https://docs.netlify.com/manage/accounts-and-billing/billing/billing-for-credit-based-plans/how-credits-work/`
- Netlify, the earlier free plan (100 GB): `https://docs.netlify.com/manage/accounts-and-billing/billing/billing-for-legacy-plans/legacy-pricing-plans/`
- Netlify, deploys and file limits: `https://docs.netlify.com/deploy/deploy-overview/`
- Netlify, drag and drop guidance (under 50 MB): `https://answers.netlify.com/t/support-guide-my-drag-and-drop-deploy-is-stuck-in-uploading-status/112`
- Netlify, forms: `https://docs.netlify.com/manage/forms/setup/`
- Cloudflare Pages, limits: `https://developers.cloudflare.com/pages/platform/limits/`
- Cloudflare Pages, uploading a folder: `https://developers.cloudflare.com/pages/get-started/direct-upload/`
